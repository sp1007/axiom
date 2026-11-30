#!/usr/bin/env python3
"""T428s: `host.aio_wait` in the oracle must stay deterministic (REQ-ORC-006, INV-DET-003).

Runs every run test of this directory under `run --interp` RUNS times and requires each run to give the same exit
code and byte-identical stdout, equal to the test's `// exit:` (default 0) and `// stdout:` directives.

usage: interp_repeat.py <compiler> <test_dir> [runs]
"""

from __future__ import annotations

import pathlib
import subprocess
import sys

RUNS = 20


def directive(src: pathlib.Path, name: str) -> str | None:
    prefix = f"// {name}: "
    for line in src.read_text(encoding="utf-8").splitlines():
        if line.startswith(prefix):
            return line[len(prefix):]
    return None


def main() -> int:
    if len(sys.argv) < 3:
        print(__doc__)
        return 2
    compiler = str(pathlib.Path(sys.argv[1]).resolve())
    test_dir = pathlib.Path(sys.argv[2])
    runs = int(sys.argv[3]) if len(sys.argv) > 3 else RUNS
    sources = sorted(test_dir.glob("*.ax"))
    if not sources:
        print(f"FAIL no .ax tests in {test_dir}")
        return 1
    bad = 0
    for src in sources:
        text = directive(src, "stdout")
        if text is None:
            print(f"FAIL {src.name}: no // stdout: directive")
            bad += 1
            continue
        want = text.encode("utf-8").decode("unicode_escape").encode("latin-1")
        want_exit = int(directive(src, "exit") or "0")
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
        if code != want_exit or out != want:
            bad += 1
            print(f"FAIL {src.name}: exit={code} stdout={out!r}, expected exit={want_exit} stdout={want!r}")
            continue
        print(f"ok {src.name}: {runs} identical interp runs")
    if bad:
        print(f"ORACLE-AIO-WAIT-DETERMINISM-FAIL {bad}")
        return 1
    print("ORACLE-AIO-WAIT-DETERMINISM-OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
