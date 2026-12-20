#!/usr/bin/env python3
"""T788 run test for `--low-memory` mode (SPEC-76 AXS-MEM-007, ADR-0064 D5)."""

import os
import re
import subprocess
import sys
from pathlib import Path


def run(cmd, env=None):
    return subprocess.run(cmd, capture_output=True, env=env)


def fail(msg):
    sys.stderr.write("FAIL: " + msg + "\n")
    sys.exit(1)


def parse_total_heap_peak(text):
    for line in text.splitlines():
        if line.startswith("mem: total "):
            m = re.search(r"heap_peak=(\d+)", line)
            if m:
                return int(m.group(1))
    return None


def main():
    if len(sys.argv) != 4:
        fail("usage: check_low_memory.py <compiler> <fixtures_dir> <tmp_dir>")
    compiler = Path(sys.argv[1]).resolve()
    fixtures = Path(sys.argv[2]).resolve()
    tmp = Path(sys.argv[3]).resolve()
    tmp.mkdir(parents=True, exist_ok=True)

    cases = [
        ("hello", fixtures / "hello.ax"),
        ("algo", fixtures / "algo.ax"),
    ]

    for name, src in cases:
        for opt in ("-O0", "-O1"):
            def_exe = tmp / f"{name}_{opt}_def.exe"
            lm_exe = tmp / f"{name}_{opt}_lm.exe"
            lm_jobs_exe = tmp / f"{name}_{opt}_lm_jobs.exe"

            r_def = run([str(compiler), "build", opt, "--mem-report", str(src), "-o", str(def_exe)])
            if r_def.returncode != 0 or not def_exe.exists():
                fail(f"{name} {opt} default build failed ({r_def.returncode}): {r_def.stderr.decode('utf-8', 'replace')}")

            r_lm = run([str(compiler), "build", opt, "--low-memory", "--mem-report", str(src), "-o", str(lm_exe)])
            if r_lm.returncode != 0 or not lm_exe.exists():
                fail(f"{name} {opt} --low-memory build failed ({r_lm.returncode}): {r_lm.stderr.decode('utf-8', 'replace')}")

            # Also check `--low-memory --jobs 4` works and produces identical output
            r_lmj = run([str(compiler), "build", opt, "--low-memory", "--jobs", "4", str(src), "-o", str(lm_jobs_exe)])
            if r_lmj.returncode != 0 or not lm_jobs_exe.exists():
                fail(f"{name} {opt} --low-memory --jobs 4 failed ({r_lmj.returncode}): {r_lmj.stderr.decode('utf-8', 'replace')}")

            def_bytes = def_exe.read_bytes()
            lm_bytes = lm_exe.read_bytes()
            if lm_bytes != def_bytes:
                fail(f"{name} {opt}: --low-memory output differs from default ({len(lm_bytes)} vs {len(def_bytes)} bytes)")
            if lm_jobs_exe.read_bytes() != def_bytes:
                fail(f"{name} {opt}: --low-memory --jobs 4 output differs from default")

            # Run both executables and compare exact stdout bytes + exit code
            run_def = run([str(def_exe)])
            run_lm = run([str(lm_exe)])
            if run_def.returncode != run_lm.returncode or run_def.stdout != run_lm.stdout:
                fail(f"{name} {opt}: runtime mismatch def=(rc={run_def.returncode}, out={run_def.stdout!r}) vs lm=(rc={run_lm.returncode}, out={run_lm.stdout!r})")
            if name == "hello":
                expected_utf8 = "Xin chào thế giới\n".encode("utf-8")
                if run_lm.stdout != expected_utf8 and run_lm.stdout != expected_utf8.replace(b"\n", b"\r\n"):
                    fail(f"hello {opt}: unexpected UTF-8 stdout: {run_lm.stdout!r}")

            def_peak = parse_total_heap_peak(r_def.stdout.decode("utf-8", "replace"))
            lm_peak = parse_total_heap_peak(r_lm.stdout.decode("utf-8", "replace"))
            if def_peak is None or lm_peak is None:
                fail(f"{name} {opt}: missing mem: total heap_peak")
            if def_peak <= 0 or lm_peak <= 0:
                fail(f"{name} {opt}: invalid heap_peak def={def_peak} lm={lm_peak}")

    # Also verify --low-memory is clean under AXIOM_DEBUG_POISON_ARENA=1
    poison_env = dict(os.environ)
    poison_env["AXIOM_DEBUG_POISON_ARENA"] = "1"
    p_exe = tmp / "algo_O1_lm_poison.exe"
    r_p = run([str(compiler), "build", "-O1", "--low-memory", str(fixtures / "algo.ax"), "-o", str(p_exe)], env=poison_env)
    if r_p.returncode != 0 or not p_exe.exists():
        fail(f"algo -O1 --low-memory poison build failed ({r_p.returncode}): {r_p.stderr.decode('utf-8', 'replace')}")
    if p_exe.read_bytes() != (tmp / "algo_-O1_def.exe").read_bytes():
        fail("algo -O1 --low-memory poison build output differs from default")

    print("low-memory checks passed")


if __name__ == "__main__":
    main()
