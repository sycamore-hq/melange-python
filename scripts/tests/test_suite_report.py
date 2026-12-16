# SPDX-License-Identifier: MIT
"""Report accounting, coverage validation, publication and checked-in evidence."""
import importlib.util
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tomllib
from urllib.parse import unquote

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / 'scripts/suite_report.py'
spec = importlib.util.spec_from_file_location('suite_report', SCRIPT)
report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(report)


@pytest.fixture
def data():
    files = [dict(path=f'tests/{name}.ml', status=status, reason_category=category)
             for name, status, category in [('pass', 'applicable', 'portable'),
                 ('compile', 'applicable', 'portable'), ('execute', 'applicable', 'portable'),
                 ('timeout', 'applicable', 'portable'), ('helper', 'support', 'support'),
                 ('skip_a', 'skip', 'javascript_api'), ('skip_b', 'skip', 'javascript_api'),
                 ('skip_c', 'skip', 'raw_javascript')]]
    rows = [dict(path=f'tests/{name}.ml', status=status, phase=phase, first_error=error)
            for name, status, phase, error in [('pass', 'pass', 'done', ''),
                ('compile', 'compile_error', 'compile', 'Error: shared'),
                ('execute', 'execution_error', 'execute', 'Error: shared'),
                ('timeout', 'timeout', 'execute', 'execute exceeded 30s timeout')]]
    # Deliberately misleading cached aggregates: only actual entries count.
    return {'results': rows, 'counts': {'pass': 100}, 'applicable': 100}, {'files': files}


def test_counts_grouping_and_determinism(data):
    results, classification = data
    summary, compact, markdown = report.render(*data)
    assert summary == 'applicable=4 pass=1 (25.00%) fail=3 skip=3'
    for row in ('| Compile error | 1 |', '| Execution error | 1 |', '| **Timeout** | 1 |',
                '| Support (excluded from test totals) | 1 |', '| Test total (applicable + skip) | 7 |'):
        assert row in compact
    assert '### `Error: shared` (2)' in markdown
    assert markdown.index('### `Error: shared`') < markdown.index('### `execute exceeded')
    assert 'tests/compile.ml) — compile_error / compile' in markdown
    assert 'tests/execute.ml) — execution_error / execute' in markdown
    assert 'tests/timeout.ml) — **TIMEOUT** / execute' in markdown
    assert markdown.index('### javascript_api (2)') < markdown.index('### raw_javascript (1)')
    assert 'tests/skip_a.ml)' in markdown and 'tests/skip_b.ml)' in markdown
    results['results'].reverse()
    classification['files'].reverse()
    assert report.render(*data) == (summary, compact, markdown)


@pytest.mark.parametrize('mutation, message', [
    ('missing', 'missing='), ('extra', 'extra='), ('duplicate', 'duplicate results'),
    ('invalid', 'invalid results status'), ('support', 'extra='), ('phase', 'invalid phase'),
    ('classification_duplicate', 'duplicate classification'), ('error', 'missing first_error')])
def test_rejects_invalid_coverage(data, mutation, message):
    results, classification = data
    if mutation == 'missing':
        results['results'].pop()
    elif mutation in ('extra', 'support'):
        results['results'].append(dict(path='tests/helper.ml' if mutation == 'support' else 'extra.ml',
                                       status='pass', phase='done'))
    elif mutation == 'duplicate':
        results['results'].append(results['results'][0])
    elif mutation == 'invalid':
        results['results'][0]['status'] = 'skip'
    elif mutation == 'phase':
        results['results'][0]['phase'] = 'compile'
    elif mutation == 'classification_duplicate':
        classification['files'].append(classification['files'][0])
    else:
        results['results'][1]['first_error'] = ''
    with pytest.raises(ValueError, match=message):
        report.render(*data)


def write_inputs(tmp_path, data):
    results, classification = data
    result_path, manifest = tmp_path / 'results.json', tmp_path / 'classification.toml'
    result_path.write_text(json.dumps(results))
    manifest.write_text('\n'.join('[[files]]\n' + '\n'.join(f'{k} = {json.dumps(v)}' for k, v in e.items())
                                  for e in classification['files']))
    return [sys.executable, str(SCRIPT), '--results', str(result_path), '--classification', str(manifest),
            '--output', str(tmp_path / 'dashboard.md')]


