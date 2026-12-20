"""T787 QA adversarial seam test: compact MIR pointer-bearing fields & detail-flag edge cases.

usage: qa_compact_seams.py <compiler> <repo root> <tmp dir>

Verifies:
1. `AXIOM_MEM_REPORT_DETAIL=0` with `--mem-report` emits NO `mem-detail:` lines.
2. `AXIOM_MEM_REPORT_DETAIL=1` WITHOUT `--mem-report` emits NO `mem-detail:` lines.
3. `AXIOM_MEM_REPORT_DETAIL=1` WITH `--mem-report` on `qa_compact_seams_fixture.ax` (-O0 & -O1):
   - `MirStmt_cap_slack == 0`, `MirBb_cap_slack == 0`, `MirLocalDecl_cap_slack == 0`;
   - `OwnStage_max_arena_cap < 2 MiB`;
   - byte-identical output vs plain build and vs `AXIOM_DEBUG_POISON_ARENA=1` build;
   - built native binary executes with exact stdout `qa_compact_seams_ok\\n` and exit code 42.
"""

import hashlib
import os
import re
import subprocess
import sys

COMPILER = sys.argv[1]
ROOT = sys.argv[2]
TMP = sys.argv[3]

FIXTURE = os.path.join(ROOT, "tests", "perf", "memory", "compact_ir", "qa_compact_seams_fixture.ax")
DETAIL_RE = re.compile(r"^mem-detail: (?P<name>\S+) count=(?P<count>\d+) sizeof=(?P<sizeof>\d+) bytes=(?P<bytes>\d+)$")


def fail(msg):
    sys.stderr.write("FAIL: %s\n" % msg)
    sys.exit(1)


def run_compiler(args, detail_val=None, poison=False):
    env = dict(os.environ)
    env.pop("AXIOM_MEM_REPORT_DETAIL", None)
    env.pop("AXIOM_DEBUG_POISON_ARENA", None)
    if detail_val is not None:
        env["AXIOM_MEM_REPORT_DETAIL"] = detail_val
    if poison:
        env["AXIOM_DEBUG_POISON_ARENA"] = "1"
    r = subprocess.run([COMPILER] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    if r.returncode != 0:
        fail("`%s` (detail=%r poison=%s) exited %d; stderr=%r"
             % (" ".join(args), detail_val, poison, r.returncode, r.stderr[:600]))
    return r


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def parse_detail(text):
    rows = {}
    for ln in text.splitlines():
        m = DETAIL_RE.match(ln)
        if m:
            rows[m.group("name")] = int(m.group("bytes"))
    return rows


def main():
    os.makedirs(TMP, exist_ok=True)

    # 1. Negative env-flag cases: DETAIL=0 with --mem-report, DETAIL=1 without --mem-report.
    exe_zero = os.path.join(TMP, "seams_detail0.exe")
    r0 = run_compiler(["build", "-O1", "--mem-report", "-o", exe_zero, FIXTURE], detail_val="0")
    if "mem-detail:" in r0.stdout.decode("utf-8", "replace"):
        fail("AXIOM_MEM_REPORT_DETAIL=0 must not emit mem-detail: lines")

    exe_noflag = os.path.join(TMP, "seams_noflag.exe")
    r_nf = run_compiler(["build", "-O1", "-o", exe_noflag, FIXTURE], detail_val="1")
    if "mem-detail:" in r_nf.stdout.decode("utf-8", "replace"):
        fail("AXIOM_MEM_REPORT_DETAIL=1 without --mem-report must not emit mem-detail: lines")
    if sha(exe_zero) != sha(exe_noflag):
        fail("executable differs between --mem-report (DETAIL=0) and plain build")

    # 2. Both -O0 and -O1: detail mode, poison mode, byte-identical exe, and live native execution.
    for opt in ("O0", "O1"):
        exe_plain = os.path.join(TMP, "seams_%s_plain.exe" % opt)
        exe_det = os.path.join(TMP, "seams_%s_det.exe" % opt)
        exe_pois = os.path.join(TMP, "seams_%s_pois.exe" % opt)

        run_compiler(["build", "-" + opt, "-o", exe_plain, FIXTURE], detail_val=None, poison=False)
        r_det = run_compiler(["build", "-" + opt, "--mem-report", "-o", exe_det, FIXTURE], detail_val="1", poison=False)
        run_compiler(["build", "-" + opt, "-o", exe_pois, FIXTURE], detail_val=None, poison=True)

        h_plain = sha(exe_plain)
        if sha(exe_det) != h_plain:
            fail("-%s executable differs with AXIOM_MEM_REPORT_DETAIL=1" % opt)
        if sha(exe_pois) != h_plain:
            fail("-%s executable differs with AXIOM_DEBUG_POISON_ARENA=1" % opt)

        rows = parse_detail(r_det.stdout.decode("utf-8", "replace"))
        for slack_key in ("MirStmt_cap_slack", "MirBb_cap_slack", "MirLocalDecl_cap_slack"):
            if slack_key not in rows:
                fail("-%s missing %s in mem-detail output" % (opt, slack_key))
            if rows[slack_key] != 0:
                fail("-%s %s expected 0, got %d" % (opt, slack_key, rows[slack_key]))
        if rows.get("OwnStage_max_arena_cap", 2 * 1024 * 1024) >= 2 * 1024 * 1024:
            fail("-%s OwnStage_max_arena_cap >= 2 MiB: %r" % (opt, rows.get("OwnStage_max_arena_cap")))

        ex = subprocess.run([exe_pois], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if ex.returncode != 42 or ex.stdout.replace(b"\r\n", b"\n") != b"qa_compact_seams_ok\n":
            fail("-%s native run rc=%d stdout=%r (expected rc=42, stdout='qa_compact_seams_ok\\n')"
                 % (opt, ex.returncode, ex.stdout))

    print("qa compact-ir seams passed")


if __name__ == "__main__":
    main()
