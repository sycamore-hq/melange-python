# SPDX-License-Identifier: MIT
"""Documentation destinations, public instructions, and GitHub issue form contract."""
import importlib.util
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import parse_qs, unquote, urlsplit

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location('check_doc_links', ROOT / 'scripts/check_doc_links.py')
links = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(links)


def release_url(path):
    kind = 'tree' if (ROOT / path.split('#')[0]).is_dir() else 'blob'
    return f'https://github.com/sycamore-hq/melange-python/{kind}/v0.1.0/{path}'


def clean_opam_environment():
    env = dict(os.environ, OPAMROOTISOK='true', OPAMNOENVNOTICE='true',
               OPAMCOLOR='never')
    for name in ('OPAMVERBOSE', 'OPAMDEBUG', 'OPAMDEBUGSECTIONS'):
        env.pop(name, None)
    return env


def opam_environment():
    env = clean_opam_environment()
    # Resolve local switches from ROOT before executing outside the checkout.
    if not env.get('OPAMSWITCH'):
        env['OPAMSWITCH'] = subprocess.run(
            ['opam', 'switch', 'show', '--color=never'], cwd=ROOT, env=env,
            check=True, text=True, capture_output=True).stdout.strip()
        assert env['OPAMSWITCH'] and '\x1b' not in env['OPAMSWITCH']
    return env


