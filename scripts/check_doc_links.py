#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check local Markdown destinations and GitHub heading fragments (no network).

Scan project documentation, excluding the unchanged vendored compiler. Code
fences, code spans and HTML comments do not contain documentation links.
"""
import argparse
import html
import os
from html.parser import HTMLParser
from pathlib import Path
import re
import unicodedata
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]


def without_container_prefixes(text):
    """Expose Markdown content inside quote/list containers to every parser pass.

    Remove one marker at a time so mixed and nested containers work as well as
    plain blockquotes. A bare '>' becomes an empty line, preserving paragraph
    boundaries for soft-wrapped inline labels and reference destinations.
    """
    marker = re.compile(r'^ {0,3}(?:>[ \t]?|(?:[-*+]|[0-9]{1,9}[.)])(?:[ \t]+|$))')
    lines = []
    for line in text.splitlines():
        while match := marker.match(line):
            line = line[match.end():]
        lines.append(line)
    return '\n'.join(lines)


def without_blocks(text):
    text = re.sub(r'<!--.*?-->', '', text, flags=re.S)
    lines = []
    fence = None
    for line in without_container_prefixes(text).splitlines():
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
    # A closing delimiter must have exactly the opening run's length. Keep
    # newlines so masking a code span cannot join separate paragraphs.
    def mask(match):
        return ''.join('\n' if c == '\n' else ' ' for c in match[0])

    return re.sub(r'(?<!`)(`+)(?!`)(.*?)(?<!`)\1(?!`)', mask, text, flags=re.S)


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


def unescape_destination(value):
    # Markdown backslashes escape ASCII punctuation, not Windows path letters.
    return html.unescape(re.sub(r"\\([!\"#$%&'()*+,\-./:;<=>?@\[\\\]\^_`{|}~])", r'\1', value))


def read_destination(text, start):
    """Return (decoded destination, first unused position), or None."""
    if start >= len(text):
        return None
    if text[start] == '<':
        match = re.match(r'<((?:\\.|[^<>\n])*)>', text[start:])
        if match:
            return unescape_destination(match[1]), start + match.end()
        return None
    depth = 0
    pos = start
    while pos < len(text):
        char = text[pos]
        if char == '\\' and pos + 1 < len(text) and text[pos + 1] in '()\\':
            pos += 2
            continue
        if char.isspace() or char == ')' and depth == 0:
            break
        if char == '(':
            depth += 1
        elif char == ')':
            depth -= 1
        if char in '<>':
            return None
        pos += 1
    if depth or pos == start:
        return None
    return unescape_destination(text[start:pos]), pos


class HTMLDestinations(HTMLParser):
    """HTMLParser handles quoted/unquoted attributes and character references."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []

    def handle_starttag(self, tag, attrs):
        wanted = {'a': 'href', 'img': 'src'}.get(tag)
        if wanted:
            self.links.extend(value for key, value in attrs
                              if key == wanted and value is not None)


def destinations(text):
    text = without_inline(without_blocks(text))
    found = []
    # Parse actual tags independently; do not mistake closing tags for absolute
    # paths or interpret Markdown syntax inside an HTML attribute as a link.
    tags = r"</?(?i:a|img)\b(?:\s+(?:[^>\"']|\"[^\"]*\"|'[^']*')*)?\s*/?>"
    def html_tag(match):
        parser = HTMLDestinations()
        parser.feed(match[0])
        if not parser.links:
            # <a file.md> can be an angle-delimited Markdown destination.
            return match[0]
        found.extend(parser.links)
        return ''.join('\n' if c == '\n' else ' ' for c in match[0])

    text = re.sub(tags, html_tag, text)
    for match in re.finditer(r'<([^<>\s]+)>', text):
        value = match[1]
        if (re.match(r'[A-Za-z][A-Za-z0-9+.-]{1,31}:', value)
                or re.match(r'[A-Za-z]:[\\/]', value)
                or value.startswith('/') and '/' in value[1:]
                or value.startswith('\\\\')):
            found.append(html.unescape(value))

    def key(label):
        return ' '.join(label.casefold().split())

    definitions = {}
    # One line break is allowed before the destination, never a blank line.
    pattern = r'^ {0,3}\[([^]\n]+)\]:[ \t]*(?:\n[ \t]*(?=\S))?'
    for match in re.finditer(pattern, text, re.M):
        result = read_destination(text, match.end())
        if result:
            value, _ = result
            definitions.setdefault(key(match[1]), value)
            found.append(value)

    # A bracket stack recognizes nested images/labels and soft line breaks.
    # Paragraph boundaries (including masked fences) reset the stack.
    for paragraph in re.split(r'\n[ \t]*\n', text):
        stack = []
        pos = 0
        while pos < len(paragraph):
            char = paragraph[pos]
            if char == '\\' and pos + 1 < len(paragraph):
                pos += 2
                continue
            if char == '[':
                stack.append(pos)
            elif char == ']' and stack:
                start = stack.pop()
                label = paragraph[start + 1:pos]
                end = pos + 1
                if paragraph[end:end + 1] == '(':
                    offset = end + 1
                    while offset < len(paragraph) and paragraph[offset].isspace():
                        offset += 1
                    result = read_destination(paragraph, offset)
                    if result:
                        value, after = result
                        # A destination is followed by a closing parenthesis,
                        # or whitespace and an optional quoted/parenthesized title.
                        suffix = paragraph[after:]
                        if re.match(r"(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^)]*\)))?\s*\)", suffix):
                            found.append(value)
                else:
                    reference = re.match(r'\[([^]\n]*)\]', paragraph[end:])
                    lookup = (reference[1] or label) if reference else label
                    if key(lookup) in definitions:
                        found.append(definitions[key(lookup)])
            pos += 1
    yield from dict.fromkeys(found)


# Prune these directories before descending: hosted CI puts its local opam
# switch in the checkout, and installed dependency docs are not project docs.
EXCLUDED_DIRECTORIES = {
    '_opam', '_build', '.venv', 'venv', '.git', '.pytest_cache', '__pycache__',
    'node_modules', 'dist',
}


def markdown_files(root):
    files = []
    for directory, directories, names in os.walk(root):
        directories[:] = [name for name in directories
                          if name not in EXCLUDED_DIRECTORIES
                          and not (Path(directory) == root and name == 'compiler')]
        files.extend(Path(directory) / name for name in names if name.endswith('.md'))
    # Compiler provenance is project-maintained; other compiler Markdown belongs
    # to the vendored upstream tree and has its own documentation conventions.
    upstream = root / 'compiler/UPSTREAM.md'
    if upstream.is_file():
        files.append(upstream)
    return sorted(files)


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
