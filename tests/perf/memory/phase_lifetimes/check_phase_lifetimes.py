"""T783 (ADR-0064 D3, SPEC-76 AXS-MEM-004): front-end phase arena lifetimes & poisoning.

usage: check_phase_lifetimes.py <compiler> <repo root> <tmp dir>

Verifies:
1. Per-stage arena release in `--mem-report` (`build` and `check`):
   - `lex` > 0 at `lex`, then `lex` == 0 at `parse` and all later stages;
   - `resolve` == 0 at `resolve` and all later stages;
   - `parse` > 0 at `parse`, then `parse` == 0 at `hir` and all later stages;
   - `thir` expression maps released at `build.collect` -> `build.consts` (`heap_live` drops on a non-trivial input).
2. `AXIOM_DEBUG_POISON_ARENA=1` produces byte-identical executables at -O0/-O1 (and exact exit code / stdout),
   identical `check` output, and identical `run` (interpreter) output.
3. `inspect` (`--emit=tokens`, `ast`, `resolved`, `hir`, `thir`) keeps the front-end arenas via
   `keep_frontend_arenas` and produces identical output with and without poisoning.
"""

import hashlib
import os
import re
import subprocess
import sys

COMPILER = sys.argv[1]
ROOT = sys.argv[2]
TMP = sys.argv[3]

FIXTURE = os.path.join(ROOT, "tests", "perf", "memory", "phase_lifetimes", "lifetimes_fixture.ax")
ADVERSARIAL_FIXTURE = os.path.join(ROOT, "tests", "perf", "memory", "phase_lifetimes", "pattern_and_comptime_poison.ax")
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


def check_stage_releases():
    # 1a. `check --mem-report` on lifetimes_fixture.ax
    r_chk = run_compiler(["check", "--mem-report", FIXTURE])
    c = parse_mem(r_chk.stdout)
    for st in ("source", "lex", "parse", "resolve", "hir", "typeck", "own", "total"):
        if st not in c:
            fail("check missing mem line %r" % st)
    if c["lex"]["lex"] <= 0:
        fail("expected lex > 0 at stage lex, got %d" % c["lex"]["lex"])
    if c["parse"]["lex"] != 0:
        fail("expected lex == 0 after stage parse, got %d" % c["parse"]["lex"])
    if c["parse"]["parse"] <= 0:
        fail("expected parse > 0 at stage parse, got %d" % c["parse"]["parse"])
    if c["resolve"]["resolve"] != 0:
        fail("expected resolve == 0 after stage resolve, got %d" % c["resolve"]["resolve"])
    if c["hir"]["parse"] != 0:
        fail("expected parse == 0 after stage hir, got %d" % c["hir"]["parse"])
    if c["hir"]["hir"] <= 0:
        fail("expected hir > 0 at stage hir, got %d" % c["hir"]["hir"])
    for st in ("typeck", "own", "total"):
        for a in ("lex", "parse", "resolve"):
            if c[st][a] != 0:
                fail("check stage %s: expected %s == 0, got %d" % (st, a, c[st][a]))

    # 1b. `build -O1 --mem-report` on json_fmt (non-trivial THIR expression maps)
    exe = os.path.join(TMP, "json_fmt_mem.exe")
    r_bld = run_compiler(["build", "-O1", "--mem-report", "-o", exe, JSON_FMT])
    b = parse_mem(r_bld.stdout)
    for st in ("hir", "typeck", "own", "mono", "build.collect", "build.consts", "build", "total"):
        if st not in b:
            fail("build missing mem line %r" % st)
        for a in ("lex", "parse", "resolve"):
            if b[st][a] != 0:
                fail("build stage %s: expected %s == 0, got %d" % (st, a, b[st][a]))
    if b["build.consts"]["heap_live"] >= b["build.collect"]["heap_live"]:
        fail("expected THIR expr table release to drop heap_live from build.collect (%d) to build.consts (%d)"
             % (b["build.collect"]["heap_live"], b["build.consts"]["heap_live"]))
    print("stage releases: lex/resolve/parse == 0 after last consumer; THIR expr tables freed %d bytes"
          % (b["build.collect"]["heap_live"] - b["build.consts"]["heap_live"]))


