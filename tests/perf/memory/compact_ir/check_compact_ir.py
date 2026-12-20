"""T787 (ADR-0064 D2/D3, SPEC-76 AXS-MEM-011): compact IR, interning & buffer-trim checks.

usage: check_compact_ir.py <compiler> <repo root> <tmp dir>

Verifies:
1. Default `--mem-report` emits no `mem-detail:` lines.
2. `AXIOM_MEM_REPORT_DETAIL=1` with `--mem-report` on `tests/run/numeric/intrinsic_ops.ax` (-O1):
   - `MirStmt_cap_slack == 0`, `MirBb_cap_slack == 0`, `MirLocalDecl_cap_slack == 0`;
   - `MirArena_abandoned_growth` and `MirArena_chunk_slack` are each < 5% of `MirArena_total_cap`;
   - `OwnStage_max_arena_cap < 2 MiB` (`mir_drain_mono_worklist` + `pipeline_stage_own` reset per fn);
   - total `heap_peak < 65 MiB` (vs 100.1 MiB T784 baseline).
3. Output invariance: executable bytes are identical with/without `AXIOM_MEM_REPORT_DETAIL=1` and
   with/without `AXIOM_DEBUG_POISON_ARENA=1` at `-O0` and `-O1` on `mir_release_fixture.ax`, and the
   built fixture runs with exact stdout `mir_release_ok\\n` and exit code 0.
"""

import hashlib
import os
import re
import subprocess
import sys

COMPILER = sys.argv[1]
ROOT = sys.argv[2]
TMP = sys.argv[3]

B3 = os.path.join(ROOT, "tests", "run", "numeric", "intrinsic_ops.ax")
FIXTURE = os.path.join(ROOT, "tests", "perf", "memory", "mir_release", "mir_release_fixture.ax")

DETAIL_RE = re.compile(r"^mem-detail: (?P<name>\S+) count=(?P<count>\d+) sizeof=(?P<sizeof>\d+) bytes=(?P<bytes>\d+)$")
TOTAL_RE = re.compile(r"^mem: total .*heap_peak=(?P<heap_peak>\d+)")


def fail(msg):
    sys.stderr.write("FAIL: %s\n" % msg)
    sys.exit(1)


def run_compiler(args, detail=False, poison=False, expect_rc=0):
    env = dict(os.environ)
    env.pop("AXIOM_MEM_REPORT_DETAIL", None)
    env.pop("AXIOM_DEBUG_POISON_ARENA", None)
    if detail:
        env["AXIOM_MEM_REPORT_DETAIL"] = "1"
    if poison:
        env["AXIOM_DEBUG_POISON_ARENA"] = "1"
    r = subprocess.run([COMPILER] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    if r.returncode != expect_rc:
        fail("`%s` (detail=%s poison=%s) exited %d, expected %d; stderr=%r"
             % (" ".join(args), detail, poison, r.returncode, expect_rc, r.stderr[:600]))
    return r


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def parse_detail(text):
    rows = {}
    for ln in text.splitlines():
        m = DETAIL_RE.match(ln)
        if m:
            rows[m.group("name")] = {
                "count": int(m.group("count")),
                "sizeof": int(m.group("sizeof")),
                "bytes": int(m.group("bytes")),
            }
    return rows


def check_b3_compact_and_detail():
    exe_plain = os.path.join(TMP, "b3_plain.exe")
    exe_detail = os.path.join(TMP, "b3_detail.exe")
    r_plain = run_compiler(["build", "-O1", "--mem-report", "-o", exe_plain, B3], detail=False)
    plain_text = r_plain.stdout.decode("utf-8", "replace")
    if "mem-detail:" in plain_text:
        fail("default `--mem-report` must not emit `mem-detail:` lines without AXIOM_MEM_REPORT_DETAIL=1")

    r_det = run_compiler(["build", "-O1", "--mem-report", "-o", exe_detail, B3], detail=True)
    det_text = r_det.stdout.decode("utf-8", "replace")
    if sha(exe_plain) != sha(exe_detail):
        fail("B3 executable differs with AXIOM_MEM_REPORT_DETAIL=1")

    rows = parse_detail(det_text)
    for req in ("HirExpr", "MirStmt_live", "MirStmt_cap_slack", "MirBb_cap_slack",
                "MirLocalDecl_cap_slack", "MirArena_abandoned_growth",
                "MirArena_chunk_slack", "MirArena_total_cap", "OwnStage_max_arena_cap"):
        if req not in rows:
            fail("missing `mem-detail:` row %r" % req)

    for slack_key in ("MirStmt_cap_slack", "MirBb_cap_slack", "MirLocalDecl_cap_slack"):
        if rows[slack_key]["bytes"] != 0:
            fail("%s expected 0 after MIR compaction, got %d" % (slack_key, rows[slack_key]["bytes"]))

    mir_cap = rows["MirArena_total_cap"]["bytes"]
    if mir_cap <= 0:
        fail("MirArena_total_cap must be > 0, got %d" % mir_cap)
    if rows["MirArena_abandoned_growth"]["bytes"] * 20 > mir_cap:
        fail("MirArena_abandoned_growth %d exceeds 5%% of MirArena_total_cap %d"
             % (rows["MirArena_abandoned_growth"]["bytes"], mir_cap))
    if rows["MirArena_chunk_slack"]["bytes"] * 20 > mir_cap:
        fail("MirArena_chunk_slack %d exceeds 5%% of MirArena_total_cap %d"
             % (rows["MirArena_chunk_slack"]["bytes"], mir_cap))
    if rows["OwnStage_max_arena_cap"]["bytes"] >= 2 * 1024 * 1024:
        fail("OwnStage_max_arena_cap %d >= 2 MiB (expected per-function reset)"
             % rows["OwnStage_max_arena_cap"]["bytes"])

    m = None
    for ln in det_text.splitlines():
        mm = TOTAL_RE.match(ln)
        if mm:
            m = mm
    if m is None:
        fail("missing `mem: total` line in B3 detail output")
    heap_peak = int(m.group("heap_peak"))
    if heap_peak >= 65 * 1024 * 1024:
        fail("B3 heap_peak %d >= 65 MiB (expected >= 25%% reduction below 100.1 MiB T784 baseline)" % heap_peak)
    print("B3 compact: MirArena_total_cap=%d heap_peak=%d (0 slack)" % (mir_cap, heap_peak))


def check_poison_and_exec():
    for opt in ("O0", "O1"):
        exe_a = os.path.join(TMP, "fix_%s_plain.exe" % opt)
        exe_b = os.path.join(TMP, "fix_%s_poison.exe" % opt)
        run_compiler(["build", "-" + opt, "-o", exe_a, FIXTURE], poison=False)
        run_compiler(["build", "-" + opt, "-o", exe_b, FIXTURE], poison=True)
        if sha(exe_a) != sha(exe_b):
            fail("mir_release_fixture -%s differs under AXIOM_DEBUG_POISON_ARENA=1" % opt)
        ex = subprocess.run([exe_b], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if ex.returncode != 0 or ex.stdout.replace(b"\r\n", b"\n") != b"mir_release_ok\n":
            fail("mir_release_fixture -%s rc=%d stdout=%r" % (opt, ex.returncode, ex.stdout))


def main():
    os.makedirs(TMP, exist_ok=True)
    check_b3_compact_and_detail()
    check_poison_and_exec()
    print("compact-ir checks passed")


if __name__ == "__main__":
    main()