def test_installed_documentation_links():
    result = subprocess.run(
        ['opam', 'exec', '--color=never', '--', 'dune', 'build',
         '-p', 'melange-python', '@install'], cwd=ROOT, env=opam_environment(),
        capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    with tempfile.TemporaryDirectory(prefix='installed-docs-') as temporary:
        outside = Path(temporary).resolve()
        assert not outside.is_relative_to(ROOT)
        copied = outside / 'melange-python'
        shutil.copytree(ROOT / '_build/install/default/doc/melange-python', copied)
        expected = {'CHANGES.md', 'COPYING', 'COPYING.LESSER', 'LICENSE',
                    'LICENSE.python-backend', 'README.md', 'compiler/LICENSE'}
        assert {p.relative_to(copied).as_posix() for p in copied.rglob('*')
                if p.is_file()} == expected
        checked = subprocess.run(
            [sys.executable, str(ROOT / 'scripts/check_doc_links.py'),
             '--root', str(copied)], cwd=outside, capture_output=True, text=True)
        assert checked.returncode == 0, checked.stdout + checked.stderr
        assert '0 errors' in checked.stdout


@pytest.mark.parametrize('name', ['CHANGES.md', 'README.md'])
def test_release_canonical_repository_urls(name):
    tracked = set(subprocess.run(
        ['git', 'ls-files', '-z'], cwd=ROOT, check=True,
        capture_output=True, text=True).stdout.split('\0'))
    prefix = 'https://github.com/sycamore-hq/melange-python/'
    checked = 0
    for destination in links.destinations((ROOT / name).read_text()):
        url = urlsplit(destination)
        if name == 'CHANGES.md':
            assert url.scheme and url.netloc, destination
        if not destination.startswith(prefix + 'blob/') and not destination.startswith(prefix + 'tree/'):
            continue
        relative = urlsplit(destination[len(prefix):])
        kind, tag, path = relative.path.split('/', 2)
        assert tag == 'v0.1.0', destination
        path = unquote(path)
        target = (ROOT / path).resolve()
        assert target.is_relative_to(ROOT), destination
        assert not relative.query, destination
        if kind == 'blob':
            assert path in tracked and target.is_file(), destination
            if relative.fragment:
                assert target.suffix.lower() == '.md', destination
                assert unquote(relative.fragment) in links.heading_slugs(target.read_text()), destination
        else:
            assert target.is_dir() and not relative.fragment, destination
            assert any(p.startswith(path.rstrip('/') + '/') for p in tracked), destination
        checked += 1
    assert checked > 0


def check(tmp_path, text, target='# Target\n'):
    (tmp_path / 'README.md').write_text(text)
    (tmp_path / 'guide.md').write_text(target)
    return links.check(tmp_path)[1]


@pytest.mark.parametrize('link', [
    '[guide](guide.md)', '[dir](docs)', '[self](#hello)',
    '[cross](guide.md#target)', '[encoded](guide%2Emd?plain=1#target)',
    '[reference][guide]\n\n[guide]: guide.md#target "Title"',
    '[guide][]\n\n[guide]: <guide.md#target>',
    '[guide]\n\n[guide]: guide.md#target',
    '[external](https://example.com/no.md#absent)', '[mail](mailto:a@example.com)',
])
def test_valid(tmp_path, link):
    (tmp_path / 'docs').mkdir()
    assert check(tmp_path, '# Hello\n' + link) == []


def test_duplicate_and_formatted_headings(tmp_path):
    assert check(tmp_path, '[one](guide.md#hello-world) [two](guide.md#hello-world-1) '
                 '[three](guide.md#hello-world-2) [collision](guide.md#hello-world-1-1)',
                 '# Hello `world`!\n## Hello *world*!\n## Hello world!\n## Hello world-1\n') == []
    assert links.heading_slugs('Title\n=====\n\n## Café & tea\n') == {'title', 'café--tea'}


@pytest.mark.parametrize('code', [
    '```md\n[bad](absent)\n# Hidden\n```',
    '~~~~\n[bad](absent)\n~~~\n# Hidden\n~~~~',
    '`[bad](absent)`', '`` `[bad](absent)` ``',
    '<!-- [bad](absent) -->',
])
def test_ignore_code(tmp_path, code):
    assert check(tmp_path, code) == []
    assert 'hidden' not in links.heading_slugs(code)


@pytest.mark.parametrize('link, message', [
    ('missing.md', 'missing file'), ('guide.md#absent', 'missing anchor'),
    ('#absent', 'missing anchor'), ('../outside.md', 'escapes repository'),
    ('file:///tmp/a.md', 'local machine'), ('/home/me/a.md', 'local machine'),
    ('/Users/me/a.md', 'local machine'), ('C:\\Users\\me\\a.md', 'local machine'),
    ('/tmp/a.md', 'local machine'), ('%2Fhome/me/a.md', 'local machine'),
])
def test_invalid(tmp_path, link, message):
    errors = check(tmp_path, f'[bad](<{link}>)')
    assert len(errors) == 1
    assert message in errors[0]


def test_balanced_and_space_paths(tmp_path):
    (tmp_path / 'guide(v2).md').write_text('# Details')
    (tmp_path / 'a b.md').write_text('# Details')
    assert check(tmp_path, '[v2](guide(v2).md#details) [space](<a b.md#details>)') == []


def test_symlink_escape(tmp_path):
    (tmp_path / 'escape.md').symlink_to(ROOT / 'README.md')
    assert 'escapes repository' in check(tmp_path, '[bad](escape.md)')[0]


def test_repository():
    result = subprocess.run([sys.executable, str(ROOT / 'scripts/check_doc_links.py')],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_issue_form():
    path = ROOT / '.github/ISSUE_TEMPLATE/bug_report.yml'
    assert path.read_text().startswith('# SPDX-License-Identifier: MIT')
    form = yaml.safe_load(path.read_text())
    assert isinstance(form['name'], str) and isinstance(form['description'], str)
    assert isinstance(form['body'], list) and len(form['body']) == 6
    ids = set()
    for field in form['body']:
        assert field['type'] in {'input', 'textarea'}
        assert re.fullmatch('[a-zA-Z0-9_-]+', field['id'])
        assert field['id'] not in ids
        ids.add(field['id'])
        assert isinstance(field['attributes']['label'], str)
        assert isinstance(field['attributes']['description'], str)
        assert field['validations']['required'] is True
    assert ids == {'summary', 'reproducer', 'behavior', 'revision', 'versions', 'environment'}


@pytest.mark.parametrize('name', ['README.md', 'templates/basic/README.md'])
def test_user_instructions(name):
    text = (ROOT / name).read_text()
    for phrase in ('Python 3.12+', '5.3.0', '32-bit', "two's-complement",
                   'int32', 'nativeint', 'int64', '64-bit', 'UTF-8', 'surrogateescape',
                   'bytearray', 'SomeBox', 'Some ()', 'Some None', 'Some (Some None)',
                   'bug', 'OCaml', 'opam', 'Dune', 'JavaScript', 'make check-no-js',
                   'make test-upstream', 'melange-runtime', 'runtime/python/',
                   'wheel', 'sdist', 'not yet published', 'PyPI', 'opam-repository',
                   'Stdlib', 'Belt', 'hello', '1.4142135623730951',
                   'cp -R templates/basic ../my-melange-python-app',
                   'cd ../my-melange-python-app'):
        assert phrase in text, (name, phrase)
    template = (ROOT / 'templates/basic/README.md').read_text()
    commands = [line for block in re.findall(r'```sh\n(.*?)```', template, re.S)
                for line in block.splitlines()]
    for command in commands:
        assert command in text


def test_ci_and_setup():
    workflow = yaml.safe_load((ROOT / '.github/workflows/ci.yml').read_text())
    steps = workflow['jobs']['test']['steps']
    assert any(step.get('name') == 'Check documentation links' and
               'make check-doc-links' in step['run'] for step in steps)
    assert 'PyYAML' in (ROOT / 'scripts/setup-dev.sh').read_text()
    assert 'markdown-it-py' in (ROOT / 'scripts/setup-dev.sh').read_text()
    makefile = (ROOT / 'Makefile').read_text()
    assert 'ifneq ($(wildcard .venv/bin/python),)' in makefile
    assert 'PYTHON := .venv/bin/python' in makefile
    assert 'check-doc-links:\n\t$(PYTHON) scripts/check_doc_links.py' in (ROOT / 'Makefile').read_text()


@pytest.mark.parametrize('text', [
    '[read the\nguide](missing.md)', '<file:///home/me/x>',
    '[text](<a missing file.md>)',
    '</home/me/x>', '<C:\\Users\\me\\x>', '[text](<missing file.md>)',
    '<a href="missing.md">read</a>', '<a href="file:///home/me/x">read</a>',
    '<img src="missing.png">', '<IMG SRC=missing.png>',
    '[id]:\n  missing.md\n\n[id]', '[id]:\n  <missing file.md>\n\n[id]',
    '![alt\nacross\nlines](missing.png)',
    '[![alt](guide.md)](missing.md)', '[![alt](missing.png)](guide.md)',
    '[`code`](missing.md)', '[outer [inner] label](missing.md "a title")',
])
def test_round_two_missing_destinations(tmp_path, text):
    assert check(tmp_path, text), text


@pytest.mark.parametrize('text', [
    '[read the\nguide](guide.md)', '![alt\nlines](guide.md)',
    '<https://example.com>', '<http://example.com>', '<mailto:a@example.com>',
    '<br>\n<!-- <file:///home/me/x> -->\n</a>',
    '[id]:\n  guide.md "title"\n\n[id]',
    '[id]:\n  <guide.md>\n\n[id]',
    '[![alt](guide.md)](guide.md#target)', '[`code`](guide.md)',
    '[x](guide.md "title")', "[x](guide.md 'title')", '[x](guide.md (title))',
    '<a\n href="guide.md#target">guide</a>', '<img src=guide.md>',
    '[not a\n\nlink](missing.md)', '[not a\n```\nignored\n```\nlink](missing.md)',
    '`<file:///home/me/x>`', '`` <file:///home/me/x> ` ``',
    '```\n<file:///home/me/x>\n```', '~~~\n<file:///home/me/x>\n~~~',
    '`<a href="missing.md">`', '```\n<a href="missing.md">\n```',
])
def test_round_two_valid_and_ignored(tmp_path, text):
    assert check(tmp_path, text) == [], text


@pytest.mark.parametrize('text', ['[read the\nguide](missing.md)', '<file:///home/me/x>'])
def test_round_one_cli_reproducers(tmp_path, text):
    (tmp_path / 'README.md').write_text(text)
    result = subprocess.run([sys.executable, str(ROOT / 'scripts/check_doc_links.py'),
                             '--root', str(tmp_path)], capture_output=True, text=True)
    assert result.returncode == 1, result.stdout + result.stderr
    assert 'missing.md' in result.stdout or 'local machine link' in result.stdout



def test_toolchain_directories_are_pruned(tmp_path):
    (tmp_path / 'README.md').write_text('# Valid project documentation\n')
    excluded = ['_opam/doc/pkg', '_build/default', '.venv/lib', 'venv/lib',
                '.git', '.pytest_cache', '__pycache__', 'node_modules/pkg', 'dist']
    for directory in excluded:
        path = tmp_path / directory
        path.mkdir(parents=True)
        (path / 'README.md').write_text('[broken dependency link](missing.md)')
    result = subprocess.run([sys.executable, str(ROOT / 'scripts/check_doc_links.py'),
                             '--root', str(tmp_path)], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert links.markdown_files(tmp_path) == [tmp_path / 'README.md']


def test_tracked_documentation_inventory():
    tracked = subprocess.check_output(['git', 'ls-files', '*.md'], cwd=ROOT, text=True)
    expected = {ROOT / name for name in tracked.splitlines()
                if not set(Path(name).parts) & links.EXCLUDED_DIRECTORIES
                and (not name.startswith('compiler/') or name == 'compiler/UPSTREAM.md')}
    scanned = set(links.markdown_files(ROOT))
    assert expected <= scanned
    for name in ('README.md', 'templates/basic/README.md', 'runtime/python/README.md',
                 'compiler/UPSTREAM.md', 'CHANGES.md', 'docs/release.md', 'docs/dogfood-gaps.md'):
        assert ROOT / name in scanned



@pytest.mark.parametrize('prefix', ['> ', '> > ', '- ', '* ', '+ ', '1. ', '2) ', '> - > '])
@pytest.mark.parametrize('wrapped', [False, True])
@pytest.mark.parametrize('target, status', [('missing.md', 1), ('guide.md', 0)])
def test_container_reference_cli(tmp_path, prefix, wrapped, target, status):
    # Includes the exact review reproducer with prefix='> ' and wrapped=False.
    continuation = re.sub(r'[-*+]|[0-9]+[.)]', lambda m: ' ' * len(m[0]), prefix)
    definition = '[guide]:\n' + continuation + target if wrapped else '[guide]: ' + target
    text = prefix + '[Read the guide][guide]\n' + prefix.rstrip() + '\n' + prefix + definition
    (tmp_path / 'README.md').write_text(text)
    (tmp_path / 'guide.md').write_text('# Guide\n')
    result = subprocess.run([sys.executable, str(ROOT / 'scripts/check_doc_links.py'),
                             '--root', str(tmp_path)], capture_output=True, text=True)
    assert result.returncode == status, result.stdout + result.stderr
    if status:
        assert 'missing.md' in result.stdout


@pytest.mark.parametrize('prefix', ['> ', '> > ', '- ', '1. ', '> - > '])
def test_container_multiline_inline(tmp_path, prefix):
    continuation = re.sub(r'[-*+]|[0-9]+[.)]', lambda m: ' ' * len(m[0]), prefix)
    assert check(tmp_path, prefix + '[read\n' + continuation + 'more](missing.md)')
    assert check(tmp_path, prefix + '[read\n' + continuation + 'more](guide.md)') == []
    assert check(tmp_path, prefix + '[read\n' + prefix.rstrip() + '\n' +
                 prefix + 'more](missing.md)') == []


@pytest.mark.parametrize('prefix', ['> ', '> > ', '- ', '1. ', '> - > '])
@pytest.mark.parametrize('fence', ['```', '~~~'])
def test_container_fences_and_headings(tmp_path, prefix, fence):
    continuation = re.sub(r'[-*+]|[0-9]+[.)]', lambda m: ' ' * len(m[0]), prefix)
    code = prefix + fence + '\n' + '\n'.join(continuation + line for line in
                     ('[guide]: missing.md', '[bad](missing.md)',
                      '<file:///home/me/x>', '# Hidden', fence))
    assert check(tmp_path, code) == []
    assert links.heading_slugs(code) == set()
    headings = prefix + '# Heading ###\n' + prefix + '## Heading\n'
    assert links.heading_slugs(headings) == {'heading', 'heading-1'}
    assert check(tmp_path, '[heading](guide.md#heading) [duplicate](guide.md#heading-1)',
                 headings) == []



@pytest.mark.parametrize('text', [
    '> ~~~\n> sample\n\n[guide](missing.md)',
    '- ~~~\n  sample\n\n[guide](missing.md)',
    '> > ```\n> > sample\n\n[guide](missing.md)',
])
def test_unclosed_container_fence_cli(tmp_path, text):
    (tmp_path / 'README.md').write_text(text)
    result = subprocess.run([sys.executable, str(ROOT / 'scripts/check_doc_links.py'),
                             '--root', str(tmp_path)], capture_output=True, text=True)
    assert result.returncode == 1, result.stdout + result.stderr
    assert 'README.md: missing file: missing.md' in result.stdout


def test_indented_code_and_setext_heading(tmp_path):
    assert check(tmp_path, '    [x](missing.md)\n    <file:///home/me/x>') == []
    assert check(tmp_path, '[heading](guide.md#formatted-code-heading)',
                 '*Formatted* `code` heading\n========================\n') == []
    assert links.heading_slugs('# [Link](guide.md) and ![alt](image.png)') == {'link-and-alt'}


def test_unused_reference_definitions(tmp_path):
    assert check(tmp_path, '> [unused]: missing.md')
    assert check(tmp_path, '- [unused]: missing.md')
    assert check(tmp_path, '[unused]: file:///home/me/x')



@pytest.mark.parametrize('text, status', [
    (r'<\\fileserver\share\guide.md>', 1),
    (r'`<\\fileserver\share\guide.md>`', 0),
    (r'<!-- <\\fileserver\share\guide.md> -->', 0),
    ('[upstream](//github.com/melange-re/melange)', 0),
    ('[local](/home/me/x)', 1), ('[local](///home/me/x)', 1),
    ('<a href="//github.com/melange-re/melange">upstream</a>', 0),
    ('[u]: //github.com/melange-re/melange\n\n[u]', 0),
    (r'``<\\fileserver\share\guide.md>``', 0),
    ('~~~\n' + r'<\\fileserver\share\guide.md>' + '\n~~~', 0),
    (r'[local](<\\fileserver\share\guide.md>)', 1),
    (r'<a href="\\fileserver\share\guide.md">local</a>', 1),
    (r'[unsafe](//github.com\share/guide.md)', 1),
])
def test_unc_and_network_path_cli(tmp_path, text, status):
    (tmp_path / 'README.md').write_text(text)
    result = subprocess.run([sys.executable, str(ROOT / 'scripts/check_doc_links.py'),
                             '--root', str(tmp_path)], capture_output=True, text=True)
    assert result.returncode == status, result.stdout + result.stderr
    if status:
        assert 'local machine link' in result.stdout



@pytest.mark.parametrize('directory', ['templates/basic', 'runtime/python'])
def test_standalone_documentation_copy(directory):
    with tempfile.TemporaryDirectory(prefix='standalone-docs-') as temporary:
        outside = Path(temporary).resolve()
        assert not outside.is_relative_to(ROOT)
        copied = outside / 'project'
        shutil.copytree(ROOT / directory, copied)
        result = subprocess.run([sys.executable, str(ROOT / 'scripts/check_doc_links.py'),
                                 '--root', str(copied)], capture_output=True, text=True)
        assert result.returncode == 0, result.stdout + result.stderr
        assert '0 errors' in result.stdout
        assert copied / 'README.md' in links.markdown_files(copied)


def test_template_canonical_repository_urls():
    prefix = 'https://github.com/sycamore-hq/melange-python/blob/main/'
    bug_url = 'https://github.com/sycamore-hq/melange-python/issues/new?template=bug_report.yml'
    destinations = list(links.destinations((ROOT / 'templates/basic/README.md').read_text()))
    checked = 0
    for destination in destinations:
        assert not destination.startswith('../'), destination
        if destination.startswith(prefix):
            url = urlsplit(destination[len(prefix):])
            target = (ROOT / unquote(url.path)).resolve()
            assert target.is_relative_to(ROOT)
            assert target.is_file(), destination
            if url.fragment:
                assert unquote(url.fragment) in links.heading_slugs(target.read_text()), destination
            checked += 1
    assert checked == 4
    assert bug_url in destinations
    form = parse_qs(urlsplit(bug_url).query)['template'][0]
    assert (ROOT / '.github/ISSUE_TEMPLATE' / form).is_file()


@pytest.mark.parametrize('name', ['CHANGES.md', 'docs/release.md'])
def test_release_documentation(name):
    text = (ROOT / name).read_text()
    assert text.startswith('<!-- SPDX-License-Identifier: MIT -->')
    for phrase in ('v0.1.0', 'Python 3.12+', '0.1.0', 'melange-runtime',
                   'templates/basic/', 'hello', '1.4142135623730951',
                   'not yet published to PyPI', 'public opam-repository'):
        assert phrase in text, (name, phrase)
    files, errors = links.check(ROOT)
    assert ROOT / name in files
    assert errors == []
    assert (name if name == 'CHANGES.md' else release_url(name)) in set(
        links.destinations((ROOT / 'README.md').read_text()))


@pytest.mark.parametrize('name', ['README.md', 'docs/release.md'])
def test_release_documents_seven_installed_files(name):
    text = ' '.join((ROOT / name).read_text().split())
    assert ('For v0.1.0, `doc/melange-python/CHANGES.md` joins the six '
            'documentation/license files recorded by the original ADR 0005 '
            'decision: seven installed files in `doc/melange-python/`.') in text


@pytest.mark.parametrize('name', ['CHANGES.md', 'README.md'])
def test_release_int64_semantics_references(name):
    text = ' '.join((ROOT / name).read_text().split())
    assert ('`int64` uses signed 64-bit wraparound as specified by '
            "[ADR 0002's representation table](" + release_url(
                'docs/adr/0002-value-representation.md#scalars-and-arithmetic') + ')') in text
    assert ('implemented in v0.1.0 via `melange_runtime.caml_int64`, superseding the '
            'older M2 "planned for M5" note in `docs/semantics.md`.') in text
    assert ('[semantics reference](' + release_url('docs/semantics.md') + ') '
            'for 32-bit integers (`int`, `int32`, `nativeint`), floats, '
            'strings/bytes, and options.') in text


@pytest.mark.parametrize('name', ['README.md', 'docs/release.md'])
def test_installation_uses_release_revision(name):
    text = (ROOT / name).read_text()
    commands = [line.strip() for block in re.findall(r'```sh\n(.*?)```', text, re.S)
                for line in block.splitlines()]
    repository = 'https://github.com/sycamore-hq/melange-python.git'
    assert [line for line in commands if line.startswith('opam pin add ')] == [
        f'opam pin add --no-action melange-python git+{repository}#v0.1.0']
    assert [line for line in commands if line.startswith('git clone ')] == [
        f'git clone --branch v0.1.0 --depth 1 {repository}']


@pytest.mark.parametrize('name', ['README.md', 'docs/release.md'])
def test_installation_initializes_new_opam_root(name):
    text = (ROOT / name).read_text()
    note = ('If this is a new opam installation, run `opam init --bare` '
            'before creating the switch.')
    normalized = ' '.join(text.split())
    assert note in normalized
    assert 'Existing initialized opam roots can proceed directly to switch creation.' in normalized
    assert text.index('opam init --bare') < text.index('opam switch create')


@pytest.mark.parametrize('name', ['README.md', 'docs/release.md'])
def test_installation_sets_opam_switch(name):
    text = (ROOT / name).read_text()
    assert 'eval "$(opam env --switch=melange-python --set-switch)"' in text
    assert 'opam env --switch=melange-python)' not in text


def test_release_tag_install_and_verification():
    text = (ROOT / 'docs/release.md').read_text()
    for command in (
        'opam switch create melange-python ocaml-base-compiler.5.3.0',
        'opam pin add --no-action melange-python '
        'git+https://github.com/sycamore-hq/melange-python.git#v0.1.0',
        'opam install melange-python', 'python3 -m pip install ./runtime/python',
        'python3 scripts/package_version.py --check',
        'python3 scripts/package_version.py --write',
        'dune build melange-python.opam', 'opam lint --strict melange-python.opam',
    ):
        assert command in text
    template = (ROOT / 'templates/basic/README.md').read_text()
    for block in re.findall(r'```sh\n(.*?)```', template, re.S):
        for command in block.splitlines():
            assert command in text
    destinations = set(links.destinations(text))
    assert {'../CHANGES.md', '../.github/workflows/ci.yml',
            '../.github/workflows/clean-install.yml'} <= destinations


def exact_dune_pin(opam):
    """Use opam's manifest parser, then accept only one conjunctive Dune pin."""
    opam_binary = shutil.which('opam')
    assert opam_binary is not None, 'opam must be available on PATH'
    env = clean_opam_environment()
    if isinstance(opam, Path):
        normalized = subprocess.run(
            [opam_binary, 'show', '--color=never', '--just-file', '--normalise',
             '--field=depends', str(opam)], env=env, capture_output=True, text=True)
    else:
        with tempfile.NamedTemporaryFile(mode='w', suffix='.opam') as manifest:
            manifest.write(opam)
            manifest.flush()
            normalized = subprocess.run(
                [opam_binary, 'show', '--color=never', '--just-file', '--normalise',
                 '--field=depends', manifest.name], env=env, capture_output=True, text=True)
    # Opam can report malformed/duplicate fields on stderr while exiting zero.
    if normalized.returncode != 0 or normalized.stderr.strip() or not normalized.stdout.strip():
        return None
    depends = normalized.stdout.strip()
    tokens = []
    lex = re.compile(r'\s+|"(?:\\.|[^"\\])*"|'
                     r'>=|<=|!=|[A-Za-z_][A-Za-z_0-9-]*|.', re.S)
    for match in lex.finditer(depends):
        raw = match[0]
        if raw.isspace():
            continue
        if raw.startswith('"'):
            # Fail closed on escapes in normalized package/version names.
            kind = 'opaque' if '\\' in raw else 'string'
            tokens.append((kind, raw[1:-1]))
        else:
            tokens.append(('token', raw))

    def group(items, start):
        pairs = {'[': ']', '{': '}', '(': ')'}
        stack = []
        for end in range(start, len(items)):
            kind, value = items[end]
            if kind != 'token':
                continue
            if value in pairs:
                stack.append(pairs[value])
            elif value in pairs.values():
                if not stack or stack.pop() != value:
                    raise ValueError('unbalanced opam group')
                if not stack:
                    return end
        raise ValueError('unterminated opam group')

    try:
        if not tokens or tokens[0] != ('token', '['):
            return None
        if group(tokens, 0) != len(tokens) - 1:
            return None
        # Only a flat list of package entries is accepted. Thus package-level
        # disjunctions/groups cannot make the Dune dependency optional.
        dependencies = tokens[1:-1]
        dune = []
        i = 0
        while i < len(dependencies):
            kind, name = dependencies[i]
            if kind != 'string':
                return None
            i += 1
            constraint = None
            if dependencies[i:i + 1] == [('token', '{')]:
                end = group(dependencies, i)
                constraint = dependencies[i + 1:end]
                i = end + 1
            if name == 'dune':
                dune.append(constraint)
        if len(dune) != 1 or not dune[0]:
            return None

        atoms = []
        constraint = dune[0]
        i = 0
        flags = {'=': '--eq', '>=': '--geq', '<=': '--leq',
                 '>': '--gt', '<': '--lt', '!=': '--neq'}
        while i < len(constraint):
            operator, version = constraint[i:i + 2]
            if operator[0] != 'token' or operator[1] not in flags or version[0] != 'string':
                return None
            if not version[1] or version[1].startswith('-'):
                return None
            atoms.append((operator[1], version[1]))
            i += 2
            if i < len(constraint):
                if constraint[i] != ('token', '&') or i + 1 == len(constraint):
                    return None
                i += 1
        pins = {version for operator, version in atoms if operator == '='}
        if len(pins) != 1:
            return None
        pin = pins.pop()
        for operator, version in atoms:
            result = subprocess.run([opam_binary, 'admin', 'compare-versions',
                                     pin, flags[operator], version],
                                    env=env, capture_output=True, text=True)
            if result.returncode != 0:
                return None
        return pin
    except (ValueError, IndexError):
        return None


def test_exact_dune_pin_from_package():
    assert exact_dune_pin(ROOT / 'melange-python.opam') == '3.24.2'


@pytest.mark.parametrize('settings', [
    {'OPAMVERBOSE': '1'}, {'OPAMDEBUG': '1'},
    {'OPAMDEBUGSECTIONS': '*'},
    {'OPAMVERBOSE': '1', 'OPAMDEBUG': '1', 'OPAMDEBUGSECTIONS': '*'},
])
def test_exact_dune_pin_ignores_ambient_opam_diagnostics(monkeypatch, settings):
    monkeypatch.delenv('OPAMROOTISOK', raising=False)
    monkeypatch.setenv('OPAMNOENVNOTICE', 'false')
    monkeypatch.setenv('OPAMCOLOR', 'always')
    for name, value in settings.items():
        monkeypatch.setenv(name, value)
    env = clean_opam_environment()
    assert env['OPAMROOTISOK'] == env['OPAMNOENVNOTICE'] == 'true'
    assert env['OPAMCOLOR'] == 'never'
    assert not {'OPAMVERBOSE', 'OPAMDEBUG', 'OPAMDEBUGSECTIONS'} & env.keys()
    assert opam_environment()['OPAMROOTISOK'] == 'true'
    assert 'OPAMROOTISOK' not in os.environ
    assert exact_dune_pin(ROOT / 'melange-python.opam') == '3.24.2'
    assert exact_dune_pin((ROOT / 'melange-python.opam').read_text()) == '3.24.2'
    for source in (
        'depends: ["dune" {= "3.24.2"}]\ndepends: []',
        'depends: []\ndepends: ["dune" {= "3.24.2"}]',
        'depends: ["dune" {= "3.24.2"}',
    ):
        assert exact_dune_pin('opam-version: "2.0"\n' + source) is None


@pytest.mark.parametrize('operator', ['>=', '<=', '!=', '==', None])
def test_exact_dune_pin_rejects_non_equality(operator):
    opam = (ROOT / 'melange-python.opam').read_text()
    original = '& = "3.24.2"'
    assert original in opam
    replacement = '' if operator is None else f'& {operator} "3.24.2"'
    mutated = opam.replace(original, replacement, 1)
    assert exact_dune_pin(mutated) is None


@pytest.mark.parametrize('constraint', [
    '>= "3.21" & = "3.24.2" | >= "3.25"',
    '(= "3.24.2" | = "3.25.0")', '!(= "3.24.2")',
    '= "3.24.2" & with-test', '= "3.24.2" & with-doc',
    '= "3.24.2" & dev', '= "3.24.2" & post',
    '>= "3.24.2"', '<= "3.24.2"', '!= "3.24.2"',
    '== "3.24.2"', '>= "3.21"',
    '>= "3.25" & = "3.24.2"', '= "3.24.2" & = "3.24.3"',
    '!= "3.24.2" & = "3.24.2"', '> "3.24.2" & = "3.24.2"',
    '< "3.24.2" & = "3.24.2"', '<= "3.24.1" & = "3.24.2"',
    '>= "3.24.10" & = "3.24.2"',
    '= 3.24.2', '= "3.24.2" unknown', '= "3.24.2" &',
    '& = "3.24.2"', '= "3.24.2" && >= "3.21"',
    '= "3.24.2" "dune"', '',
])
def test_exact_dune_pin_rejects_constraint_forms(constraint):
    assert exact_dune_pin('opam-version: "2.0"\ndepends: ["dune" {' + constraint + '}]') is None


@pytest.mark.parametrize('source', [
    'depends: []', 'depends: ["dune"]',
    'depends: ["dune" {= "3.24.2"} "dune" {= "3.24.2"}]',
    'depends: ["dune" {= "3.24.2"} "dune"]',
    '# depends: ["dune" {= "3.24.2"}]',
    'depopts: ["dune" {= "3.24.2"}]',
    'depends: []\ndepopts: ["dune" {= "3.24.2"}]',
    'description: "depends: [dune]"',
    'description: """depends: ["dune" {= "3.24.2"}]"""',
    'url { depends: ["dune" {= "3.24.2"}] }',
    'depends: ["other" {with-test & dune = "3.24.2"}]',
    'depends: ["other"]\ndepends: ["dune" {= "3.24.2"}]',
    'depends: ["dune" {= "3.24.2"}]\ndepends: []',
    'depends: "dune"', 'depends: ["dune" {= "3.24.2"}',
    'depends: ["dune" {= "3.24.2"]}',
])
def test_exact_dune_pin_rejects_missing_duplicate_or_misplaced_entries(source):
    assert exact_dune_pin('opam-version: "2.0"\n' + source) is None


@pytest.mark.parametrize('constraint', [
    '= "3.24.2"', '>= "3.21" & = "3.24.2"',
    '= "3.24.2" & = "3.24.2"',
    '> "3.21" & <= "3.24.2" & < "3.25" & != "3.24.1" & = "3.24.2"',
    '>= "3.24~rc1" & = "3.24.2"',
    '>= "3.21" # | >= "3.25"\n & = "3.24.2"',
])
def test_exact_dune_pin_accepts_consistent_conjunctions(constraint):
    source = ('description: """depends: ["dune" {= "9"}] # |"""\n'
              '# "dune" {= "8"}\n'
              'depopts: ["dune" {= "7"}]\n'
              'depends: ["other" {with-test | with-doc} "dune" {' + constraint + '}]')
    assert exact_dune_pin('opam-version: "2.0"\n' + source) == '3.24.2'


def test_exact_dune_pin_rejects_block_comment_reproducer():
    source = (ROOT / 'melange-python.opam').read_text().replace(
        'depends: [',
        '(* Example 1) depends: ["dune" {= "3.24.2"}] (end example *)\n'
        'x-old-depends: [', 1)
    assert exact_dune_pin(source) is None


@pytest.mark.parametrize('source', [
    '(* outer (* inner *) "dune" {= "3.24.2"} *)',
    'description: """depends: ["dune" {= "3.24.2"}]"""',
    'depends: [("dune" {= "3.24.2"} | "foo")]',
    'depends: ["dune" {= "3.24.2"} | "foo"]',
    'depends: ["dune" {= "3.24.2" & build}]',
])
def test_exact_dune_pin_rejects_opam_comment_and_package_or_forms(source):
    assert exact_dune_pin('opam-version: "2.0"\n' + source) is None


def test_exact_dune_pin_opam_resolution_without_switch(monkeypatch):
    monkeypatch.delenv('OPAMSWITCH', raising=False)
    monkeypatch.setenv('OPAMCOLOR', 'always')
    monkeypatch.setenv('CLICOLOR_FORCE', '1')
    assert shutil.which('opam') is not None
    assert exact_dune_pin(ROOT / 'melange-python.opam') == '3.24.2'


@pytest.mark.parametrize('name', ['CHANGES.md', 'docs/release.md', 'README.md'])
def test_release_dune_executable_and_language_versions(name):
    pinned = exact_dune_pin(ROOT / 'melange-python.opam')
    assert pinned is not None, 'Dune dependency must have an exact equality pin'
    language = re.search(r'\(lang dune ([0-9.]+)\)',
                         (ROOT / 'dune-project').read_text())[1]
    assert f'(lang dune {language})' in (ROOT / 'templates/basic/dune-project').read_text()
    text = (ROOT / name).read_text()
    assert f'Dune {pinned}' in text
    assert 'pins and installs' in text
    assert 'Dune language version' in text
    assert f'(lang dune {language})' in text
    assert not re.search(r'Dune\s+3\.21\+', text)


@pytest.mark.parametrize('name', ['CHANGES.md', 'README.md'])
def test_release_licensing_provenance(name):
    text = (ROOT / name).read_text()
    prose = ' '.join(text.split())
    for phrase in ('Project-authored Python backend', 'LGPL-2.1-or-later',
                   'opam package metadata', 'Vendored upstream Melange',
                   'LGPL-3.0-or-later', 'additional linking permission',
                   'top-level notice', 'Individual vendored files and embedded subtrees',
                   'LGPL-2.1 with the OCaml linking exception',
                   'Embedded MIT-licensed subtrees',
                   'Redistributors must check per-file headers and embedded license files',
                   'project-authored test code use **MIT**',
                   'Adapted upstream Stdlib and Belt overrides',
                   'OCaml/INRIA LGPL-2.1 with linking exception',
                   'Ported upstream test fixtures', 'per-file license notices',
                   'LGPL-2.1-or-later AND MIT',
                   'upstream-derived portions under LGPL',
                   'project-authored additions under MIT'):
        assert phrase in prose, (name, phrase)
    paths = {'compiler/LICENSE.python-backend', 'compiler/LICENSE',
            'compiler/COPYING', 'compiler/COPYING.LESSER', 'LICENSE',
            'compiler/jscomp/core/lambda_simplif.cppo.ml',
            'compiler/jscomp/js_parser/flow_LICENSE',
            'compiler/jscomp/js_parser/sedlex_LICENSE', 'compiler/vendor/pp/LICENSE.md',
            'runtime/python/LICENSE', 'docs/adr/0001-repo-layout-and-licensing.md',
            'stdlib-py/overrides/', 'belt-py/overrides/', 'lib/py/', 'templates/',
            'tests/', 'tests/tco/positions/test_simple_tailcall.ml'
            }
    expected = {p if name == 'README.md' and p in {'LICENSE', 'compiler/LICENSE'}
                else release_url(p) for p in paths}
    assert expected <= set(links.destinations(text))


def test_release_local_only_tag_publication_before_tag_ci():
    text = (ROOT / 'docs/release.md').read_text()
    step4 = text.split('4. Check for the target tag', 1)[1].split(
        '5. Verify **clean-install.yml on the tag**', 1)[0]
    absent, local, remote = re.split(
        r'\*\*Present locally only \(interrupted push\):\*\*|'
        r'\*\*Present on origin:\*\*', step4)
    assert '**Absent locally and on origin:**' in absent
    assert "git tag -a v0.1.0 TESTED_MAIN_SHA" in absent
    lookup = "git ls-remote --tags origin refs/tags/v0.1.0 'refs/tags/v0.1.0^{}'"
    push = 'git push --no-follow-tags origin refs/tags/v0.1.0'
    assert absent.count(push) == local.count(push) == 1
    assert 'git push origin refs/tags/v0.1.0' not in step4
    creation = absent.index("git tag -a v0.1.0 TESTED_MAIN_SHA")
    tag_object = absent.index('git rev-parse refs/tags/v0.1.0', creation)
    assert creation < tag_object < absent.index(push) < absent.rindex(lookup)
    checks = ['git cat-file -t refs/tags/v0.1.0',
              "git rev-parse 'refs/tags/v0.1.0^{commit}'", push, lookup]
    positions = [local.index(command) for command in checks]
    assert positions == sorted(positions)
    assert 'Require type `tag`' in local
    assert 'Resolve any mismatch before proceeding' in local
    assert 'TESTED_MAIN_SHA' in local[local.index(lookup):]
    assert 'before Step 5' in local[local.index(lookup):]
    assert 'object ID must match origin' in remote
    assert 'TESTED_MAIN_SHA' in remote
    assert 'Do not replace or force-push' in step4
    for block in re.findall(r'```sh\n(.*?)```', step4, re.S):
        assert '--force' not in block
        assert not re.search(r'git push[^\n]*(?:\s-f(?:\s|$)|\+)', block)
