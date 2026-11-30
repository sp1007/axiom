#!/usr/bin/env python3
"""T428k: the oracle must be deterministic (REQ-ORC-006, REQ-ASY-060, SPEC-33 AXS-ASY-050 item 1).

Runs every run test of this directory under `run --interp` RUNS times and requires each run to give the same exit
code (0) and byte-identical stdout, equal to the test's `// stdout:` directive. A nondeterministic read in the
interpreter (host address, allocation order, uninitialised memory) shows up as a run that differs from the others.

usage: interp_repeat.py <compiler> <test_dir> [runs]
"""

from __future__ import annotations

import pathlib
import subprocess
import sys

RUNS = 20


def expected_stdout(src: pathlib.Path) -> bytes:
    for line in src.read_text(encoding="utf-8").splitlines():
        if line.startswith("// stdout: "):
            text = line[len("// stdout: "):]
            return text.encode("utf-8").decode("unicode_escape").encode("latin-1")
    raise SystemExit(f"FAIL {src.name}: no // stdout: directive")


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    compiler = str(pathlib.Path(sys.argv[1]).resolve())
    test_dir = pathlib.Path(sys.argv[2])
    runs = int(sys.argv[3]) if len(sys.argv) > 3 else RUNS
    sources = sorted(p for p in test_dir.glob("*.ax"))
    if not sources:
        print(f"FAIL no .ax tests in {test_dir}")
        return 1
    bad = 0
    for src in sources:
        want = expected_stdout(src)
        seen: dict[tuple[int, bytes], int] = {}
        for _ in range(runs):
            proc = subprocess.run([compiler, "run", "--interp", str(src)], stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE, timeout=300)
            key = (proc.returncode, proc.stdout)
            seen[key] = seen.get(key, 0) + 1
        if len(seen) != 1:
            bad += 1
            print(f"FAIL {src.name}: {len(seen)} different results in {runs} interp runs")
            for (code, out), n in seen.items():
                print(f"  {n}x exit={code} stdout={out!r}")
            continue
        (code, out), = seen.keys()
        if code != 0 or out != want:
            bad += 1
            print(f"FAIL {src.name}: exit={code} stdout={out!r}, expected exit=0 stdout={want!r}")
            continue
        print(f"ok {src.name}: {runs} identical interp runs")
    if bad:
        return 1
    print("ORACLE-DETERMINISM-OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
