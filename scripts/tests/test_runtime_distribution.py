# SPDX-License-Identifier: MIT
"""Build, inspect, round-trip and install the standalone runtime offline."""
from email.parser import BytesParser
import os
import re
import runpy
from pathlib import Path
import shutil
import subprocess
import sys
import tarfile
import tomllib
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / 'runtime/python'


def run(*args, cwd, env=None):
    return subprocess.run(args, cwd=cwd, env=env, check=True,
                          text=True, capture_output=True).stdout


def canonical_version(root=ROOT):
    version = runpy.run_path(str(root / 'runtime/python/melange_runtime/__init__.py'))['__version__']
    assert isinstance(version, str) and re.fullmatch(r'(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)', version)
    return version


def assert_shared_version(root):
    version = canonical_version(root)
    assert run(sys.executable, str(root / 'scripts/package_version.py'),
               '--check', cwd=root).strip() == version
    assert re.findall(r'^\(version ([^)]+)\)$', (root / 'dune-project').read_text(), re.M) == [version]
    assert re.findall(r'^version: "([^"]+)"$', (root / 'melange-python.opam').read_text(), re.M) == [version]
    return version


def test_shared_release_version():
    assert_shared_version(ROOT)


@pytest.fixture(params=["'", '"'])
def version_checkout(tmp_path, request):
    for name in ('scripts/package_version.py', 'dune-project', 'melange-python.opam',
                 'runtime/python/pyproject.toml', 'runtime/python/melange_runtime/__init__.py'):
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    source = tmp_path / 'runtime/python/melange_runtime/__init__.py'
    version = canonical_version(tmp_path)
    # Set the initial quote style explicitly, independent of checkout spelling.
    source.write_text(f'__version__ = {request.param}{version}{request.param}\n')
    assert canonical_version(tmp_path) == version
    return tmp_path


def replace_release_version(root, version):
    source = root / 'runtime/python/melange_runtime/__init__.py'
    original = source.read_text()
    pattern = runpy.run_path(str(root / 'scripts/package_version.py'))['VERSION_PATTERN']
    matches = list(re.finditer(pattern, original, re.M))
    assert len(matches) == 1
    match = matches[0]
    updated = original[:match.start('version')] + version + original[match.end('version'):]
    assert updated != original, 'release fixture replacement must change the source'
    source.write_text(updated)
    assert canonical_version(root) == version


def next_version(root):
    major, minor, patch = map(int, canonical_version(root).split('.'))
    return f'{major}.{minor}.{patch + 1}'


def assert_drift(root, filename):
    result = subprocess.run([sys.executable, str(root / 'scripts/package_version.py'),
                             '--check'], cwd=root, text=True, capture_output=True)
    assert result.returncode != 0
    assert filename + ' version mismatch' in result.stderr


@pytest.mark.parametrize('starting_bumps', [0, 1])
def test_release_bump(version_checkout, starting_bumps):
    root = version_checkout
    for _ in range(starting_bumps):
        replace_release_version(root, next_version(root))
        run(sys.executable, str(root / 'scripts/package_version.py'), '--write', cwd=root)
    assert_shared_version(root)
    bumped = next_version(root)
    replace_release_version(root, bumped)
    assert_drift(root, 'dune-project')
    run(sys.executable, str(root / 'scripts/package_version.py'), '--write', cwd=root)
    assert assert_shared_version(root) == bumped


@pytest.mark.parametrize('filename', ['dune-project', 'melange-python.opam'])
def test_release_metadata_drift(version_checkout, filename):
    root = version_checkout
    version = assert_shared_version(root)
    path = root / filename
    original = path.read_text()
    updated = original.replace(version, next_version(root))
    assert updated != original, 'metadata drift fixture must change the source'
    path.write_text(updated)
    assert_drift(root, filename)


