"""T784 (ADR-0064 D3, SPEC-76 AXS-MEM-004/012): per-body MIR release & poison safety checks.

usage: check_mir_release.py <compiler> <repo root> <tmp dir>

Verifies:
1. Per-stage/sub-phase MIR release in `--mem-report` on `examples/json_fmt/main.ax` (`build -O1`):
   - `mir == 0` at `own` (per-function scratch arena) and at `build.obj_final` / `build` / `total`;
   - `heap_live` drops between `build.consts` and `build.obj_final` as per-body MIR arenas are freed
     during callee-first codegen (`build.lir_encode`).
2. `--mem-report --json` includes `"ctm_cache_bytes"` (integer >= 0).
3. `AXIOM_DEBUG_POISON_ARENA=1` produces byte-identical executables at -O0 and -O1 on
   `mir_release_fixture.ax` (leaf, diamond callers, mutual recursion, static ref, comptime specialization)
   and runs with exact stdout and exit code 0.
"""

import hashlib
import json
import os
import re
import subprocess
import sys

COMPILER = sys.argv[1]
ROOT = sys.argv[2]
TMP = sys.argv[3]

FIXTURE = os.path.join(ROOT, "tests", "perf", "memory", "mir_release", "mir_release_fixture.ax")
JSON_FMT = os.path.join(ROOT, "examples", "json_fmt", "main.ax")

PARTS = ("lex", "parse", "resolve", "hir", "mir", "backend", "thir", "sess", "proj")
LINE_RE = re.compile(
    r"^mem: (?P<name>[a-z_.]+) arenas=(?P<arenas>\d+)"
    + "".join(" %s=(?P<%s>\\d+)" % (p, p) for p in PARTS)
    + r" heap_live=(?P<heap_live>\d+) heap_peak=(?P<heap_peak>\d+)"
)


def fail(msg):
    sys.stderr.write("FAIL: %s\n" % msg)
    sys.exit(1)


def run_compiler(args, poison=False, expect_rc=0):
    env = dict(os.environ)
    env.pop("AXIOM_DEBUG_POISON_ARENA", None)
    if poison:
        env["AXIOM_DEBUG_POISON_ARENA"] = "1"
    r = subprocess.run([COMPILER] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    if expect_rc is not None and r.returncode != expect_rc:
        fail("`%s` (poison=%s) exited %d, expected %d; stderr=%r"
             % (" ".join(args), poison, r.returncode, expect_rc, r.stderr[:600]))
    return r


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def parse_mem(out):
    rows = {}
    for ln in out.decode("utf-8").splitlines():
        m = LINE_RE.match(ln)
        if m:
            d = m.groupdict()
            rows[d["name"]] = {k: int(d[k]) for k in ("arenas", "heap_live", "heap_peak") + PARTS}
    return rows


def check_mir_body_release():
    exe = os.path.join(TMP, "json_fmt_mir_release.exe")
    r = run_compiler(["build", "-O1", "--mem-report", "-o", exe, JSON_FMT])
    rows = parse_mem(r.stdout)
    for st in ("own", "mono", "build.collect", "build.consts", "build.lir_encode", "build.obj_final", "build", "total"):
        if st not in rows:
            fail("missing mem line %r" % st)
        if rows[st]["mir"] != 0:
            fail("stage %s: expected shared mir_arena == 0 (per-body arenas), got %d" % (st, rows[st]["mir"]))
    live_consts = rows["build.consts"]["heap_live"]
    live_obj = rows["build.obj_final"]["heap_live"]
    if live_obj >= live_consts:
        fail("expected per-body MIR release to drop heap_live from build.consts (%d) to build.obj_final (%d)"
             % (live_consts, live_obj))
    print("mir release: shared mir=0; heap_live dropped %d bytes from build.consts to build.obj_final"
          % (live_consts - live_obj))


def check_json_ctm_cache_field():
    exe = os.path.join(TMP, "fixture_json.exe")
    r = run_compiler(["build", "-O1", "--mem-report", "--json", "-o", exe, FIXTURE])
    doc = json.loads(r.stdout.decode("utf-8"))
    if "ctm_cache_bytes" not in doc or not isinstance(doc["ctm_cache_bytes"], int) or doc["ctm_cache_bytes"] < 0:
        fail("expected non-negative integer ctm_cache_bytes in --mem-report --json, got %r"
             % (doc.get("ctm_cache_bytes"),))


def check_poison_determinism():
    for opt in ("O0", "O1"):
        exe_plain = os.path.join(TMP, "mir_rel_%s_plain.exe" % opt)
        exe_poison = os.path.join(TMP, "mir_rel_%s_poison.exe" % opt)
        run_compiler(["build", "-" + opt, "-o", exe_plain, FIXTURE], poison=False)
        run_compiler(["build", "-" + opt, "-o", exe_poison, FIXTURE], poison=True)
        if sha(exe_plain) != sha(exe_poison):
            fail("mir_release_fixture -%s differs under AXIOM_DEBUG_POISON_ARENA=1" % opt)
        r = subprocess.run([exe_poison], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if r.returncode != 0 or r.stdout.replace(b"\r\n", b"\n") != b"mir_release_ok\n":
            fail("mir_release_fixture -%s (poisoned) rc=%d stdout=%r" % (opt, r.returncode, r.stdout))


def main():
    os.makedirs(TMP, exist_ok=True)
    check_mir_body_release()
    check_json_ctm_cache_field()
    check_poison_determinism()
    print("mir-release checks passed")


if __name__ == "__main__":
    main()
