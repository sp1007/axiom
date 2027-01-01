#!/usr/bin/env python3
"""T789 build test: 3-module project in default vs `--low-memory` per-module mode (ADR-0064 D5 / B6)."""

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


def parse_total_peak_rss(text):
    for line in text.splitlines():
        if line.startswith("mem: total "):
            m = re.search(r"peak_rss=([0-9.]+)", line)
            if m:
                return float(m.group(1))
    return None


def main():
    if len(sys.argv) != 4:
        fail("usage: check_low_memory_per_module.py <compiler> <fixtures_dir> <tmp_dir>")
    compiler = Path(sys.argv[1]).resolve()
    fixtures = Path(sys.argv[2]).resolve()
    tmp = Path(sys.argv[3]).resolve()
    tmp.mkdir(parents=True, exist_ok=True)

    main_src = fixtures / "three_mod" / "src" / "main.ax"
    expected_utf8 = "Xin chào thế giới\n142\n".encode("utf-8")

    for opt in ("-O0", "-O1"):
        def_exe = tmp / f"three_mod_{opt}_def.exe"
        lm_exe_1 = tmp / f"three_mod_{opt}_lm1.exe"
        lm_exe_2 = tmp / f"three_mod_{opt}_lm2.exe"

        r_def = run([str(compiler), "build", opt, "--mem-report", str(main_src), "-o", str(def_exe)])
        if r_def.returncode != 0 or not def_exe.exists():
            fail(f"{opt} default build failed ({r_def.returncode}): {r_def.stderr.decode('utf-8', 'replace')}")

        r_lm1 = run([str(compiler), "build", opt, "--low-memory", "--mem-report", str(main_src), "-o", str(lm_exe_1)])
        if r_lm1.returncode != 0 or not lm_exe_1.exists():
            fail(f"{opt} --low-memory build #1 failed ({r_lm1.returncode}): {r_lm1.stderr.decode('utf-8', 'replace')}")

        r_lm2 = run([str(compiler), "build", opt, "--low-memory", str(main_src), "-o", str(lm_exe_2)])
        if r_lm2.returncode != 0 or not lm_exe_2.exists():
            fail(f"{opt} --low-memory build #2 failed ({r_lm2.returncode}): {r_lm2.stderr.decode('utf-8', 'replace')}")

        # Determinism within `--low-memory` mode
        if lm_exe_1.read_bytes() != lm_exe_2.read_bytes():
            fail(f"{opt}: --low-memory builds are not deterministic ({lm_exe_1.stat().st_size} vs {lm_exe_2.stat().st_size} bytes)")

        # No leftover temporary `.lm.*.obj` files
        leftovers = list(tmp.glob("*.lm.*.obj"))
        if leftovers:
            fail(f"{opt}: leftover temp objects after build: {[p.name for p in leftovers]}")

        # Exact observable behavior parity (stdout + exit code)
        run_def = run([str(def_exe)])
        run_lm = run([str(lm_exe_1)])
        if run_def.returncode != 42 or run_lm.returncode != 42:
            fail(f"{opt}: unexpected exit code def={run_def.returncode} lm={run_lm.returncode} (expected 42)")
        if run_def.stdout != run_lm.stdout:
            fail(f"{opt}: stdout mismatch def={run_def.stdout!r} vs lm={run_lm.stdout!r}")
        if run_lm.stdout != expected_utf8 and run_lm.stdout != expected_utf8.replace(b"\n", b"\r\n"):
            fail(f"{opt}: unexpected UTF-8 stdout {run_lm.stdout!r}")

        lm_peak = parse_total_peak_rss(r_lm1.stdout.decode("utf-8", "replace"))
        if lm_peak is None or lm_peak <= 0.0:
            fail(f"{opt}: missing or invalid mem: total peak_rss in --low-memory --mem-report")

    # Verify poison-clean under AXIOM_DEBUG_POISON_ARENA=1
    poison_env = dict(os.environ)
    poison_env["AXIOM_DEBUG_POISON_ARENA"] = "1"
    p_exe = tmp / "three_mod_O1_lm_poison.exe"
    r_p = run([str(compiler), "build", "-O1", "--low-memory", str(main_src), "-o", str(p_exe)], env=poison_env)
    if r_p.returncode != 0 or not p_exe.exists():
        fail(f"poison build failed ({r_p.returncode}): {r_p.stderr.decode('utf-8', 'replace')}")
    if p_exe.read_bytes() != (tmp / "three_mod_-O1_lm1.exe").read_bytes():
        fail("poison build output differs from non-poison --low-memory build")

    # T651q: the other target's per-module leg from this host (cross-compile;
    # the image is not run here): Windows target links COFF units into a PE,
    # deterministically, with no leftover temp objects. On a Windows host the
    # loop above already covers that leg natively and this is the same build.
    win1 = tmp / "three_mod_win_lm1.exe"
    win2 = tmp / "three_mod_win_lm2.exe"
    for out in (win1, win2):
        r_w = run([str(compiler), "build", "-O1", "--low-memory", "--target", "x86_64-windows",
                   str(main_src), "-o", str(out)])
        if r_w.returncode != 0 or not out.exists():
            fail(f"windows-target --low-memory build failed ({r_w.returncode}): "
                 f"{r_w.stderr.decode('utf-8', 'replace')}")
    if win1.read_bytes()[:2] != b"MZ":
        fail("windows-target --low-memory output is not a PE image")
    if win1.read_bytes() != win2.read_bytes():
        fail("windows-target --low-memory builds are not deterministic")
    leftovers = list(tmp.glob("*.lm.*.obj"))
    if leftovers:
        fail(f"leftover temp objects after windows-target build: {[p.name for p in leftovers]}")

    print("low-memory per-module checks passed")


if __name__ == "__main__":
    main()