@pytest.mark.parametrize('explicit', [False, True])
def test_cli_summary_and_repeatability(tmp_path, data, explicit):
    command = write_inputs(tmp_path, data)
    github = tmp_path / 'github-summary.md'
    summary = tmp_path / 'summary.md'
    env = dict(os.environ, GITHUB_STEP_SUMMARY=str(github))
    command += ['--summary-file', str(summary)]
    if explicit:
        command += ['--github-step-summary']
    first = subprocess.run(command, env=env, text=True, capture_output=True, check=True)
    assert first.stdout == 'applicable=4 pass=1 (25.00%) fail=3 skip=3\n'
    assert summary.read_text() == github.read_text()
    assert first.stdout in github.read_text()
    assert '| **Timeout** | 1 |' in github.read_text()
    before = (tmp_path / 'dashboard.md').read_bytes()
    subprocess.run(command, env=env, check=True, capture_output=True)
    assert (tmp_path / 'dashboard.md').read_bytes() == before


def test_cli_validation_is_clean(tmp_path, data):
    data[0]['results'].pop()
    command = write_inputs(tmp_path, data)
    proc = subprocess.run(command, text=True, capture_output=True)
    assert proc.returncode == 2
    assert 'coverage mismatch' in proc.stderr and 'Traceback' not in proc.stderr
    assert not (tmp_path / 'dashboard.md').exists()


def test_empty_and_all_pass():
    assert report.render({'results': []}, {'files': []})[0] == 'applicable=0 pass=0 (0.00%) fail=0 skip=0'
    assert report.render({'results': [dict(path='x.ml', status='pass', phase='done')]},
                         {'files': [dict(path='x.ml', status='applicable')]})[0] == 'applicable=1 pass=1 (100.00%) fail=0 skip=0'


def test_diagnostics_hide_machine_paths_and_escape_markdown(data):
    data[0]['results'][1]['first_error'] = 'Error: /tmp/run-abc/file.py | <bad> `value`'
    text = report.render(*data)[2]
    assert '/tmp/' not in text
    assert '### `` Error: <absolute-path> | <bad> `value` `` (1)' in text


def test_committed_dashboard():
    path = ROOT / 'docs/test-dashboard.md'
    text = path.read_text()
    assert text.startswith('<!-- SPDX-License-Identifier: MIT -->\n')
    summary = re.search(r'^applicable=(\d+) pass=(\d+) \((\d+\.\d{2})%\) fail=(\d+) skip=(\d+)$', text, re.M)
    assert summary
    applicable, passed, rate, failed, skipped = summary.groups()
    manifest = tomllib.loads((ROOT / 'tests/melange-suite/classification.toml').read_text())
    counts = {s: sum(e['status'] == s for e in manifest['files']) for s in ('applicable', 'skip', 'support')}
    assert int(applicable) == counts['applicable'] == int(passed) + int(failed)
    assert int(skipped) == counts['skip']
    assert rate == f'{100 * int(passed) / int(applicable):.2f}'
    assert f'| Support (excluded from test totals) | {counts["support"]} |' in text
    for category, count in manifest['summary']['skip_by_reason'].items():
        assert f'### {category} ({count})' in text
    links = re.findall(r'\]\(([^)]+)\)', text)
    assert links
    for target in links:
        assert not Path(target).is_absolute()
        assert (path.parent / unquote(target)).exists(), target
    assert 'python3 scripts/run_melange_suite.py\npython3 scripts/suite_report.py' in text


def test_ci_publication():
    text = (ROOT / '.github/workflows/ci.yml').read_text()
    assert 'scripts/run_melange_suite.py' in text
    assert 'scripts/suite_report.py --output _build/melange-suite/test-dashboard.md --github-step-summary' in text
    assert 'TMPDIR: ${{ github.workspace }}/../opam-tmp' in text
    assert 'mkdir -p "$TMPDIR"' in text
    assert 'uses: actions/upload-artifact@v4' in text and 'if: always()' in text
    assert '_build/melange-suite/results.json' in text



