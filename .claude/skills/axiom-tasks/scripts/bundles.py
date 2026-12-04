#!/usr/bin/env python3
"""bundles — harness wrapper delegating live-source bundle generation to tools/gen_selfhost_bundles.py (ADR-0054 D2, T499n).

Generated selfhost/std bundles (`tests/selfhost/generated-files.txt`) are build products:
git-ignored, never committed, and regenerated on demand (stamped at `tests/selfhost/.bundles.stamp`).
`taskctl snapshot` ensures they are up to date inside the snapshot; `taskctl accept` never stages
generated bundles and removes any still-tracked+ignored manifest entries from the index (index-only).

Usage (from anywhere):
    python bundles.py regen [--root DIR] [-j N]   ensure bundles of DIR are up to date
    python bundles.py check [--root DIR] [-j N]   regenerate into a temp dir and compare
    python bundles.py list  [--root DIR]          the generated-file set the harness uses
Exit 0 ok, 1 a generator failed / a bundle differs.
"""
import os
import sys

_REPO_ROOT = os.path.normpath(os.path.join(os.path.dirname(os.path.realpath(__file__)), "..", "..", "..", ".."))
_TOOLS_DIR = os.path.join(_REPO_ROOT, "tools")
if _TOOLS_DIR not in sys.path:
    sys.path.insert(0, _TOOLS_DIR)

import gen_selfhost_bundles as _gsb  # noqa: E402

MANIFEST = _gsb.MANIFEST
STAMP = _gsb.STAMP
EXTRA_GENERATORS = _gsb.EXTRA_GENERATORS
TEMPLATE_ROOT = _gsb.TEMPLATE_ROOT
DEFAULT_JOBS = _gsb.DEFAULT_JOBS
Result = _gsb.Result


def generators(tree):
    return _gsb.generators(tree)


def manifest_entries_of(tree):
    return _gsb.manifest_entries_of(tree)


def known_generated(root, head_text=None):
    return _gsb.known_generated(root, head_text=head_text)


def run(tree, check=False, jobs=DEFAULT_JOBS):
    if check:
        return _gsb.check(tree, jobs=jobs)
    return _gsb._run_write(tree, jobs=jobs)


def regen(tree, jobs=DEFAULT_JOBS, keep=()):
    return _gsb.ensure_bundles(tree, jobs=jobs, keep=keep)


def main(argv):
    if not argv or argv[0] not in ("regen", "check", "list"):
        print(__doc__)
        return 2
    root = _REPO_ROOT
    jobs = DEFAULT_JOBS
    i = 1
    while i < len(argv):
        if argv[i] == "--root" and i + 1 < len(argv):
            root, i = os.path.abspath(argv[i + 1]), i + 2
        elif argv[i] in ("-j", "--jobs") and i + 1 < len(argv):
            jobs, i = int(argv[i + 1]), i + 2
        else:
            print(f"unknown argument {argv[i]}")
            return 2
    if argv[0] == "list":
        for p in sorted(known_generated(root)):
            print(p)
        return 0
    r = regen(root, jobs) if argv[0] == "regen" else run(root, check=True, jobs=jobs)
    print(r.summary(argv[0]))
    if not r.ok:
        print(r.failure_text())
    return 0 if r.ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
