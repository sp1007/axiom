#!/usr/bin/env python3
"""T788 QA adversarial boundary tests for --max-memory, --low-memory, and -j/--jobs."""

import json
import subprocess
import sys
from pathlib import Path


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")


def fail(msg):
    sys.stderr.write("FAIL: " + msg + "\n")
    sys.exit(1)


def parse_json_diag(res, label):
    raw = res.stderr if res.stderr.strip().startswith("{") else res.stdout
    try:
        doc = json.loads(raw)
    except Exception as e:
        fail(f"{label}: invalid json ({e}): stdout={res.stdout!r} stderr={res.stderr!r}")
    diags = doc.get("diagnostics", [])
    if not diags:
        fail(f"{label}: no diagnostics in json: {doc}")
    return diags[0]


def main():
    if len(sys.argv) != 4:
        fail("usage: check_qa_t788_edge.py <compiler> <fixtures_dir> <tmp_dir>")
    compiler = Path(sys.argv[1]).resolve()
    fixtures = Path(sys.argv[2]).resolve()
    tmp = Path(sys.argv[3]).resolve()
    tmp.mkdir(parents=True, exist_ok=True)

    small_ax = fixtures / "small.ax"

    # 1. `check` subcommand enforces --max-memory deterministically
    r_chk = run([str(compiler), "check", "--max-memory", "1b", "--json", str(small_ax)])
    if r_chk.returncode != 1:
        fail(f"check --max-memory 1b expected exit 1, got {r_chk.returncode}: {r_chk.stderr!r}")
    d_chk = parse_json_diag(r_chk, "check 1b")
    if d_chk.get("code") != "AX_DRIVER_MEMORY_LIMIT" or d_chk.get("data", {}).get("limit") != 1:
        fail(f"check --max-memory 1b unexpected diag: {d_chk}")

    # 2. `--emit=obj` enforces --max-memory and writes no .obj artifact
    obj_out = tmp / "small_limit.obj"
    if obj_out.exists():
        obj_out.unlink()
    r_obj = run([str(compiler), "build", "--emit=obj", "--max-memory", "1kib", "--json", str(small_ax), "-o", str(obj_out)])
    if r_obj.returncode != 1 or obj_out.exists():
        fail(f"--emit=obj tiny limit expected exit 1 and no .obj, got rc={r_obj.returncode} exists={obj_out.exists()}")
    d_obj = parse_json_diag(r_obj, "emit=obj 1kib")
    if d_obj.get("code") != "AX_DRIVER_MEMORY_LIMIT" or d_obj.get("data", {}).get("limit") != 1024:
        fail(f"--emit=obj 1kib unexpected diag: {d_obj}")

    # 3. Case-insensitive suffix parsing exact byte limits (B, k, kb, kib, KiB)
    suffix_cases = [
        ("1B", 1),
        ("1b", 1),
        ("64k", 65536),
        ("64kb", 65536),
        ("64kib", 65536),
        ("64KiB", 65536),
    ]
    for sfx, expected_bytes in suffix_cases:
        out_p = tmp / f"sfx_{sfx}.exe"
        if out_p.exists():
            out_p.unlink()
        rs = run([str(compiler), "build", "--max-memory", sfx, "--json", str(small_ax), "-o", str(out_p)])
        if rs.returncode != 1 or out_p.exists():
            fail(f"suffix {sfx}: expected exit 1 and no artifact, got rc={rs.returncode}")
        ds = parse_json_diag(rs, f"suffix {sfx}")
        if ds.get("code") != "AX_DRIVER_MEMORY_LIMIT" or ds.get("data", {}).get("limit") != expected_bytes:
            fail(f"suffix {sfx}: expected limit={expected_bytes}, got {ds}")

    # 4. Seam: `--low-memory` + `--max-memory` (excess -> deterministic exit 1; generous -> byte-identical exe)
    lm_tuples = []
    for i in range(3):
        lm_out = tmp / f"lm_lim_{i}.exe"
        if lm_out.exists():
            lm_out.unlink()
        rlm = run([str(compiler), "build", "-O1", "--low-memory", "--max-memory=64kib", "--json", str(small_ax), "-o", str(lm_out)])
        if rlm.returncode != 1 or lm_out.exists():
            fail(f"--low-memory + --max-memory=64kib run {i}: expected exit 1 and no artifact, got {rlm.returncode}")
        dlm = parse_json_diag(rlm, f"lm+maxmem run {i}")
        if dlm.get("code") != "AX_DRIVER_MEMORY_LIMIT" or dlm.get("data", {}).get("limit") != 65536:
            fail(f"--low-memory + --max-memory=64kib run {i}: unexpected diag {dlm}")
        lm_tuples.append((dlm["data"]["stage"], dlm["data"]["limit"], dlm["data"]["current"]))
    if len(set(lm_tuples)) != 1:
        fail(f"--low-memory + --max-memory non-deterministic over 3 runs: {lm_tuples}")

    base_exe = tmp / "small_base.exe"
    rb = run([str(compiler), "build", "-O1", str(small_ax), "-o", str(base_exe)])
    if rb.returncode != 0 or not base_exe.exists():
        fail(f"base build failed ({rb.returncode}): {rb.stderr}")
    base_bytes = base_exe.read_bytes()

    lm_gen = tmp / "small_lm_gen.exe"
    rlg = run([str(compiler), "build", "-O1", "--low-memory", "--max-memory", "256m", str(small_ax), "-o", str(lm_gen)])
    if rlg.returncode != 0 or not lm_gen.exists():
        fail(f"--low-memory --max-memory 256m failed ({rlg.returncode}): {rlg.stderr}")
    if lm_gen.read_bytes() != base_bytes:
        fail("--low-memory --max-memory 256m output differs from default")

    # 5. Exact u64 overflow boundary and empty `=` value -> exit 2 + AX_DRIVER_USAGE
    bad_edge = [
        "",
        "18446744073709551616",   # 2^64 (u64::MAX + 1)
        "17179869184G",           # 2^34 * 2^30 = 2^64
        "10ki",
        "10ib",
        " 64K",
        "64K ",
    ]
    for bad in bad_edge:
        ru = run([str(compiler), "build", f"--max-memory={bad}", str(small_ax), "-o", str(tmp / "bad_edge.exe")])
        if ru.returncode != 2 or "AX_DRIVER_USAGE" not in ru.stderr:
            fail(f"bad --max-memory={bad!r} expected exit 2 + AX_DRIVER_USAGE, got rc={ru.returncode} stderr={ru.stderr!r}")

    # 6. Short flag `-j` positive (`-j 4`, `-j=4`, `-j4`) with `--low-memory` and negative (`-j 0`, `-j=0`, `-j0`, `-j abc`, `-j`, `--jobs 1048577`)
    for idx, jflags in enumerate([["-j", "4"], ["-j=4"], ["-j4"]]):
        j_exe = tmp / f"small_j_{idx}.exe"
        rj = run([str(compiler), "build", "-O1", "--low-memory", *jflags, str(small_ax), "-o", str(j_exe)])
        if rj.returncode != 0 or not j_exe.exists():
            fail(f"--low-memory {jflags} failed ({rj.returncode}): {rj.stderr}")
        if j_exe.read_bytes() != base_bytes:
            fail(f"--low-memory {jflags} output differs from default")

    for bad_jflags in [["-j", "0"], ["-j=0"], ["-j0"], ["-j", "abc"], ["-j"], ["--jobs", "1048577"]]:
        rjb = run([str(compiler), "build", *bad_jflags, str(small_ax), "-o", str(tmp / "bad_j.exe")])
        if rjb.returncode != 2:
            fail(f"bad {bad_jflags} expected exit 2, got rc={rjb.returncode} stderr={rjb.stderr!r}")
        if bad_jflags != ["-j"] and "AX_DRIVER_USAGE" not in rjb.stderr:
            fail(f"bad {bad_jflags} missing AX_DRIVER_USAGE: {rjb.stderr!r}")

    print("qa-t788-edge checks passed")


if __name__ == "__main__":
    main()