def test_division_diagnostics_remain_separate(data):
    data[0]['results'][1]['first_error'] = 'FAIL operator /: 1 vs 0'
    data[0]['results'][2]['first_error'] = 'FAIL operator /.: 1 vs 0'
    markdown = report.render(*data)[2]
    assert '### `FAIL operator /: 1 vs 0` (1)' in markdown
    assert '### `FAIL operator /.: 1 vs 0` (1)' in markdown
    assert '<absolute-path>' not in markdown


@pytest.mark.parametrize('diagnostic, expected', [
    ('**literal** or [expr](term)', '`**literal** or [expr](term)`'),
    ('`value`', '`` `value` ``'),
    ('before ``value`` after', '```before ``value`` after```'),
    ('```value`', '```` ```value` ````'),
    ('<absolute-path> | _value_', '`<absolute-path> | _value_`'),
])
def test_diagnostic_headings_render_literal_markdown(data, diagnostic, expected):
    data[0]['results'][1]['first_error'] = diagnostic
    markdown = report.render(*data)[2]
    assert f'### {expected} (1)' in markdown


@pytest.mark.parametrize('path', ['/tmp/run-abc/file.py', '/home/example/work/file.ml',
                                  '/usr/bin/python3', '/.cache/build/file.py'])
def test_normalize_machine_paths_only(path):
    assert report.diagnostic(f'Error: {path}: failed') == 'Error: <absolute-path>: failed'
    assert report.diagnostic('FAIL operator /: 1 vs 0') == 'FAIL operator /: 1 vs 0'
    assert report.diagnostic('FAIL operator /.: 1 vs 0') == 'FAIL operator /.: 1 vs 0'


@pytest.mark.parametrize('operator', ['/', '/.', '/~', '/+', '//', '/='])
def test_normalization_preserves_ocaml_operators(operator):
    error = f'FAIL operator {operator}: 1 vs 0'
    assert report.diagnostic(error) == error



def test_closing_tags_remain_separate_failure_groups(data):
    data[0]['results'][1]['first_error'] = 'unexpected </div>'
    data[0]['results'][2]['first_error'] = 'unexpected </span>'
    markdown = report.render(*data)[2]
    assert '### `unexpected </div>` (1)' in markdown
    assert '### `unexpected </span>` (1)' in markdown
    assert '<absolute-path>' not in markdown


@pytest.mark.parametrize('text', [
    'unexpected </div>', 'unexpected </span>',
    'https://example.com/path/file.ml', 'file:///tmp/build/file.ml',
    'single /div and /span', 'relative/path/file.ml',
])
def test_normalization_preserves_non_filesystem_tokens(text):
    assert report.diagnostic(text) == text


@pytest.mark.parametrize('prefix, suffix', [('', ''), ('Error: ', ':'),
    ('Error:', ':'), ('"', '"'), ("'", "'"), ('(', ')')])
def test_normalize_multisegment_paths_at_token_boundaries(prefix, suffix):
    assert report.diagnostic(prefix + '/runner/work/build/file.ml' + suffix) == (
        prefix + '<absolute-path>' + suffix)
    assert report.diagnostic(prefix + str(ROOT / 'tests/example.ml') + suffix) == (
        prefix + 'tests/example.ml' + suffix)


@pytest.mark.parametrize('diagnostic', [
    'FAIL "a  b" vs "a b"', ' leading', 'trailing ', ' both ',
    '  both  ', '   ', '` ticks `', 'line1\r\nline2\rline3\nline4',
])
def test_inline_code_preserves_whitespace(diagnostic):
    expected = re.sub(r'\r\n?|\n', ' ', diagnostic)
    rendered = report.inline_code(diagnostic)
    fence = re.match(r'`+', rendered).group()
    assert rendered.endswith(fence)
    # Independently apply CommonMark's code-span whitespace rules.
    parsed = rendered[len(fence):-len(fence)]
    if parsed.startswith(' ') and parsed.endswith(' ') and parsed.strip(' '):
        parsed = parsed[1:-1]
    assert parsed == expected


