#!/usr/bin/env python3
# Copyright (C) 2026 Nathan Sculli. MIT.
"""Select all pinned Cram cases except explicitly documented incompatibilities."""
import argparse
from pathlib import Path
import re
import shlex
import subprocess


def load_exclusions(manifest: Path, cases: set[str]) -> dict[str, str]:
    excluded = {}
    for number, row in enumerate(manifest.read_text().splitlines(), 1):
        if not row.strip() or row.lstrip().startswith("#"):
            continue
        name, sep, reason = row.partition("|")
        name, reason = name.strip(), reason.strip()
        if (
            row.count("|") != 1
            or not sep
            or not re.fullmatch(r"[A-Za-z0-9_-]+\.t", name)
            or not reason
        ):
            raise ValueError(f"{manifest}:{number}: expected case.t | non-empty reason")
        if name not in cases:
            raise ValueError(f"{manifest}:{number}: stale or unknown case {name}")
        if name in excluded:
            raise ValueError(f"{manifest}:{number}: duplicate case {name}")
        excluded[name] = reason
    return excluded


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--build-dir", required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parent.parent
    cases = {p.name for p in (root / "compiler/test/blackbox-tests").glob("*.t")}
    manifest = root / "scripts/upstream-js-exclusions.txt"
    excluded = load_exclusions(manifest, cases)
    selected = sorted(cases - excluded.keys())
    if not selected:
        raise ValueError("no upstream blackbox cases selected")
    for case, reason in excluded.items():
        print(f"upstream: excluded {case}: {reason}", flush=True)
    command = ["dune", "build", "--root", "compiler", "--build-dir", args.build_dir,
               "--force", *(f"@@test/blackbox-tests/{case[:-2]}" for case in selected)]
    print(f"upstream: {shlex.join(command)}", flush=True)
    subprocess.run(command, cwd=root, check=True)
    print(f"upstream: {len(selected)} passed, {len(excluded)} documented "
          "OCaml-5.3/Dune-3.24 exclusions (see scripts/upstream-js-exclusions.txt)", flush=True)


if __name__ == "__main__":
    main()