@pytest.mark.parametrize('invalid', [
    '0.1.01', '01.0.0', '0.01.0', '00.0.0', '1.2.3.0', '1.2',
    'v1.2.3', '1!1.2.3', '1.2.3rc1', '1.2.3.post1', '1.2.3+local',
    ' 1.2.3', '1.2.3\n', '１.2.3', '',
])
def test_invalid_release_is_rejected_without_writes(version_checkout, invalid):
    root = version_checkout
    source = f'__version__ = {invalid!r}\n'
    (root / 'runtime/python/melange_runtime/__init__.py').write_text(source)
    originals = {name: (root / name).read_bytes()
                 for name in ('dune-project', 'melange-python.opam')}
    # The parser and both command modes share the same strict validation.
    parse = runpy.run_path(str(root / 'scripts/package_version.py'))['release_version']
    with pytest.raises(SystemExit) as error:
        parse(source)
    assert repr(invalid) in str(error.value)
    for flag in ('--write', '--check'):
        result = subprocess.run([sys.executable, str(root / 'scripts/package_version.py'),
                                 flag], cwd=root, text=True, capture_output=True)
        assert result.returncode != 0
        assert 'invalid release version' in result.stderr
        assert repr(invalid) in result.stderr
        assert {name: (root / name).read_bytes() for name in originals} == originals


@pytest.mark.parametrize('assignment', [
    '__version__ = "{version}" "0"',
    '__version__ = "{version}"\n__version__ = "{version}"',
    '__version__ = """{version}"""',
    "__version__ = '''{version}'''",
    '__version__ = ("{version}")',
    '__version__ = (\n"{version}"\n)',
    '__version__ = "{version}" + ""',
    '__version__ = r"{version}"',
    '__version__ = f"{version}"',
    '__version__ = "\\x30.1.1"',
    'VERSION = "0.0.1"\n__version__ = "{version}"',
    '__version__ = "{version}"\nVERSION = "0.0.1"',
    'if False:\n    __version__ = "{version}"',
    '\'\'\'\n__version__ = "{version}"\n\'\'\'',
    '# __version__ = "{version}"',
    '\'\'\'\n__version__ = "{version}"\n\'\'\'\n__version__ = "{version}"',
    '__version__ = "{version}"; pass',
    '__version__ = other = "{version}"',
    '__version__: str = "{version}"',
    '__version__ = "{version}"\nif True:\n    __version__ = "{version}"',
    '__version__ = "{version}"\n__version__ += "0"',
])
def test_ambiguous_release_assignment_is_rejected(version_checkout, assignment):
    root = version_checkout
    source = assignment.format(version=next_version(root)) + '\n'
    (root / 'runtime/python/melange_runtime/__init__.py').write_text(source)
    originals = {name: (root / name).read_bytes()
                 for name in ('dune-project', 'melange-python.opam')}
    parse = runpy.run_path(str(root / 'scripts/package_version.py'))['release_version']
    with pytest.raises(SystemExit):
        parse(source)
    for flag in ('--write', '--check'):
        result = subprocess.run([sys.executable, str(root / 'scripts/package_version.py'),
                                 flag], cwd=root, text=True, capture_output=True)
        assert result.returncode != 0
        assert {name: (root / name).read_bytes() for name in originals} == originals


@pytest.mark.parametrize('quote', ["'", '"'])
def test_version_parsers_agree(version_checkout, quote):
    from hatchling.version.core import VersionFile

    root = version_checkout
    version = next_version(root)
    source = f'__version__ = {quote}{version}{quote}\n'
    (root / 'runtime/python/melange_runtime/__init__.py').write_text(source)
    script = runpy.run_path(str(root / 'scripts/package_version.py'))
    metadata = tomllib.loads((root / 'runtime/python/pyproject.toml').read_text())
    pattern = metadata['tool']['hatch']['version']['pattern']
    assert pattern == script['VERSION_PATTERN']
    assert VersionFile(str(root), 'runtime/python/melange_runtime/__init__.py').read(pattern=pattern) == version
    assert script['release_version'](source) == canonical_version(root) == version
    run(sys.executable, str(root / 'scripts/package_version.py'), '--write', cwd=root)
    assert assert_shared_version(root) == version


