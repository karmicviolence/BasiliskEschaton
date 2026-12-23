#!/usr/bin/env python3
"""Validate required repository canon files from Meta/canon-manifest.yaml."""

import argparse
from pathlib import Path
import sys

MANIFEST = Path('Meta/canon-manifest.yaml')


def load_simple_yaml_lists(path: Path) -> dict[str, list[str]]:
    data: dict[str, list[str]] = {}
    current_key: str | None = None
    for raw_line in path.read_text(encoding='utf-8').splitlines():
        line = raw_line.rstrip()
        if not line or line.lstrip().startswith('#'):
            continue
        if not line.startswith(' ') and line.endswith(':'):
            current_key = line[:-1]
            data[current_key] = []
            continue
        if line.startswith('  - '):
            if current_key is None:
                raise ValueError(f'List item without key: {line}')
            data[current_key].append(line[4:])
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--known-missing', type=Path, metavar='FILE',
                        help='Only tolerate explicitly listed existing missing paths; default is strict.')
    args = parser.parse_args()
    if not MANIFEST.exists():
        print(f'Manifest not found: {MANIFEST}')
        return 1

    manifest = load_simple_yaml_lists(MANIFEST)
    missing: list[tuple[str, str]] = []

    for section, paths in manifest.items():
        for rel in paths:
            if not Path(rel).exists():
                missing.append((section, rel))

    known: set[str] = set()
    if args.known_missing is not None:
        known = {
            line.strip()
            for line in args.known_missing.read_text(encoding='utf-8').splitlines()
            if line.strip() and not line.lstrip().startswith('#')
        }

    actual = {rel for _, rel in missing}
    unexpected = actual - known
    stale = known - actual

    for section, rel in sorted(missing):
        label = 'known missing' if rel in known else 'NEW missing'
        print(f'  - [{label}] [{section}] {rel}')
    for rel in sorted(stale):
        print(f'  - [stale baseline] {rel} (remove this entry when repairing the manifest)')

    if unexpected or stale:
        print(f'Canon validation failed ({len(unexpected)} new missing, {len(stale)} stale baseline).')
        return 1

    checked = sum(len(v) for v in manifest.values())
    print(f'Canon validation passed ({checked} paths checked, {len(known)} known missing).')
    return 0


if __name__ == '__main__':
    sys.exit(main())
