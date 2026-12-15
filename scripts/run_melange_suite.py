#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Run classified Melange programs independently against the Python libraries.

A successful runner exit means results were recorded, not that every program
passed. Filtered runs count only selected applicable files. Durations include
local dependency discovery, compilation and execution; each subprocess has its
own timeout. Prerequisite build errors are infrastructure failures (exit 2).
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import fnmatch
from graphlib import TopologicalSorter
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import tomllib

ROOT = Path(__file__).resolve().parents[1]
STATUSES = ('pass', 'compile_error', 'execution_error', 'timeout')
ANSI = re.compile(r'\x1b\[[0-9;]*m')
# The JS upstream helper is replaced with its synchronous Python-harness API.
MT_GLOBAL = '''let collect_eq test_id suites loc x y =
 Mt.eq_suites ~test_id ~suites loc x y
let collect_approx test_id suites loc x y =
 incr test_id;
 suites := (loc ^ " id " ^ string_of_int !test_id,
            fun () -> Mt.Approx (x,y)) :: !suites
let collect_neq test_id suites loc x y =
 incr test_id;
 suites := (loc ^ " id " ^ string_of_int !test_id,
            fun () -> Mt.Neq (x,y)) :: !suites
'''


class CommandFailure(Exception):
    def __init__(self, code, stdout, stderr, timed_out=False):
        self.code, self.stdout, self.stderr = code, stdout, stderr
        self.timed_out = timed_out


def command(argv, *, cwd, env, timeout):
    """Capture to disk so noisy programs cannot consume unbounded RAM."""
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        with subprocess.Popen(argv, cwd=cwd, env=env, stdout=out, stderr=err,
                              start_new_session=True) as process:
            timed_out = False
            try:
                process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                timed_out = True
            finally:
                # Also remove descendants left alive after their parent exits.
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
            def read_excerpt(stream):
                stream.seek(0, 2)
                size = stream.tell()
                stream.seek(0)
                head = stream.read(4096)
                if size > 8192:
                    stream.seek(-4096, 2)
                    head += b'\n... [truncated] ...\n' + stream.read(4096)
                else:
                    head += stream.read()
                return ANSI.sub('', head.decode('utf-8', 'replace'))
            stdout, stderr = read_excerpt(out), read_excerpt(err)
            if timed_out or process.returncode:
                raise CommandFailure(process.returncode, stdout, stderr, timed_out)
            return stdout, stderr


def first_error(stdout, stderr):
    # Inspect each stream separately: ordinary stdout must not replace a fatal
    # diagnostic on stderr. Mt assertion failures are reported on stdout.
    for stream in (stderr, stdout):
        lines = [line.strip() for line in stream.splitlines() if line.strip()]
        if not lines:
            continue
        for index, line in enumerate(lines):
            if line.startswith('melc: internal error') and index + 1 < len(lines):
                return line + ' ' + lines[index + 1]
        for prefix in ('Error:', 'Fatal error:', 'FAIL ', 'ModuleNotFoundError:', 'ImportError:',
                       'RecursionError:', 'TypeError:', 'NameError:', 'AttributeError:',
                       'AssertionError', 'ValueError:', 'melc:'):
            for line in lines:
                if line.startswith(prefix):
                    return line
        return lines[-1]
    return 'process exited unsuccessfully without diagnostics'