@pytest.mark.parametrize('diagnostic', [
    'FAIL "a  b" vs "a b"', ' leading', 'trailing ', ' both ', '  both  ',
    '   ', '`value`', '**literal** or [expr](term)', 'unexpected </div>',
])
def test_parsed_commonmark_code_text(diagnostic):
    # The optional parser is used by the dedicated parser-enabled regression run;
    # production reporting and the ordinary tool tests require only the stdlib.
    markdown_it = pytest.importorskip('markdown_it')
    tokens = markdown_it.MarkdownIt().parse('### ' + report.inline_code(diagnostic) + ' (1)')
    assert [(token.type, token.content) for token in tokens[1].children] == [
        ('code_inline', diagnostic), ('text', ' (1)')]


def test_report_preserves_space_mismatch(data):
    data[0]['results'][1]['first_error'] = 'FAIL "a  b" vs "a b"'
    assert '### `FAIL "a  b" vs "a b"` (1)' in report.render(*data)[2]



@pytest.mark.parametrize('left, right', [
    ('build+linux/file.ml', 'build+macos/file.ml'),
    ('user@linux/file.ml', 'user@macos/file.ml'),
    ('~linux/file.ml', '~macos/file.ml'),
    ('build=linux/file.ml', 'build=macos/file.ml'),
    ('build+linux/@user/~cache/file.ml', 'build+macos/@user/~cache/file.ml'),
    ('build/file+linux@~=.ml', 'build/file+macos@~=.ml'),
    ('build%linux/file.ml', 'build%macos/file.ml'),
    ('λ-linux/file.ml', 'λ-macos/file.ml'),
])
def test_complete_posix_paths_share_one_failure_group(data, left, right):
    data[0]['results'][1]['first_error'] = f'Error: "/tmp/{left}": failed'
    data[0]['results'][2]['first_error'] = f'Error: "/tmp/{right}": failed'
    markdown = report.render(*data)[2]
    assert '### `Error: "<absolute-path>": failed` (2)' in markdown
    assert markdown.count('### `Error:') == 1
    assert left not in markdown and right not in markdown



@pytest.mark.parametrize('quote', ['"', "'"])
def test_quoted_paths_with_spaces_share_failure_group(data, quote):
    for row, platform in zip(data[0]['results'][1:3], ['linux', 'macos']):
        row['first_error'] = f'File {quote}/tmp/build {platform}/file.ml{quote}, line 7'
    markdown = report.render(*data)[2]
    assert f'### `File {quote}<absolute-path>{quote}, line 7` (2)' in markdown
    assert 'build linux' not in markdown and 'build macos' not in markdown


@pytest.mark.parametrize('quote', ['"', "'"])
def test_multiple_quoted_space_paths_keep_intervening_text(quote):
    text = f'{quote}/tmp/a b/x.ml{quote} vs {quote}/tmp/c d/y.ml{quote}'
    assert report.diagnostic(text) == f'{quote}<absolute-path>{quote} vs {quote}<absolute-path>{quote}'


@pytest.mark.parametrize('quote', ['"', "'"])
def test_quoted_prose_normalizes_only_embedded_path_tokens(quote):
    text = f'{quote}expected /foo/bar got /baz/qux{quote}'
    assert report.diagnostic(text) == f'{quote}expected <absolute-path> got <absolute-path>{quote}'
    text = f'{quote}see /tmp/a/b and /tmp/c/d{quote}'
    assert report.diagnostic(text) == f'{quote}see <absolute-path> and <absolute-path>{quote}'


@pytest.mark.parametrize('quote', ['"', "'"])
def test_quoted_repository_root_and_relative_filename_with_spaces(monkeypatch, quote):
    monkeypatch.setattr(report, 'ROOT', Path('/tmp/repo root'))
    assert report.diagnostic(f'File {quote}/tmp/repo root/tests/a b.ml{quote}, line 7') == (
        f'File {quote}tests/a b.ml{quote}, line 7')


@pytest.mark.parametrize('quote', ['"', "'"])
@pytest.mark.parametrize('text', ['</div>', '</span>', 'https://example.com/a b/c',
                                 'https://example.com/a /b/c', 'file:///tmp/a b/c',
                                 '/', '/.', '/~', '/+', '//', '/='])
def test_quoted_tags_urls_and_operators_are_preserved(quote, text):
    assert report.diagnostic(quote + text + quote) == quote + text + quote


