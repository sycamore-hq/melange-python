#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check local Markdown destinations and GitHub heading fragments (no network).

Scan project documentation, excluding the unchanged vendored compiler. Code
fences, code spans and HTML comments do not contain documentation links.
"""
import argparse
import html
from pathlib import Path
import re
import unicodedata
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


def without_blocks(text):
    text = re.sub(r'<!--.*?-->', '', text, flags=re.S)
    lines = []
    fence = None
    for line in text.splitlines():
        marker = re.match(r'^\s{0,3}(`{3,}|~{3,})', line)
        if fence:
            if re.match(r'^\s{0,3}' + re.escape(fence[0]) + '{' + str(fence[1]) + r',}\s*$', line):
                fence = None
            lines.append('')
        elif marker:
            fence = (marker[1][0], len(marker[1]))
            lines.append('')
        else:
            lines.append(line)
    return '\n'.join(lines)


def without_inline(text):
    return re.sub(r'(`+)([\s\S]*?)(?<!`)\1(?!`)', lambda m: ' ' * len(m[0]), text)


def heading_slugs(text):
    text = without_blocks(text)
    headings = []
    lines = text.splitlines()
    for i, line in enumerate(lines):
        atx = re.match(r'^\s{0,3}#{1,6}\s+(.+?)\s*$', line)
        if atx:
            headings.append(re.sub(r'\s+#+\s*$', '', atx[1]))
        elif i and re.fullmatch(r'\s{0,3}(?:=+|-+)\s*', line) and lines[i-1].strip():
            headings.append(lines[i-1].strip())
    seen = set()
    for heading in headings:
        heading = re.sub(r'!?\[([^]]*)\]\([^)]*\)', r'\1', heading)
        heading = html.unescape(re.sub(r'<[^>]+>', '', heading)).lower()
        # GFM keeps Unicode letters/numbers/marks, spaces, underscores and hyphens.
        base = ''.join(c for c in heading if c in ' _-' or unicodedata.category(c)[0] in 'LNM').replace(' ', '-')
        slug = base
        n = 0
        while slug in seen:
            n += 1
            slug = f'{base}-{n}'
        seen.add(slug)
    return seen


def destinations(text):
    text = without_inline(without_blocks(text))
    definitions = {}
    for match in re.finditer(r'^\s{0,3}\[([^]]+)\]:\s*(<[^>]*>|\S+)', text, re.M):
        definitions[' '.join(match[1].lower().split())] = match[2].strip('<>')
        yield match[2].strip('<>')
    # Balanced parentheses allow paths such as guide(v2).md. Optional titles
    # are skipped after the destination. Angle brackets allow spaces in paths.
    for match in re.finditer(r'!?\[([^]\n]*)\](?:\(|\[([^]\n]*)\])?', text):
        end = match.end()
        if match[0].endswith('('):
            rest = text[end:].lstrip()
            if rest.startswith('<'):
                close = rest.find('>')
                if close >= 0:
                    yield rest[1:close]
                continue
            depth = 0
            value = []
            for char in rest:
                if char == ')' and depth == 0 or char.isspace() and depth == 0:
                    break
                if char == '(':
                    depth += 1
                elif char == ')':
                    depth -= 1
                value.append(char)
            yield ''.join(value)
        else:
            label = match[2] or match[1]
            key = ' '.join(label.lower().split())
            if key in definitions:
                yield definitions[key]


def markdown_files(root):
    # Include all project Markdown, but never generated/installed or vendored files.
    return sorted(p for p in root.rglob('*.md')
                  if not any(part in {'compiler', '_build', '.git', '.venv', '__pycache__'}
                             for part in p.relative_to(root).parts))


def check(root):
    root = root.resolve()
    errors = []
    cache = {}
    files = markdown_files(root)
    for source in files:
        for link in destinations(source.read_text(encoding='utf-8')):
            decoded = unquote(link)
            if re.match(r'(?i)(file:|/|[a-z]:[\\/]|\\\\)', decoded):
                errors.append(f'{source.relative_to(root)}: local machine link: {link}')
                continue
            url = urlsplit(link)
            if url.scheme or url.netloc:
                continue
            target = (source.parent / unquote(url.path)).resolve() if url.path else source
            if not target.is_relative_to(root):
                errors.append(f'{source.relative_to(root)}: link escapes repository: {link}')
            elif not target.exists():
                errors.append(f'{source.relative_to(root)}: missing file: {link}')
            elif url.fragment and target.suffix.lower() == '.md':
                if target not in cache:
                    cache[target] = heading_slugs(target.read_text(encoding='utf-8'))
                if unquote(url.fragment) not in cache[target]:
                    errors.append(f'{source.relative_to(root)}: missing anchor: {link}')
    return files, errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    args = parser.parse_args()
    files, errors = check(args.root)
    for error in errors:
        print(error)
    print(f'Documentation links: {len(files)} Markdown files, {len(errors)} errors')
    return bool(errors)


if __name__ == '__main__':
    raise SystemExit(main())
