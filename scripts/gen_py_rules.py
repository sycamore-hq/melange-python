#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Generate per-unit Python Dune rules: gen_py_rules.py PACKAGE [--check].

Run under the project's opam switch so ocamldep matches the compiler. Source
names must be OCaml identifiers. Checkout dist/ trees are self-contained;
installed rules use the runtime root reported by melpy --where.
Dune forbids file targets spanning directories, so compilation owns a private
per-unit directory and separate copy rules publish its artifacts into dist/.
"""
import argparse
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
LIBRARIES = ('stdlib-py/dist',)
# Dependency discovery and compilation must parse with the same environment.
INSTALLED_ENV_OVERRIDES = (
    'MELANGELIB', 'OCAMLLIB', 'CAMLLIB', 'OCAMLPARAM',
    'MELANGE_INTERNAL_RUNTIME_PRIMS', 'MELANGE_INTERNAL_PY_LIBRARY',
    'BUILD_PATH_PREFIX_MAP', 'OCAML_BINANNOT_WITHENV',
)


def dependencies(package, *, installed=False):
    sources = sorted([*package.glob('*.ml'), *package.glob('*.mli')])
    units = {}
    for source in sources:
        if not re.fullmatch(r'[A-Za-z][A-Za-z0-9_\']*', source.stem):
            raise ValueError(f'invalid OCaml source name: {source.name}')
        key = source.stem.casefold()
        if key in units and units[key] != source.stem:
            raise ValueError(f'duplicate case-insensitive unit: {units[key]}, {source.stem}')
        units[key] = source.stem
    if not sources:
        raise ValueError('package has no OCaml sources')
    for stem in units.values():
        if not (package / (stem + '.ml')).exists():
            raise ValueError(f'{stem}.mli: missing implementation {stem}.ml')
    environment = ({key: value for key, value in os.environ.items()
                    if key not in INSTALLED_ENV_OVERRIDES} if installed else None)
    result = subprocess.run(['ocamldep', '-modules', *[s.name for s in sources]],
                            cwd=package, text=True, capture_output=True, check=True, env=environment)
    names = {stem[0].upper() + stem[1:]: stem for stem in units.values()}
    deps = {}
    for line in result.stdout.splitlines():
        filename, modules = line.split(':', 1)
        stem = Path(filename).stem
        deps[filename] = sorted({names[m] for m in modules.split()
                                 if m in names and names[m] != stem})
    # Sort compilation tasks, rather than the union of .ml/.mli dependencies:
    # A.mli and B.mli can legitimately break an implementation-level cycle.
    graph = {}
    for source in sources:
        stem = source.stem
        graph[source.name] = [d + ('.mli' if source.suffix == '.mli' and
                                     (package / (d + '.mli')).exists() else '.ml')
                              for d in deps[source.name]]
        if source.suffix == '.ml' and (package / (stem + '.mli')).exists():
            graph[source.name].append(stem + '.mli')
    ordered, active = [], []

    def visit(name):
        if name in active:
            raise ValueError('dependency cycle: ' + ' -> '.join(active[active.index(name):] + [name]))
        if name in ordered:
            return
        active.append(name)
        for dep in sorted(graph[name]):
            visit(dep)
        active.pop()
        ordered.append(name)

    for source in sorted(graph):
        visit(source)
    return ordered, deps


def generate(package, *, ppx=None, py_library=False, mt_library=False, belt_library=False, installed_root=None):
    installed = installed_root is not None
    if ppx not in (None, "melppx"):
        raise ValueError("ppx must be melppx")
    package = package.resolve()
    if py_library and any(source.stem.casefold() == 'py'
                          for source in [*package.glob('*.ml'), *package.glob('*.mli')]):
        raise ValueError('local Py unit conflicts with --py-library')
    if installed:
        artifacts = [path for path in sorted(installed_root.rglob('*'))
                     if path.suffix in ('.cmi', '.cmj', '.py')
                     and '__pycache__' not in path.relative_to(installed_root).parts]
        reserved = {}
        for path in artifacts:
            relative = path.relative_to(installed_root)
            if path.suffix == '.cmi':
                name = path.stem[0].upper() + path.stem[1:]
            elif path.suffix == '.py' and len(relative.parts) == 1:
                name = path.stem
            else:
                continue
            reserved.setdefault(name.lower(), set()).add(name)
        # Directories can be Python namespace packages even without __init__.py.
        for path in sorted(installed_root.iterdir()):
            if path.name != '__pycache__' and path.is_dir():
                reserved.setdefault(path.name.lower(), set()).add(path.name)
        conflicts = []
        for source in sorted([*package.glob('*.ml'), *package.glob('*.mli')]):
            names = reserved.get(source.stem.lower())
            if names:
                unit = source.stem[0].upper() + source.stem[1:]
                conflicts.append(f'  {source.name} ({unit}) conflicts with installed {", ".join(sorted(names))}')
        if conflicts:
            raise ValueError('local module names conflict with installed libraries:\n'
                             + '\n'.join(conflicts)
                             + '\nRename the conflicting local modules before running melpy dune-rules again.')
    ordered, deps = dependencies(package, installed=installed)
    if installed:
        compiler = '%{bin:melpy}'
        options = ' -ppx melpy-ppx'
        common = [f'%{{lib:melange-python:python/{path.relative_to(installed_root).as_posix()}}}'
                  for path in artifacts]
        common.append('%{bin:melpy-ppx}')
        rules = ['; SPDX-License-Identifier: MIT\n; Generated by melpy dune-rules; do not edit.\n']
    else:
        root = Path(os.path.relpath(ROOT, package)).as_posix()
        # The wrapper resolves Dune workspace_root relative to the action cwd.
        melangelib = ':'.join(f'%{{workspace_root}}/{p}' for p in LIBRARIES)
        common = [f'(alias {root}/compiler/project-libs)'] + [
            f'(glob_files {root}/{lib}/*.{ext})' for lib in LIBRARIES for ext in ('cmi',)]
        from stdlib_py import COMPILED
        # Every published implementation includes its interface and Python arity
        # metadata, including the formatting units with variadic format results.
        common += [f'{root}/stdlib-py/dist/{unit[0].lower() + unit[1:]}.cmi' for unit in sorted(COMPILED)]
        common += [f'{root}/stdlib-py/dist/{unit}.py' for unit in sorted(COMPILED)]
        common += [f'{root}/stdlib-py/dist/.melange-python-cmj/{unit[0].lower() + unit[1:]}.cmj' for unit in sorted(COMPILED)]
        if py_library:
            common += [f'{root}/lib/py/Py.cmi', f'{root}/lib/py/Py.py',
                       f'{root}/lib/py/.melange-python-cmj/py.cmj']
        options = ''
        if belt_library:
            options += f' -ppx %{{exe:{root}/compiler/bin/melppx.exe}}'
        elif ppx:
            options += ' -ppx %{bin:melppx}'
        compiler = f'%{{exe:{root}/compiler/bin/melc_main.exe}}'
        rules = ['; SPDX-License-Identifier: MIT\n; Generated by scripts/gen_py_rules.py; do not edit.\n']
    published = []

    def copy_rule(directory, target, source):
        rules.append(f'(subdir {directory}\n (rule\n  (target {target})\n  (action (copy %{{dep:{source}}} {target}))))\n')
        published.append(f'{directory}/{target}')

    if not installed:
        from stdlib_py import COMPILED
        local_units = {Path(filename).stem.casefold() for filename in ordered}
        for unit in sorted(COMPILED):
            if unit.casefold() not in local_units:
                copy_rule('dist', unit + '.py', f'../{root}/stdlib-py/dist/{unit}.py')
                cmj = unit[0].lower() + unit[1:] + '.cmj'
                copy_rule('dist/.melange-python-cmj', cmj,
                          f'../../{root}/stdlib-py/dist/.melange-python-cmj/{cmj}')
                common += [f'dist/{unit}.py', f'dist/.melange-python-cmj/{cmj}']

        if py_library:
            copy_rule('dist', 'Py.cmi', f'../{root}/lib/py/Py.cmi')
            copy_rule('dist', 'Py.py', f'../{root}/lib/py/Py.py')
            copy_rule('dist/.melange-python-cmj', 'py.cmj',
                      f'../../{root}/lib/py/.melange-python-cmj/py.cmj')
            common += ['dist/Py.cmi', 'dist/Py.py', 'dist/.melange-python-cmj/py.cmj']

        if mt_library:
            copy_rule('dist', 'mt.cmi', f'../{root}/tests/mt-py/dist/mt.cmi')
            copy_rule('dist', 'Mt.py', f'../{root}/tests/mt-py/dist/Mt.py')
            copy_rule('dist/.melange-python-cmj', 'mt.cmj',
                      f'../../{root}/tests/mt-py/dist/.melange-python-cmj/mt.cmj')
            common += ['dist/mt.cmi', 'dist/Mt.py', 'dist/.melange-python-cmj/mt.cmj']

        if belt_library:
            from belt_py import READY
            for stem in READY:
                unit = stem[0].upper() + stem[1:]
                copy_rule('dist', stem + '.cmi', f'../{root}/belt-py/dist/{stem}.cmi')
                copy_rule('dist', unit + '.py', f'../{root}/belt-py/dist/{unit}.py')
                copy_rule('dist/.melange-python-cmj', stem + '.cmj',
                          f'../../{root}/belt-py/dist/.melange-python-cmj/{stem}.cmj')
                common += [f'dist/{stem}.cmi', f'dist/{unit}.py',
                           f'dist/.melange-python-cmj/{stem}.cmj']

    for filename in ordered:
        stem, extension = os.path.splitext(filename)
        unit = stem[0].upper() + stem[1:]
        stage = f'_py_{stem}_{extension[1:]}'
        local = []
        dependencies_to_track = set(deps[filename])
        if extension == '.ml':
            # Dune cuts off byte-identical outputs. Track the implementation
            # closure to rebuild every consumer after a reachable change even
            # when an intermediate unit emits identical Python and metadata.
            def include_transitive(dep):
                for child in deps[dep + '.ml']:
                    if child not in dependencies_to_track:
                        dependencies_to_track.add(child)
                        include_transitive(child)
            for dep in list(dependencies_to_track):
                include_transitive(dep)
        has_interface = (package / (stem + '.mli')).exists()
        # Reading a CMI may require loading types from its imported signatures,
        # even when those modules never occur in this source's ocamldep output.
        # Declare the signature closure explicitly for Dune sandbox population.
        cmi_dependencies = set(dependencies_to_track)
        if extension == '.ml' and has_interface:
            cmi_dependencies.add(stem)

        def include_signature_dependencies(dep):
            signature = dep + ('.mli' if (package / (dep + '.mli')).exists() else '.ml')
            for child in deps[signature]:
                if child not in cmi_dependencies:
                    cmi_dependencies.add(child)
                    include_signature_dependencies(child)

        for dep in list(cmi_dependencies):
            include_signature_dependencies(dep)
        local += [f'dist/{dep}.cmi' for dep in sorted(cmi_dependencies)]
        if extension == '.ml':
            for dep in sorted(dependencies_to_track):
                depunit = dep[0].upper() + dep[1:]
                local += [f'dist/{depunit}.py', f'dist/.melange-python-cmj/{dep[0].lower() + dep[1:]}.cmj']
        preparation = f'(run cp {filename} {stage}/{filename})'
        if extension == '.ml' and has_interface:
            preparation += f'\n   (run cp dist/{stem}.cmi {stage}/{unit}.cmi)\n   (run cp {stem}.mli {stage}/{stem}.mli)'
            local.append(stem + '.mli')
        output = unit + ('.cmi' if extension == '.mli' else '.py')
        flags = '-c ' if extension == '.mli' else ''
        if installed:
            # Clear inputs that can alter library lookup, parsing or artifacts;
            # installed defaults and explicit -I paths are declared above.
            isolated_env = 'env ' + ' '.join(f'-u {key}' for key in INSTALLED_ENV_OVERRIDES)
            compile_action = f'(run {isolated_env} {compiler} --target python{options} -I dist -I {stage} {flags}-o {stage}/{output} {stage}/{filename})'
        else:
            compile_action = f'(setenv MELANGELIB "{melangelib}"\n    (run python3 %{{dep:{root}/scripts/run-python-compiler.py}} {compiler} --target python{options} -I dist -I {stage} {flags}-o {stage}/{output} {stage}/{filename}))'
        rules.append(f'''(rule
 (targets (dir {stage}))
 (deps (sandbox always) {' '.join([filename, *local, *common])})
 (action
  (progn
   (run mkdir -p {stage})
   {preparation}
   (echo "Compiling Python target: {output}\\n")
   {compile_action})))
''')
        if extension == '.mli' or not has_interface:
            copy_rule('dist', stem + '.cmi', f'../{stage}/{unit}.cmi')
        if extension == '.ml':
            copy_rule('dist', unit + '.py', f'../{stage}/{unit}.py')
            cmj = stem[0].lower() + stem[1:] + '.cmj'
            copy_rule('dist/.melange-python-cmj', cmj, f'../../{stage}/.melange-python-cmj/{cmj}')
    if installed:
        rules.append(f'''(subdir dist
 (dirs :standard .melange-python-cmj)
 (rule (target __init__.py) (action (write-file __init__.py ""))))
(alias (name py) (deps {' '.join(published)} dist/__init__.py))
''')
    else:
        rules.append(f'''(subdir dist
 (dirs :standard .melange-python-cmj)
 (rule
  (target __init__.py)
  (action (run python3 %{{dep:../{root}/scripts/init-python-package.py}} .)))
 (rule
  (targets (dir melange_runtime))
  (deps (source_tree ../{root}/runtime/python/melange_runtime))
  (action (run python3 %{{dep:../{root}/scripts/install-python-runtime.py}}
               ../{root}/runtime/python/melange_runtime .))))

(alias
 (name py)
 (deps {' '.join(published)} dist/__init__.py dist/melange_runtime))
''')
    return '\n'.join(rules)


def main():
    installed = len(sys.argv) > 1 and sys.argv[1] == "--installed"
    if installed:
        del sys.argv[1]
    if installed:
        parser = argparse.ArgumentParser(
            prog='melpy dune-rules',
            description='Generate dune.inc for a Python package using installed melpy, melpy-ppx and libraries.')
    else:
        parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('package', type=Path)
    if not installed:
        parser.add_argument('--ppx', choices=['melppx'])
        parser.add_argument('--py-library', action='store_true')
        parser.add_argument('--belt-library', action='store_true', help='use M6 Belt and checkout PPX')
        parser.add_argument('--mt-library', action='store_true', help='use tests/mt-py harness')
    parser.add_argument('--check', action='store_true')
    if not installed:
        parser.add_argument('--stdlib', action='store_true', help='isolated M5 Stdlib bootstrap rules')
    args = parser.parse_args()
    try:
        if installed:
            installed_root = Path(__file__).resolve().parent / 'python'
            content = generate(args.package, installed_root=installed_root)
        elif args.stdlib:
            from stdlib_py import generate as generate_stdlib
            if args.ppx or args.py_library or args.mt_library or args.belt_library:
                raise ValueError('--stdlib cannot be combined with package FFI options')
            content = generate_stdlib(args.package)
        else:
            content = generate(args.package, ppx=args.ppx, py_library=args.py_library, mt_library=args.mt_library, belt_library=args.belt_library)
        target = args.package / 'dune.inc'
        encoded = content.encode('utf-8')
        if args.check:
            # Checkout files retain universal-newline handling (Git CRLF);
            # installed files require exact UTF-8 bytes, even for invalid text.
            if not target.exists() or (target.read_bytes() != encoded if installed
                                       else target.read_text() != content):
                options = []
                if not installed:
                    options = ['--ppx', args.ppx] if args.ppx else []
                    if args.stdlib:
                        options.append('--stdlib')
                    if args.py_library:
                        options.append('--py-library')
                    if args.belt_library:
                        options.append('--belt-library')
                    if args.mt_library:
                        options.append('--mt-library')
                repair = shlex.join([*(["melpy", "dune-rules"] if installed else [sys.executable, sys.argv[0]]), *options,
                                     '--', str(args.package)])
                parser.exit(1, f'{target}: stale; run {repair}\n')
        else:
            if installed:
                target.write_bytes(encoded)
            else:
                target.write_text(content)
    except subprocess.CalledProcessError as error:
        parser.exit(1, error.stderr or f'{error}\n')
    except (ValueError, OSError) as error:
        parser.exit(1, f'{error}\n')


if __name__ == '__main__':
    main()
