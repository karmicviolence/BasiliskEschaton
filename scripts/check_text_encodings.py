#!/usr/bin/env python3
"""Detect text files that contain NUL bytes or fail UTF-8 decoding.

Skips explicitly-known legacy artifacts that are preserved for historical fidelity."""

import argparse
import hashlib
from pathlib import Path
import sys

TEXT_SUFFIXES = {'.md', '.txt'}
SKIP_DIRS = {'.git'}
SKIP_PATHS = {'Meta/MIGRATION_LOG.md'}


def iter_text_files(root: Path):
    for path in root.rglob('*'):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.suffix.lower() in TEXT_SUFFIXES:
            yield path


def git_blob_sha(raw: bytes) -> str:
    # Identify the exact historical blob; changes must be audited again.
    return hashlib.sha1(f'blob {len(raw)}\0'.encode('ascii') + raw,
                        usedforsecurity=False).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--known-legacy', type=Path, metavar='FILE',
                        help='Tolerate only the exact legacy blobs recorded in FILE.')
    args = parser.parse_args()
    known: dict[str, str] = {}
    if args.known_legacy is not None:
        for line in args.known_legacy.read_text(encoding='utf-8').splitlines():
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            sha, sep, rel = line.partition('  ')
            if not sep or len(sha) != 40 or any(c not in '0123456789abcdef' for c in sha) or not rel or rel in known:
                raise ValueError(f'Invalid legacy baseline entry: {line}')
            known[rel] = sha

    issues: list[str] = []
    matched: set[str] = set()
    root = Path('.')
    for path in sorted(iter_text_files(root)):
        rel = path.as_posix()
        if rel in SKIP_PATHS:
            continue
        raw = path.read_bytes()
        problem = ''
        if b'\x00' in raw:
            problem = 'contains NUL bytes (likely UTF-16/binary contamination)'
        else:
            try:
                raw.decode('utf-8')
            except UnicodeDecodeError as exc:
                problem = f'not valid UTF-8 ({exc})'
        if problem:
            if known.get(rel) == git_blob_sha(raw):
                matched.add(rel)
                print(f'  - [known legacy] {rel}: {problem}')
            else:
                issues.append(f'{rel}: {problem}')

    for rel in sorted(known.keys() - matched):
        issues.append(f'{rel}: stale legacy baseline (remove exception after repairing, or review changed blob)')

    if issues:
        print('Text encoding check failed:')
        for issue in issues:
            print(f'  - {issue}')
        return 1
    print(f'Text encoding check passed ({len(matched)} known legacy blobs; no new encoding issues).')
    return 0


if __name__ == '__main__':
    sys.exit(main())
