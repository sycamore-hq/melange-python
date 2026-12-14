# SPDX-License-Identifier: MIT
"""Contract checks for the generator and the shared golden runner."""
import importlib.util
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[2]
GENERATOR = ROOT / 'scripts/gen_golden_dune.py'
RUNNER = ROOT / 'tests/golden/run_case.py'
spec = importlib.util.spec_from_file_location('gen_golden_dune', GENERATOR)
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)


def make_case(root, name='hello'):
    case = root / name
    case.mkdir()
    (case / 'main.ml').write_text('let () = print_endline "hello"\n')
    (case / 'expected.stdout').write_bytes(b'hello\n')
    return case


def test_generator_sorted_and_deterministic(tmp_path):
    make_case(tmp_path, 'zebra')
    make_case(tmp_path, 'alpha')
    first = generator.generate(tmp_path)
    assert first == generator.generate(tmp_path)
    assert first.index('source_tree alpha') < first.index('source_tree zebra')
    assert first.count('dep:run_case.py') == 2
    # Every case needs direct file dependencies: alias dependencies alone do
    # not copy their files into the action's Dune sandbox.
    for rule in first.split('(rule')[1:]:
        deps, action = rule.split(' (action', 1)
        assert '(source_tree ../../runtime/python/melange_runtime)' in deps
        for library in generator.LIBRARIES:
            for extension in ('cmi', 'cmj'):
                assert f'(glob_files ../../{library}/*.{extension})' in deps
        assert 'install-python-runtime.py' in action
        assert '--output _' in action


def test_case_addition_and_removal_change_include(tmp_path):
    import shutil

    make_case(tmp_path)
    original = generator.generate(tmp_path)
    added = make_case(tmp_path, 'second')
    assert generator.generate(tmp_path) != original
    shutil.rmtree(added)
    assert generator.generate(tmp_path) == original


def test_checked_in_include_is_current():
    assert generator.generate(ROOT / 'tests/golden') == (ROOT / 'tests/golden/dune.inc').read_text()


@pytest.mark.parametrize('sandbox', ['copy', 'symlink'])
def test_generator_target_only_clean_sandbox(tmp_path, sandbox):
    # A target-only build cannot borrow undeclared imports from a compiler or
    # Stdlib build that happened to populate the default build directory.
    build = tmp_path / 'build'
    subprocess.run(['dune', 'build', '--build-dir', str(build),
                    '--sandbox=' + sandbox, 'tests/golden/dune.inc.generated'],
                   cwd=ROOT, check=True, capture_output=True, text=True)
    assert (build / 'default/tests/golden/dune.inc.generated').read_text() == (
        ROOT / 'tests/golden/dune.inc').read_text()


@pytest.mark.parametrize('missing', ['main.ml', 'expected.stdout'])
def test_generator_rejects_incomplete_case(tmp_path, missing):
    (make_case(tmp_path) / missing).unlink()
    with pytest.raises(ValueError, match=f'missing {missing}'):
        generator.generate(tmp_path)


def test_generator_rejects_unsafe_name(tmp_path):
    make_case(tmp_path, 'bad name')
    with pytest.raises(ValueError, match='lowercase case name'):
        generator.generate(tmp_path)


def test_generator_cli_from_other_directory(tmp_path):
    cases = tmp_path / 'cases'
    cases.mkdir()
    make_case(cases)
    output = tmp_path / 'generated'
    subprocess.run([sys.executable, str(GENERATOR), '--cases', str(cases), '--output', str(output)], cwd=tmp_path, check=True)
    assert output.read_text() == generator.generate(cases)


@pytest.fixture
def harness(tmp_path):
    case = make_case(tmp_path)
    runtime = tmp_path / 'runtime'
    runtime.mkdir()
    (runtime / 'fixture_runtime.py').write_text('MESSAGE = "hello"\n')
    compiler = tmp_path / 'melpy'

    def run(program='print("hello")\n', compile_error=False):
        # A tiny Python-only compiler fixture exercises process boundaries without
        # depending on backend features that are not implemented yet.
        compiler.write_text(
            f'#!{sys.executable}\n'
            'import os, pathlib, sys\n'
            f'assert os.environ["MELANGELIB"] == {str(tmp_path / "in-tree-libs")!r}\n'
            'assert sys.argv[1:4] == ["--target", "python", "-o"]\n'
            + ('sys.stderr.write("compile error\\n"); sys.exit(2)\n' if compile_error else
               f'pathlib.Path(sys.argv[4]).write_text({program!r})\n')
        )
        compiler.chmod(0o755)
        return subprocess.run(
            [sys.executable, str(RUNNER), '--case', str(case), '--melpy', str(compiler),
             '--melangelib', 'in-tree-libs', '--output', str(runtime)],
            cwd=tmp_path, capture_output=True, text=True,
        )

    return case, run


