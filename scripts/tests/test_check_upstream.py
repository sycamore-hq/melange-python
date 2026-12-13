# Copyright (c) 2026 Nathan Sculli. MIT; see ../../LICENSE.
"""Exercise the guard against independent edits to its three JS path sets."""
from hashlib import sha256
from pathlib import Path
import shutil
import subprocess
import sys

import pytest


@pytest.fixture
def repo(tmp_path):
    (tmp_path / 'compiler').mkdir()
    (tmp_path / 'scripts').mkdir()
    shutil.copyfile(
        Path(__file__).resolve().parents[1] / 'check-upstream.py',
        tmp_path / 'scripts/check-upstream.py',
    )
    names = ['source.js', 'module.mjs', 'common.cjs']
    for name in names:
        (tmp_path / 'compiler' / name).write_text('// unchanged upstream fixture\n')
    (tmp_path / 'compiler/UPSTREAM-CHANGES.txt').write_text('')
    (tmp_path / 'compiler/UPSTREAM-FILES.sha256').write_text(''.join(
        f'{sha256((tmp_path / "compiler" / name).read_bytes()).hexdigest()}  {name}\n'
        for name in names
    ))
    (tmp_path / 'scripts/js-allowlist.txt').write_text(''.join(
        f'compiler/{name}\n' for name in names
    ))
    subprocess.run(['git', 'init', '-q', str(tmp_path)], check=True)
    subprocess.run(['git', 'add', 'compiler'], cwd=tmp_path, check=True)
    return tmp_path


def run_check(repo):
    return subprocess.run(
        [sys.executable, str(repo / 'scripts/check-upstream.py')],
        capture_output=True, text=True,
    )


def test_complete_sets_pass(repo):
    assert run_check(repo).returncode == 0


@pytest.mark.parametrize('name', ['source.js', 'module.mjs', 'common.cjs'])
def test_missing_manifest_js_row_fails(repo, name):
    manifest = repo / 'compiler/UPSTREAM-FILES.sha256'
    manifest.write_text(''.join(
        line for line in manifest.read_text().splitlines(True)
        if not line.endswith(f'  {name}\n')
    ))
    result = run_check(repo)
    assert result.returncode != 0
    assert 'JavaScript path-set mismatch (hash manifest vs tracked)' in result.stderr
    assert name in result.stderr


def test_missing_allowlist_entry_fails(repo):
    (repo / 'scripts/js-allowlist.txt').write_text('')
    result = run_check(repo)
    assert result.returncode != 0
    assert 'allowlist vs tracked' in result.stderr


def test_untracked_manifest_entry_fails(repo):
    subprocess.run(['git', 'rm', '--cached', 'compiler/source.js'], cwd=repo, check=True)
    result = run_check(repo)
    assert result.returncode != 0
    assert 'extra=' in result.stderr
    assert 'compiler/source.js' in result.stderr


def test_changed_js_cannot_be_exempted(repo):
    (repo / 'compiler/UPSTREAM-CHANGES.txt').write_text('source.js\n')
    (repo / 'compiler/source.js').write_text('// changed\n')
    result = run_check(repo)
    assert result.returncode != 0
    assert 'Changed upstream source' in result.stderr


def test_git_enumeration_error_fails(repo):
    shutil.rmtree(repo / '.git')
    assert run_check(repo).returncode != 0


@pytest.mark.parametrize('name', ['.js', '.mjs', '.cjs'])
def test_unapproved_literal_js_basename_fails(repo, name):
    # Leave only the tracked dotfile, with no approved or hashed paths.
    subprocess.run(['git', 'rm', '--cached', '-r', 'compiler'], cwd=repo, check=True)
    (repo / 'compiler' / name).write_text('// unapproved fixture\n')
    subprocess.run(['git', 'add', f'compiler/{name}'], cwd=repo, check=True)
    (repo / 'scripts/js-allowlist.txt').write_text('')
    (repo / 'compiler/UPSTREAM-FILES.sha256').write_text('')
    result = run_check(repo)
    assert result.returncode != 0
    assert 'JavaScript path-set mismatch (allowlist vs tracked)' in result.stderr
    assert f'compiler/{name}' in result.stderr