def test_contraction_does_not_swallow_single_quoted_path():
    assert report.diagnostic("can't read '/tmp/a b/c.ml'") == "can't read '<absolute-path>'"


@pytest.mark.parametrize('quote', ['"', "'"])
def test_quoted_punctuation_unicode_and_spaces(quote):
    path = '/tmp/build +@~=λ%/file name.ml'
    assert report.diagnostic(quote + path + quote) == quote + '<absolute-path>' + quote


@pytest.mark.parametrize('quote, root', [('"', '/tmp/repo "root"'), ("'", "/tmp/repo 'root'")])
def test_escaped_quotes_in_repository_path(monkeypatch, quote, root):
    monkeypatch.setattr(report, 'ROOT', Path(root))
    escaped = (root + '/tests/a b.ml').replace(quote, '\\' + quote)
    assert report.diagnostic(quote + escaped + quote) == quote + 'tests/a b.ml' + quote


@pytest.mark.parametrize('quote, other', [('"', "'"), ("'", '"')])
def test_other_quote_character_in_filename(quote, other):
    assert report.diagnostic(f'{quote}/tmp/a{other} b/c.ml{quote}') == (
        quote + '<absolute-path>' + quote)


@pytest.mark.parametrize('quote', ['"', "'"])
def test_quoted_operator_prose_keeps_distinct_groups(data, quote):
    errors = [f'FAIL {quote}/ vs /.{quote}', f'FAIL {quote}/ vs /+{quote}']
    for row, error in zip(data[0]['results'][1:3], errors):
        row['first_error'] = error
    markdown = report.render(*data)[2]
    for error in errors:
        assert f'### `{error}` (1)' in markdown
    assert '<absolute-path>' not in markdown


@pytest.mark.parametrize('quote', ['"', "'"])
def test_slash_prefixed_quoted_prose_keeps_embedded_path_separator(quote):
    assert report.diagnostic(f'FAIL {quote}/a/b vs /c/d{quote}') == (
        f'FAIL {quote}<absolute-path> vs <absolute-path>{quote}')


@pytest.mark.parametrize('quote', ['"', "'"])
@pytest.mark.parametrize('separator', [': expected ', ', expected ', '; expected '])
def test_quoted_path_diagnostic_suffix_keeps_distinct_groups(data, quote, separator):
    for row, value in zip(data[0]['results'][1:3], [1, 2]):
        row['first_error'] = f'FAIL {quote}/a/b{separator}{value}{quote}'
    markdown = report.render(*data)[2]
    for value in [1, 2]:
        assert f'### `FAIL {quote}<absolute-path>{separator}{value}{quote}` (1)' in markdown


@pytest.mark.parametrize('quote', ['', '"', "'"])
@pytest.mark.parametrize('sequence', ['/+/+', '/./.', '/=/~', '/+/.', '/~ /='])
def test_pure_operator_path_sequences_are_preserved(quote, sequence):
    error = f'FAIL {quote}{sequence}{quote}'
    assert report.diagnostic(error) == error


@pytest.mark.parametrize('quote', ['', '"', "'"])
def test_operator_path_sequences_keep_distinct_groups(data, quote):
    errors = [f'FAIL {quote}/+/+{quote}', f'FAIL {quote}/./.{quote}',
              f'FAIL {quote}/+/.{quote}', f'FAIL {quote}/=/~{quote}']
    for pair in [errors[:2], errors[2:]]:
        for row, error in zip(data[0]['results'][1:3], pair):
            row['first_error'] = error
        markdown = report.render(*data)[2]
        for error in pair:
            assert f'### `{error}` (1)' in markdown
        assert '<absolute-path>' not in markdown


@pytest.mark.parametrize('quote', ['"', "'"])
@pytest.mark.parametrize('path', ['/ a/b', '/a/b '])
def test_quoted_component_boundary_spaces_are_not_swallowed(quote, path):
    expected = path if path.startswith('/ ') else '<absolute-path> '
    assert report.diagnostic(quote + path + quote) == quote + expected + quote