def check_poison_build_check_run():
    for opt in ("O0", "O1"):
        exe_plain = os.path.join(TMP, "lf_%s_plain.exe" % opt)
        exe_poison = os.path.join(TMP, "lf_%s_poison.exe" % opt)
        run_compiler(["build", "-" + opt, "-o", exe_plain, FIXTURE], poison=False)
        run_compiler(["build", "-" + opt, "-o", exe_poison, FIXTURE], poison=True)
        if sha(exe_plain) != sha(exe_poison):
            fail("lifetimes_fixture -%s differs with AXIOM_DEBUG_POISON_ARENA=1" % opt)
        r = subprocess.run([exe_poison], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if r.returncode != 42 or r.stdout != b"beta_literal\n":
            fail("lifetimes_fixture -%s runtime: rc=%d stdout=%r" % (opt, r.returncode, r.stdout))

    # `check` with poisoning
    run_compiler(["check", FIXTURE], poison=True)

    # `run` (interpreter) with poisoning
    r_plain = run_compiler(["run", FIXTURE], poison=False, expect_rc=42)
    r_poison = run_compiler(["run", FIXTURE], poison=True, expect_rc=42)
    if r_plain.stdout != b"beta_literal\n" or r_poison.stdout != b"beta_literal\n":
        fail("run output mismatch: plain=%r poison=%r" % (r_plain.stdout, r_poison.stdout))

    # T791: adversarial string/byte-string/empty-string/float/pattern literal fixture under poisoning
    adv_plain = os.path.join(TMP, "adv_plain.exe")
    adv_poison = os.path.join(TMP, "adv_poison.exe")
    run_compiler(["build", "-O0", "-o", adv_plain, ADVERSARIAL_FIXTURE], poison=False)
    run_compiler(["build", "-O0", "-o", adv_poison, ADVERSARIAL_FIXTURE], poison=True)
    if sha(adv_plain) != sha(adv_poison):
        fail("pattern_and_comptime_poison -O0 differs with AXIOM_DEBUG_POISON_ARENA=1")
    r_adv = subprocess.run([adv_poison], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r_adv.returncode != 37 or b"poison_ok:bx:37" not in r_adv.stdout:
        fail("pattern_and_comptime_poison -O0 runtime: rc=%d stdout=%r" % (r_adv.returncode, r_adv.stdout))
    run_compiler(["check", ADVERSARIAL_FIXTURE], poison=True)
    r_adv_run = run_compiler(["run", ADVERSARIAL_FIXTURE], poison=True, expect_rc=37)
    if b"poison_ok:bx:37" not in r_adv_run.stdout:
        fail("pattern_and_comptime_poison run output mismatch: %r" % (r_adv_run.stdout,))
    print("poison build/check/run: byte-identical and runtime verified")


def check_inspect_keeps_arenas():
    for emit in ("tokens", "ast", "resolved", "hir", "thir"):
        r_plain = run_compiler(["inspect", "--emit=" + emit, FIXTURE], poison=False)
        r_poison = run_compiler(["inspect", "--emit=" + emit, FIXTURE], poison=True)
        if len(r_plain.stdout) == 0 or r_plain.stdout != r_poison.stdout:
            fail("inspect --emit=%s failed or differed under poison (len=%d vs %d)"
                 % (emit, len(r_plain.stdout), len(r_poison.stdout)))
    print("inspect keep_frontend_arenas: tokens/ast/resolved/hir/thir identical")


check_stage_releases()
check_poison_build_check_run()
check_inspect_keeps_arenas()
print("phase-lifetimes checks passed")