def run_one(entry, entries, args, workspace):
    started = time.monotonic()
    result = dict(path=entry['path'], status='pass', phase='compile', first_error='',
                  exit_code=0, duration_ms=0, deps=[], stdout='', stderr='')
    stage = workspace / hashlib.sha256(entry['path'].encode()).hexdigest()
    stage.mkdir()
    libraries = [ROOT / '_build/default' / p for p in
                 ('tests/mt-py/dist', 'belt-py/dist', 'stdlib-py/dist')]
    env = dict(os.environ, MELANGELIB=os.pathsep.join(map(str, libraries)),
               OCAML_COLOR='never')
    env['PYTHONPATH'] = os.pathsep.join(map(str, [stage, *libraries, ROOT / 'runtime/python']))
    try:
        # Build a graph of compilation tasks, including interface dependencies.
        graph, pending, visited = {}, [entry['path']], set()
        sources = {Path(e['path']).stem[0].upper() + Path(e['path']).stem[1:]: e['path']
                   for e in entries.values()}
        while pending:
            path = pending.pop()
            if path in visited:
                continue
            visited.add(path)
            source = ROOT / path
            unit = source.stem[0].upper() + source.stem[1:]
            if path != entry['path']:
                result['deps'].append(path)
            if unit == 'Mt':
                continue
            target = stage / source.name
            if unit == 'Mt_global':
                target.write_text(MT_GLOBAL)
            else:
                shutil.copyfile(source, target)
            tasks = [target]
            interface = source.with_suffix('.mli')
            if interface.exists() and unit != 'Mt_global':
                shutil.copyfile(interface, stage / interface.name)
                tasks.insert(0, stage / interface.name)
            for task in tasks:
                # ocamldep handles scopes, comments and strings; no source regex.
                output, _ = command(['ocamldep', '-modules', '-one-line', task.name],
                                     cwd=stage, env=env, timeout=args.timeout)
                modules = output.partition(':')[2].split()
                local = {sources[m] for m in modules if m in sources and m != unit and m != 'Mt'}
                if task.suffix == '.ml':
                    local.update(entries.get(path, {}).get('support_deps', []))
                result['deps'].extend(p for p in local if Path(p).stem == 'mt')
                local = {p for p in local if Path(p).stem != 'mt'}
                prerequisites = []
                for dep in sorted(local):
                    dep_source = ROOT / dep
                    suffix = '.mli' if task.suffix == '.mli' and dep_source.with_suffix('.mli').exists() else '.ml'
                    prerequisites.append(dep_source.with_suffix(suffix).name)
                    pending.append(dep)
                if task.suffix == '.ml' and len(tasks) == 2:
                    prerequisites.append(interface.name)
                graph[task.name] = prerequisites
        result['deps'] = sorted(set(result['deps']))
        compiler = ROOT / '_build/default/compiler/bin/melc_main.exe'
        ppx = ROOT / '_build/default/compiler/bin/melppx.exe'
        stdout, stderr = '', ''
        for task in TopologicalSorter(graph).static_order():
            source = Path(task)
            unit = source.stem[0].upper() + source.stem[1:]
            output = unit + ('.cmi' if source.suffix == '.mli' else '.py')
            out, err = command([str(compiler), '--target', 'python', '-ppx', shlex.quote(str(ppx)),
                                *[flag for lib in libraries for flag in ('-I', str(lib))],
                                '-I', str(stage), *(['-c'] if source.suffix == '.mli' else []),
                                '-o', output, task], cwd=stage, env=env, timeout=args.timeout)
            stdout, stderr = (stdout + out)[-8192:], (stderr + err)[-8192:]
        result['phase'] = 'execute'
        stem = Path(entry['path']).stem
        stdout, stderr = command([args.python, str(stage / (stem[0].upper() + stem[1:] + '.py'))],
                                  cwd=stage, env=env, timeout=args.timeout)
        result.update(phase='done', stdout=stdout, stderr=stderr)
    except CommandFailure as error:
        result.update(status='timeout' if error.timed_out else
                      ('compile_error' if result['phase'] == 'compile' else 'execution_error'),
                      exit_code=error.code, stdout=error.stdout, stderr=error.stderr,
                      first_error=f'{result["phase"]} exceeded {args.timeout:g}s timeout' if error.timed_out
                      else first_error(error.stdout, error.stderr))
    except (OSError, ValueError) as error:
        result.update(status='compile_error' if result['phase'] == 'compile' else 'execution_error',
                      exit_code=None, first_error=str(error), stderr=str(error))
    result['deps'] = sorted(set(result['deps']))
    result['duration_ms'] = round((time.monotonic() - started) * 1000)
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--classification', type=Path, default=ROOT / 'tests/melange-suite/classification.toml')
    parser.add_argument('--output', type=Path, default=ROOT / '_build/melange-suite/results.json')
    parser.add_argument('--timeout', type=float, default=30)
    parser.add_argument('--jobs', type=int, default=min(8, os.cpu_count() or 1))
    parser.add_argument('--python', default=sys.executable)
    parser.add_argument('--filter', '--only', dest='filter', help='path substring or shell glob')
    parser.add_argument('--skip-prereq-build', action='store_true')
    args = parser.parse_args(argv)
    if args.timeout <= 0 or args.jobs <= 0:
        parser.error('--timeout and --jobs must be positive')
    args.python = shutil.which(args.python) or str(Path(args.python).resolve())
    entries = {e['path']: e for e in tomllib.loads(args.classification.read_text())['files']}
    selected = sorted((e for e in entries.values() if e['status'] == 'applicable' and
                       (not args.filter or args.filter in e['path'] or fnmatch.fnmatch(e['path'], args.filter))),
                      key=lambda e: e['path'])
    if not args.skip_prereq_build:
        try:
            command(['dune', 'build', 'compiler/bin/melc_main.exe', 'compiler/bin/melppx.exe',
                     '@stdlib-py/py', '@belt-py/py', '@tests/mt-py/py'],
                    cwd=ROOT, env=os.environ, timeout=max(300, args.timeout))
        except (CommandFailure, OSError) as error:
            parser.exit(2, 'prerequisite build failed: ' + getattr(error, 'stderr', str(error)) + '\n')
    build = ROOT / '_build/melange-suite'
    build.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='run-', dir=build) as work:
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            results = list(pool.map(lambda entry: run_one(entry, entries, args, Path(work)), selected))
    counts = {status: sum(r['status'] == status for r in results) for status in STATUSES}
    report = dict(schema_version=1, classification_path=str(args.classification), python=args.python,
                  timeout_seconds=args.timeout, jobs=args.jobs, applicable=len(results), counts=counts,
                  pass_rate_pct=round(100 * counts['pass'] / len(results), 2) if results else 0,
                  results=results)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + '\n')
    for result in results:
        print(f'{result["status"]}: {result["path"]}')
    print(json.dumps({key: value for key, value in report.items() if key != 'results'}, sort_keys=True))
    return 0


if __name__ == '__main__':
    sys.exit(main())