@pytest.mark.parametrize('quote', ['"', "'"])
@pytest.mark.parametrize('path', [
    '/tmp/build linux/file.ml', '/tmp/build+linux/file.ml',
    '/tmp/build=linux/file.ml', '/tmp/build@linux/file.ml',
    '/tmp/build~linux/file.ml', '/tmp/build%20linux/file.ml',
    '/tmp/build日本語/file.ml', '/tmp/./file.ml', '/tmp/../file.ml',
])
def test_word_bearing_quoted_components_remain_paths(quote, path):
    assert report.diagnostic(quote + path + quote) == quote + '<absolute-path>' + quote


def test_known_checkout_prefix_handles_nonword_filename_component(monkeypatch):
    monkeypatch.setattr(report, 'ROOT', Path('/tmp/repo root'))
    assert report.diagnostic('"/tmp/repo root/+/file.ml"') == '"+/file.ml"'


@pytest.mark.parametrize('quote', ['"', "'"])
@pytest.mark.parametrize('suffix', [', line 7', '<expected 1', '>expected 1'])
def test_quoted_diagnostic_delimiters_are_preserved(quote, suffix):
    assert report.diagnostic(f'FAIL {quote}/a/b{suffix}{quote}') == (
        f'FAIL {quote}<absolute-path>{suffix}{quote}')


@pytest.mark.parametrize('quote', ['"', "'"])
@pytest.mark.parametrize('suffix', [', line 7', ', lines 7-9', ', line 7, in run'])
@pytest.mark.parametrize('punctuation', [',', ';', ':', '<', '>', ' ', '"', "'", '\\'])
def test_explicit_locations_normalize_entire_filename(data, quote, suffix, punctuation):
    for row, platform in zip(data[0]['results'][1:3], ['linux', 'macos']):
        path = f'/tmp/build{punctuation}{platform}/file.ml'
        escaped = path.replace('\\', '\\\\').replace(quote, '\\' + quote)
        row['first_error'] = f'File {quote}{escaped}{quote}{suffix}'
    markdown = report.render(*data)[2]
    assert f'### `File {quote}<absolute-path>{quote}{suffix}` (2)' in markdown
    assert markdown.count('### `File ') == 1


@pytest.mark.parametrize('quote', ['"', "'"])
@pytest.mark.parametrize('root', ['/tmp/repo,root', '/tmp/repo;root', '/tmp/repo:root',
                                 '/tmp/repo root', '/tmp/repo "root"', "/tmp/repo 'root'"])
def test_explicit_location_checkout_prefix_with_punctuation(monkeypatch, quote, root):
    monkeypatch.setattr(report, 'ROOT', Path(root))
    path = root + '/tests/file,semi;colon:angle<> space.ml'
    escaped = path.replace('\\', '\\\\').replace(quote, '\\' + quote)
    assert report.diagnostic(f'File {quote}{escaped}{quote}, lines 7-9') == (
        f'File {quote}tests/file,semi;colon:angle<> space.ml{quote}, lines 7-9')


@pytest.mark.parametrize('quote', ['"', "'"])
@pytest.mark.parametrize('filename', ['tests/foo.ml', '<stdin>', '<string>',
                                     'tests/folder /tmp/embedded.ml',
                                     'https://example.com/a /tmp/embedded.ml'])
def test_nonabsolute_explicit_location_is_verbatim(quote, filename):
    text = f'File {quote}{filename}{quote}, line 1'
    assert report.diagnostic(text) == text


@pytest.mark.parametrize('quote', ['"', "'"])
def test_multiple_explicit_locations_preserve_surrounding_diagnostics(quote):
    left = f'File {quote}/tmp/a,b/f.ml{quote}, line 7'
    right = f'File {quote}/tmp/c:d/f.ml{quote}, lines 8-9'
    text = f'FAIL {quote}/ vs /.{quote}; {left}; {right}; /tmp/other/file.ml'
    assert report.diagnostic(text) == (
        f'FAIL {quote}/ vs /.{quote}; File {quote}<absolute-path>{quote}, line 7; '
        f'File {quote}<absolute-path>{quote}, lines 8-9; <absolute-path>')


@pytest.mark.parametrize('path', ['/', '/+/+', '/tmp/a / b/f.ml'])
def test_explicit_location_does_not_use_general_component_heuristic(path):
    assert report.diagnostic(f'File "{path}", line 7') == 'File "<absolute-path>", line 7'