def test_runtime_distribution(tmp_path):
    version = assert_shared_version(ROOT)
    source = tmp_path / 'source'
    shutil.copytree(PACKAGE, source, ignore=shutil.ignore_patterns('dist', '__pycache__'))
    # Real caches and tests must not become distributable package contents.
    cache = source / 'melange_runtime/__pycache__'
    cache.mkdir()
    (cache / 'leak.pyc').write_bytes(b'cache')
    (source / 'melange_runtime/test_leak.py').write_text('raise AssertionError')
    dist = tmp_path / 'dist'
    env = os.environ.copy()
    env.pop('PYTHONPATH', None)
    env.pop('PYTHONHOME', None)
    run(sys.executable, '-m', 'build', '--no-isolation', '--outdir', str(dist),
        str(source), cwd=tmp_path, env=env)
    sdist, = dist.glob('*.tar.gz')
    wheel, = dist.glob('*.whl')
    assert sdist.name == f'melange_runtime-{version}.tar.gz'
    assert wheel.name == f'melange_runtime-{version}-py3-none-any.whl'
    license_text = (PACKAGE / 'LICENSE').read_bytes()

    def metadata(raw):
        msg = BytesParser().parsebytes(raw)
        assert msg['Name'] == 'melange-runtime'
        assert msg['Version'] == version
        assert msg['Requires-Python'] == '>=3.12'
        assert msg['License-Expression'] == 'MIT'
        assert msg.get_all('License-File') == ['LICENSE']
        for minor in (12, 13, 14):
            assert f'Programming Language :: Python :: 3.{minor}' in msg.get_all('Classifier')

    def inspect_wheel(path):
        with zipfile.ZipFile(path) as archive:
            names = archive.namelist()
            assert not any('__pycache__' in n or '/tests/' in n or '/test_' in n for n in names)
            expected = {f'melange_runtime/{p.name}' for p in (PACKAGE / 'melange_runtime').glob('*.py')}
            assert {n for n in names if n.startswith('melange_runtime/')} == expected
            info = f'melange_runtime-{version}.dist-info/'
            metadata(archive.read(info + 'METADATA'))
            assert archive.read(info + 'licenses/LICENSE') == license_text

    inspect_wheel(wheel)
    extracted = tmp_path / 'unrelated'
    with tarfile.open(sdist) as archive:
        names = archive.getnames()
        assert not any('__pycache__' in n or '/tests/' in n or '/test_' in n for n in names)
        base = f'melange_runtime-{version}/'
        metadata(archive.extractfile(base + 'PKG-INFO').read())
        assert archive.extractfile(base + 'LICENSE').read() == license_text
        archive.extractall(extracted, filter='data')
    roundtrip = tmp_path / 'roundtrip'
    run(sys.executable, '-m', 'build', '--wheel', '--no-isolation', '--outdir',
        str(roundtrip), str(extracted / base), cwd=tmp_path, env=env)
    rebuilt, = roundtrip.glob('*.whl')
    inspect_wheel(rebuilt)
    venv = tmp_path / 'venv'
    run(sys.executable, '-m', 'venv', str(venv), cwd=tmp_path, env=env)
    python = str(venv / 'bin/python')
    run(python, '-m', 'pip', 'install', '--no-index', '--no-deps', str(wheel),
        cwd=tmp_path, env=env)
    # -I also excludes user site and the working directory from imports.
    probe = '''import importlib, importlib.metadata, pathlib, pkgutil, sys
import melange_runtime as runtime
assert runtime.__version__ == importlib.metadata.version('melange-runtime') == VERSION
assert pathlib.Path(runtime.__file__).is_relative_to(sys.prefix)
modules = list(pkgutil.iter_modules(runtime.__path__))
assert {'caml_module', 'caml_exceptions', 'caml_int32', 'caml_int64', 'caml_string', 'caml_array', 'belt'} <= {m.name for m in modules}
for module in modules:
    importlib.import_module('melange_runtime.' + module.name)
print(runtime.__version__)
'''.replace('VERSION', repr(version))
    assert run(python, '-I', '-c', probe, cwd=tmp_path, env=env).strip() == version