def test_runtime_import_and_default_expectations(harness):
    case, run = harness
    result = run('import os\nassert "PYTHONPATH" not in os.environ\nfrom fixture_runtime import MESSAGE\nprint(MESSAGE)\n')
    assert result.returncode == 0, result.stderr
    assert not list(case.glob('*.py'))


def test_stdout_difference_is_readable(harness):
    case, run = harness
    (case / 'expected.stdout').write_bytes(b'goodbye\n')
    result = run()
    assert result.returncode == 1
    assert '--- hello/expected.stdout' in result.stderr
    assert "-b'goodbye\\n'" in result.stderr
    assert "+b'hello\\n'" in result.stderr


@pytest.mark.parametrize('output', [b'hello', b'hello\r\n', b'\xff\n'])
def test_byte_and_newline_differences_fail(harness, output):
    case, run = harness
    (case / 'expected.stdout').write_bytes(output)
    assert run().returncode == 1


def test_nonzero_exit_and_stderr(harness):
    case, run = harness
    (case / 'expected.exit').write_text('7\n')
    (case / 'expected.stderr').write_text('diagnostic\n')
    program = 'import sys\nprint("hello")\nsys.stderr.write("diagnostic\\n")\nsys.exit(7)\n'
    assert run(program).returncode == 0
    (case / 'expected.exit').write_text('8\n')
    result = run(program)
    assert result.returncode == 1
    assert 'run exit status: expected 8, actual 7' in result.stderr
    (case / 'expected.exit').write_text('7\n')
    (case / 'expected.stderr').write_text('wrong\n')
    result = run(program)
    assert result.returncode == 1
    assert '--- hello/expected.stderr' in result.stderr
    assert "+b'diagnostic\\n'" in result.stderr


def test_unexpected_stderr_fails(harness):
    _, run = harness
    result = run('import sys\nprint("hello")\nsys.stderr.write("unexpected\\n")\n')
    assert result.returncode == 1
    assert 'run stderr differs' in result.stderr


def test_unexpected_nonzero_exit_fails(harness):
    _, run = harness
    result = run('print("hello")\nraise SystemExit(3)\n')
    assert result.returncode == 1
    assert 'expected 0, actual 3' in result.stderr


def test_compile_failure_is_explicit(harness):
    case, run = harness
    (case / 'expected.stdout').write_bytes(b'')
    (case / 'expected.stderr').write_text('compile error\n')
    (case / 'expected.exit').write_text('2\n')
    result = run(compile_error=True)
    assert result.returncode == 1
    assert 'compilation failed' in result.stderr
    (case / 'expected.phase').write_text('compile\n')
    assert run(compile_error=True).returncode == 0
    (case / 'expected.exit').write_text('3\n')
    result = run(compile_error=True)
    assert result.returncode == 1
    assert 'compile exit status: expected 3, actual 2' in result.stderr


@pytest.mark.parametrize('filename,value,message', [
    ('expected.exit', 'invalid', 'invalid literal'),
    ('expected.phase', 'invalid', 'expected.phase must be compile or run'),
])
def test_invalid_expectations_are_clear(harness, filename, value, message):
    case, run = harness
    (case / filename).write_text(value)
    result = run()
    assert result.returncode == 1
    assert message in result.stderr
    assert 'Traceback' not in result.stderr


def test_traceback_substring_still_checks_failure(harness):
    case, run = harness
    (case / 'expected.stdout').write_bytes(b'')
    (case / 'expected.exit').write_text('1\n')
    (case / 'expected.stderr.contains').write_text('ZeroDivisionError: division by zero\n')
    assert run('1 / 0\n').returncode == 0
    assert run('raise ValueError("wrong exception")\n').returncode == 1
    assert run('print("unreachable")\n1 / 0\n').returncode == 1
    assert run('import sys\nsys.stderr.write("ZeroDivisionError: division by zero\\n")\n').returncode == 1


def test_unknown_expectation_file_is_rejected(harness):
    case, run = harness
    (case / 'expected.typo').write_text('oops')
    result = run()
    assert result.returncode == 1
    assert 'hello: unknown expectation file expected.typo' in result.stderr
