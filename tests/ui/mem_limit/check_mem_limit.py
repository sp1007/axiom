#!/usr/bin/env python3
"""T788 UI test for `--max-memory <bytes>` and `AX_DRIVER_MEMORY_LIMIT` (SPEC-76 AXS-MEM-008)."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path


def run(cmd, env=None):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)


def fail(msg):
    sys.stderr.write("FAIL: " + msg + "\n")
    sys.exit(1)


def parse_stage_peaks(text):
    out = {}
    for line in text.splitlines():
        m = re.match(r"^mem:\s+(\S+)\s+(.*)$", line)
        if not m:
            continue
        stage = m.group(1)
        kv = dict(re.findall(r"(\w+)=([\d.]+)", m.group(2)))
        if "heap_peak" in kv:
            out[stage] = int(float(kv["heap_peak"]))
    return out


def main():
    if len(sys.argv) != 4:
        fail("usage: check_mem_limit.py <compiler> <fixtures_dir> <tmp_dir>")
    compiler = Path(sys.argv[1]).resolve()
    fixtures = Path(sys.argv[2]).resolve()
    tmp = Path(sys.argv[3]).resolve()
    tmp.mkdir(parents=True, exist_ok=True)

    small_ax = fixtures / "small.ax"
    medium_ax = fixtures / "medium.ax"

    # 1. Tiny limit -> exit 1, AX_DRIVER_MEMORY_LIMIT, no artifact (human mode)
    tiny_out = tmp / "tiny_human.exe"
    if tiny_out.exists():
        tiny_out.unlink()
    r = run([str(compiler), "build", "--max-memory", "1024", str(small_ax), "-o", str(tiny_out)])
    if r.returncode != 1:
        fail(f"tiny limit expected exit 1, got {r.returncode}: stderr={r.stderr!r}")
    if tiny_out.exists():
        fail("tiny limit must not write output artifact")
    if "AX_DRIVER_MEMORY_LIMIT" not in r.stderr:
        fail(f"tiny limit stderr missing AX_DRIVER_MEMORY_LIMIT: {r.stderr!r}")
    if "stage source" not in r.stderr or "limit=1024" not in r.stderr:
        fail(f"tiny limit stderr missing stage/limit details: {r.stderr!r}")

    # 2. Determinism over 3 runs (human + JSON modes, K suffix)
    json_results = []
    human_stderrs = []
    for i in range(3):
        out_j = tmp / f"det_json_{i}.exe"
        if out_j.exists():
            out_j.unlink()
        rj = run([str(compiler), "build", "--max-memory", "64K", "--json", str(small_ax), "-o", str(out_j)])
        if rj.returncode != 1:
            fail(f"det json run {i}: expected exit 1, got {rj.returncode}: {rj.stderr!r}")
        if out_j.exists():
            fail(f"det json run {i}: artifact must not exist")
        try:
            doc = json.loads(rj.stderr if rj.stderr.strip().startswith("{") else rj.stdout)
        except Exception as e:
            fail(f"det json run {i}: invalid json ({e}): stdout={rj.stdout!r} stderr={rj.stderr!r}")
        diags = doc.get("diagnostics", [])
        if not diags:
            fail(f"det json run {i}: no diagnostics in json: {doc}")
        d0 = diags[0]
        if d0.get("code") != "AX_DRIVER_MEMORY_LIMIT":
            fail(f"det json run {i}: expected AX_DRIVER_MEMORY_LIMIT, got {d0.get('code')!r}")
        data = d0.get("data", {})
        if data.get("limit") != 65536:
            fail(f"det json run {i}: expected data.limit=65536, got {data.get('limit')!r}")
        if not isinstance(data.get("stage"), str) or not data.get("stage"):
            fail(f"det json run {i}: missing data.stage: {data}")
        if not isinstance(data.get("current"), int) or data["current"] <= 65536:
            fail(f"det json run {i}: invalid data.current: {data}")
        json_results.append((data["stage"], data["limit"], data["current"]))

        out_h = tmp / f"det_human_{i}.exe"
        if out_h.exists():
            out_h.unlink()
        rh = run([str(compiler), "build", "--max-memory=64K", str(small_ax), "-o", str(out_h)])
        if rh.returncode != 1 or out_h.exists():
            fail(f"det human run {i}: expected exit 1 and no artifact, got {rh.returncode}")
        human_stderrs.append(rh.stderr)

    if len(set(json_results)) != 1:
        fail(f"non-deterministic JSON diagnostic over 3 runs: {json_results}")
    if len(set(human_stderrs)) != 1:
        fail(f"non-deterministic human diagnostic over 3 runs: {human_stderrs}")

    # 3. Mid-pipeline limit: measure source vs total peak on medium.ax and pick a limit between them
    probe_exe = tmp / "medium_probe.exe"
    rp = run([str(compiler), "build", "-O1", "--mem-report", str(medium_ax), "-o", str(probe_exe)])
    if rp.returncode != 0:
        fail(f"medium probe build failed ({rp.returncode}): {rp.stderr}")
    peaks = parse_stage_peaks(rp.stdout)
    src_peak = peaks.get("source", 0)
    tot_peak = peaks.get("total", 0)
    if src_peak <= 0 or tot_peak <= src_peak:
        fail(f"unexpected stage peaks on medium.ax: source={src_peak} total={tot_peak}")
    mid_limit = (src_peak + tot_peak) // 2
    mid_out = tmp / "medium_mid.exe"
    if mid_out.exists():
        mid_out.unlink()
    rm = run([str(compiler), "build", "-O1", "--max-memory", str(mid_limit), "--json", str(medium_ax), "-o", str(mid_out)])
    if rm.returncode != 1 or mid_out.exists():
        fail(f"mid limit ({mid_limit}) expected exit 1 and no artifact, got {rm.returncode}")
    doc_m = json.loads(rm.stderr if rm.stderr.strip().startswith("{") else rm.stdout)
    d_m = doc_m["diagnostics"][0]
    if d_m.get("code") != "AX_DRIVER_MEMORY_LIMIT":
        fail(f"mid limit expected AX_DRIVER_MEMORY_LIMIT, got {d_m}")
    if d_m["data"]["stage"] == "source":
        fail(f"mid limit ({mid_limit} > source {src_peak}) should trigger after source, got {d_m['data']}")
    if d_m["data"]["current"] <= mid_limit:
        fail(f"mid limit current <= limit: {d_m['data']}")

    # 4. Generous limits (M, G, MB, GiB) -> success, byte-identical output, runs cleanly
    base_exe = tmp / "small_default.exe"
    rb = run([str(compiler), "build", "-O1", str(small_ax), "-o", str(base_exe)])
    if rb.returncode != 0 or not base_exe.exists():
        fail(f"default build failed ({rb.returncode}): {rb.stderr}")
    base_bytes = base_exe.read_bytes()

    for idx, val in enumerate(["256M", "1G", "512MB", "1GiB"]):
        gen_exe = tmp / f"small_gen_{idx}.exe"
        rg = run([str(compiler), "build", "-O1", "--max-memory", val, str(small_ax), "-o", str(gen_exe)])
        if rg.returncode != 0 or not gen_exe.exists():
            fail(f"generous limit {val} failed ({rg.returncode}): {rg.stderr}")
        if gen_exe.read_bytes() != base_bytes:
            fail(f"generous limit {val} changed output bytes")
    rr = run([str(tmp / "small_gen_0.exe")])
    if rr.returncode != 0 or rr.stdout.strip() != "ok":
        fail(f"generous limit exe output mismatch: rc={rr.returncode} stdout={rr.stdout!r}")

    # 5. Usage errors -> exit 2 + AX_DRIVER_USAGE
    bad_mem_vals = ["0", "-10", "abc", "10T", "10MBx", "99999999999999999999G"]
    for bad in bad_mem_vals:
        ru = run([str(compiler), "build", "--max-memory", bad, str(small_ax), "-o", str(tmp / "bad.exe")])
        if ru.returncode != 2:
            fail(f"bad --max-memory {bad!r} expected exit 2, got {ru.returncode}: {ru.stderr!r}")
        if "AX_DRIVER_USAGE" not in ru.stderr:
            fail(f"bad --max-memory {bad!r} missing AX_DRIVER_USAGE: {ru.stderr!r}")

    rmis = run([str(compiler), "build", "--max-memory"])
    if rmis.returncode != 2:
        fail(f"missing --max-memory arg expected exit 2, got {rmis.returncode}")

    rbool = run([str(compiler), "build", "--low-memory=1", str(small_ax), "-o", str(tmp / "bad.exe")])
    if rbool.returncode != 2:
        fail(f"--low-memory=1 expected exit 2, got {rbool.returncode}")

    for bad_j in ["0", "abc", "-1"]:
        rj = run([str(compiler), "build", "--jobs", bad_j, str(small_ax), "-o", str(tmp / "bad.exe")])
        if rj.returncode != 2 or "AX_DRIVER_USAGE" not in rj.stderr:
            fail(f"bad --jobs {bad_j!r} expected exit 2 + AX_DRIVER_USAGE, got {rj.returncode}: {rj.stderr!r}")

    print("mem-limit checks passed")


if __name__ == "__main__":
    main()
