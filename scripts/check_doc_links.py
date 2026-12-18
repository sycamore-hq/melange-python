#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check local Markdown destinations and GitHub heading fragments (no network).

Scan project documentation, excluding the unchanged vendored compiler. Code
fences, code spans and HTML comments do not contain documentation links.
"""
import argparse
import os
from html.parser import HTMLParser
from pathlib import Path
import re
import unicodedata
from urllib.parse import unquote, urlsplit

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]


def parse_markdown(text):
    md = MarkdownIt('commonmark')
    # Validation belongs to check(): the parser must expose unsafe file URLs
    # instead of silently rendering them as plain text.
    md.validateLink = lambda _url: True
    env = {}
    return md.parse(text, env), env


def walk_tokens(tokens):
    for token in tokens:
        yield token
        if token.children:
            yield from walk_tokens(token.children)


def heading_text(tokens):
    parts = []
    for token in tokens:
        if token.type in {'text', 'code_inline'}:
            parts.append(token.content)
        elif token.type in {'softbreak', 'hardbreak'}:
            parts.append(' ')
        elif token.type == 'image':
            parts.append(heading_text(token.children or []))
    return ''.join(parts)


def heading_slugs(text):
    tokens, _ = parse_markdown(text)
    seen = set()
    for index, token in enumerate(tokens):
        if token.type != 'heading_open':
            continue
        heading = heading_text(tokens[index + 1].children or []).lower()
        # GFM keeps Unicode letters/numbers/marks, spaces, underscores and hyphens.
        base = ''.join(c for c in heading if c in ' _-' or unicodedata.category(c)[0] in 'LNM').replace(' ', '-')
        slug = base
        n = 0
        while slug in seen:
            n += 1
            slug = f'{base}-{n}'
        seen.add(slug)
    return seen


class HTMLDestinations(HTMLParser):
    """HTMLParser handles quoted/unquoted attributes and ignores comments."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.links = []

    def handle_starttag(self, tag, attrs):
        wanted = {'a': 'href', 'img': 'src'}.get(tag)
        if wanted:
            self.links.extend(value for key, value in attrs
                              if key == wanted and value is not None)


def destinations(text):
    tokens, env = parse_markdown(text)
    found = [entry['href'] for entry in env.get('references', {}).values()]
    for token in walk_tokens(tokens):
        if token.type in {'link_open', 'image'}:
            found.append(token.attrGet('href' if token.type == 'link_open' else 'src'))
        elif token.type in {'html_block', 'html_inline'}:
            parser = HTMLDestinations()
            parser.feed(token.content)
            parser.close()
            found.extend(parser.links)
        elif token.type == 'text':
            # Non-URI machine paths are not CommonMark autolinks. Recognize
            # these only in text nodes, never inside code or HTML comments.
            # CommonMark unescapes a UNC leading backslash pair to one here;
            # both spellings still denote a local machine path.
            for match in re.finditer(r'<([^<>\s]+)>', token.content):
                value = match[1]
                if (re.match(r'[A-Za-z]:[\\/]', value)
                        or value.startswith('/') and '/' in value[1:]
                        or value.startswith('\\')):
                    found.append(value)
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
            url = urlsplit(link)
            if (link.startswith('//') and not link.startswith('///')
                    and url.netloc and '\\' not in decoded):
                continue
            if re.match(r'(?i)(file:|[\\/]|[a-z]:[\\/])', decoded):
                errors.append(f'{source.relative_to(root)}: local machine link: {link}')
                continue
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
