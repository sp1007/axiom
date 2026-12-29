"""T778 (ADR-0064 D5, SPEC-76 AXS-MEM-001): structural checks of `--mem-report`.

usage: check_mem_report.py <compiler> <fixtures dir> <tmp dir>

Every check is exact (line structure, order, arithmetic relations, determinism across two runs, byte equality of the
produced executables with and without the flag); none of them accepts "exit code 0" as evidence.
"""

import hashlib
import json
import os
import re
import subprocess
import sys

COMPILER = sys.argv[1]
FIX = sys.argv[2]
TMP = sys.argv[3]
HELLO = os.path.join(FIX, "hello.ax")
TYPE_ERROR = os.path.join(FIX, "type_error.ax")

STAGES = ["source", "lex", "parse", "resolve", "hir", "typeck", "own", "run", "mono", "build"]
GROUPS = ["build.mir", "build.collect", "build.consts", "build.lir_encode", "build.obj_final", "build.link_write"]
ORDER = STAGES + GROUPS + ["total"]
PARTS = ["lex", "parse", "resolve", "hir", "mir", "backend", "thir", "sess", "proj"]

LINE_RE = re.compile(
    r"^mem: (?P<name>[a-z_.]+) arenas=(?P<arenas>\d+)"
    + "".join(" %s=(?P<%s>\\d+)" % (p, p) for p in PARTS)
    + r" heap_live=(?P<heap_live>\d+) heap_peak=(?P<heap_peak>\d+)"
    + r" ws_peak=(?P<ws>\d+\.\d) commit_peak=(?P<commit>\d+\.\d)(?: peak_rss=(?P<rss>\d+\.\d))?$"
)


def fail(msg):
    sys.stderr.write("FAIL: %s\n" % msg)
    sys.exit(1)


def run(args, expect_rc=0):
    r = subprocess.run([COMPILER] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != expect_rc:
        fail("`%s` exited %d, expected %d; stderr=%r" % (" ".join(args), r.returncode, expect_rc, r.stderr[:400]))
    return r


def parse_lines(out, only_mem=True):
    """The `mem:` lines of `out` as a list of dicts, in output order."""
    text = out.decode("utf-8")
    rows = []
    for ln in text.split("\n"):
        if not ln:
            continue
        m = LINE_RE.match(ln)
        if not m:
            if only_mem:
                fail("stdout line is not a well-formed mem line: %r" % ln)
            continue
        d = m.groupdict()
        d["raw"] = ln
        rows.append(d)
    return rows


def deterministic(row):
    """The deterministic prefix of a mem line (everything before the OS fields)."""
    return row["raw"].split(" ws_peak=")[0]


def check_row(row):
    total = sum(int(row[p]) for p in PARTS)
    if total != int(row["arenas"]):
        fail("%s: arenas=%s is not the sum of its parts (%d)" % (row["name"], row["arenas"], total))
    # T779: the deterministic host-heap counters. Every arena chunk is a heap allocation, so the live heap covers the arenas.
    if int(row["heap_peak"]) < int(row["heap_live"]):
        fail("%s: heap_peak=%s < heap_live=%s" % (row["name"], row["heap_peak"], row["heap_live"]))
    if int(row["heap_live"]) < int(row["arenas"]):
        fail("%s: heap_live=%s is below arenas=%s" % (row["name"], row["heap_live"], row["arenas"]))
    if float(row["ws"]) <= 0.0:
        fail("%s: ws_peak must be > 0 natively, got %s" % (row["name"], row["ws"]))
    if float(row["commit"]) <= 0.0:
        fail("%s: commit_peak must be > 0 natively, got %s" % (row["name"], row["commit"]))
    if (row["name"] == "total") != (row["rss"] is not None):
        fail("%s: peak_rss belongs to the total line only" % row["name"])


def check_order(names):
    idx = [ORDER.index(n) for n in names]
    if idx != sorted(idx) or len(set(idx)) != len(idx):
        fail("lines are not in stage order without repeats: %r" % names)


def check_monotone(rows):
    """Stage lines never decrease, with one designed exception (T799b, ADR-0064 D3): the project arena, which holds
    the text of every std file, is released at the first stage boundary after `source`, so `proj` is positive on the
    `source` line and exactly 0 on every later line, and the total may drop at that one step by at most the released
    proj bytes. The non-proj arenas never decrease anywhere; a decrease at any other step, or a proj that survives
    past `source`, fails. A `build.*` sub-phase line is a sample taken inside the build stage, so it lies between
    the `mono` line and the `build` line, and the sub-phases are ordered among themselves."""
    prev = 0
    prev_total = 0
    by_name = dict((r["name"], int(r["arenas"]) - int(r["proj"])) for r in rows)
    prev_sub = None
    for r in rows:
        proj = int(r["proj"])
        a = int(r["arenas"]) - proj
        if r["name"] == "source":
            if proj <= 0:
                fail("source: proj=%d, the project arena must hold the std index at the source stage" % proj)
        elif proj != 0:
            fail("%s: proj=%d, the project arena must be released after the source stage" % (r["name"], proj))
        if r["name"].startswith("build."):
            if not (by_name["mono"] <= a <= by_name["build"]):
                fail("%s: arenas=%d outside [mono=%d, build=%d]" % (r["name"], a, by_name["mono"], by_name["build"]))
            if prev_sub is not None and a < prev_sub:
                fail("%s: arenas decreased between sub-phases" % r["name"])
            prev_sub = a
            continue
        if a < prev:
            fail("non-proj arenas decreased at %s: %d < %d" % (r["name"], a, prev))
        if r["name"] != "lex" and int(r["arenas"]) < prev_total:
            fail("arenas decreased at %s: %s < %d (only the proj release at lex may decrease)" % (r["name"], r["arenas"], prev_total))
        prev = a
        prev_total = int(r["arenas"])


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


# --- 1. check: exact stage list, arithmetic, determinism ---------------------------------------------------------

r1 = run(["check", "--mem-report", HELLO])
r2 = run(["check", "--mem-report", HELLO])
rows1 = parse_lines(r1.stdout)
rows2 = parse_lines(r2.stdout)
names = [r["name"] for r in rows1]
if names != ["source", "lex", "parse", "resolve", "hir", "typeck", "own", "total"]:
    fail("check stage lines: %r" % names)
for r in rows1:
    check_row(r)
check_monotone(rows1)
if [deterministic(r) for r in rows1] != [deterministic(r) for r in rows2]:
    fail("arenas fields differ between two runs of the same input")
if rows1[-1]["arenas"] != rows1[-2]["arenas"]:
    fail("total arenas must equal the last stage's arenas for `check`")
if int(rows1[1]["arenas"]) - int(rows1[1]["proj"]) <= int(rows1[0]["arenas"]) - int(rows1[0]["proj"]):
    fail("lexing must grow the non-proj arenas")
if r1.stderr != b"":
    fail("check --mem-report wrote to stderr: %r" % r1.stderr[:200])

# a bigger input has bigger arenas (the counter observes the program)
r_small = run(["check", "--mem-report", os.path.join(FIX, "empty_main.ax")])
small_total = int(parse_lines(r_small.stdout)[-1]["arenas"])
if small_total >= int(rows1[-1]["arenas"]):
    fail("an empty `fn main() {}` must have fewer arena bytes than hello (%d vs %s)" % (small_total, rows1[-1]["arenas"]))

# --- 2. build: stages, sub-phases, determinism, byte-identical outputs with and without the flag -----------------

exe_plain = os.path.join(TMP, "plain.exe")
exe_mem = os.path.join(TMP, "mem.exe")
exe_mem2 = os.path.join(TMP, "mem2.exe")
rp = run(["build", "-o", exe_plain, HELLO])
if rp.stdout != b"" or rp.stderr != b"":
    fail("build without the flag must print nothing: %r %r" % (rp.stdout[:200], rp.stderr[:200]))
rb1 = run(["build", "--mem-report", "-o", exe_mem, HELLO])
rb2 = run(["build", "--mem-report", "-o", exe_mem2, HELLO])
brows1 = parse_lines(rb1.stdout)
brows2 = parse_lines(rb2.stdout)
bnames = [r["name"] for r in brows1]
check_order(bnames)
if bnames[:9] != ["source", "lex", "parse", "resolve", "hir", "typeck", "own", "mono", "build"]:
    fail("build stage lines: %r" % bnames)
if bnames[-1] != "total":
    fail("the last line must be total: %r" % bnames)
subs = [n for n in bnames if n.startswith("build.")]
for need in ("build.mir", "build.lir_encode", "build.obj_final", "build.link_write"):
    if need not in subs:
        fail("missing sub-phase line %s in %r" % (need, bnames))
for r in brows1:
    check_row(r)
check_monotone(brows1)
if [deterministic(r) for r in brows1] != [deterministic(r) for r in brows2]:
    fail("build arenas fields differ between two runs")
by = dict((r["name"], r) for r in brows1)
if int(by["build"]["backend"]) <= int(by["typeck"]["backend"]):
    fail("the build stage must allocate in the backend arena")
if sha(exe_plain) != sha(exe_mem) or sha(exe_plain) != sha(exe_mem2):
    fail("the executable differs with --mem-report")
ex = subprocess.run([exe_mem], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
if ex.returncode != 0 or ex.stdout != "Xin chào thế giới\n".encode("utf-8"):
    fail("built program: rc=%d stdout=%r" % (ex.returncode, ex.stdout))

# --- 3. total line: peak_rss = max(ws_peak, commit_peak) -------------------------------------------------------

tot = brows1[-1]
if abs(float(tot["rss"]) - max(float(tot["ws"]), float(tot["commit"]))) > 0.05:
    fail("peak_rss of the total line is not max(ws_peak, commit_peak): %s" % tot["raw"])

# --- 4. run (interpreter) keeps the program output first, mem lines after it -------------------------------------

rr = run(["run", "--mem-report", HELLO])
head = "Xin chào thế giới\n".encode("utf-8")
if not rr.stdout.startswith(head):
    fail("run output must start with the program output: %r" % rr.stdout[:120])
rrows = parse_lines(rr.stdout[len(head):])
rnames = [r["name"] for r in rrows]
check_order(rnames)
if "run" not in rnames or rnames[-1] != "total":
    fail("run stage lines: %r" % rnames)

# --- 5. diagnostics: the stages that ran are reported, the diagnostic still goes to stderr -----------------------

re_ = run(["check", "--mem-report", TYPE_ERROR], expect_rc=1)
erows = parse_lines(re_.stdout)
enames = [r["name"] for r in erows]
if enames != ["source", "lex", "parse", "resolve", "hir", "typeck", "total"]:
    fail("error run stage lines: %r" % enames)
if b"error" not in re_.stderr and b"AX_" not in re_.stderr:
    fail("the type error must still be reported on stderr: %r" % re_.stderr[:200])

# --- 6. JSON: --time-passes --json and --mem-report --json ------------------------------------------------------


def json_doc(args):
    r = run(args)
    text = r.stdout.decode("utf-8")
    if text.count("\n") != 1 or not text.endswith("\n"):
        fail("the JSON report must be exactly one line: %r" % text[:300])
    try:
        return json.loads(text)
    except ValueError as e:
        fail("stdout is not JSON (%s): %r" % (e, text[:300]))


for flags, kind in ((["--time-passes", "--json"], "time_passes"), (["--mem-report", "--json"], "mem_report"),
                    (["--time-passes", "--mem-report", "--json"], "time_passes")):
    d1 = json_doc(["check"] + flags + [HELLO])
    d2 = json_doc(["check"] + flags + [HELLO])
    if d1.get("schema") != 1 or d1.get("kind") != kind:
        fail("%r: schema/kind: %r %r" % (flags, d1.get("schema"), d1.get("kind")))
    for key in ("total_elapsed_us", "peak_arena_bytes", "peak_mem", "arenas"):
        if not isinstance(d1.get(key), int) or d1[key] <= 0:
            fail("%r: %s must be a positive integer, got %r" % (flags, key, d1.get(key)))
    # T779: `peak_mem` is the deterministic heap peak (bytes requested through the host heap), `heap_peak_bytes` the same number.
    # The command line differs between the text and the JSON run (`--json`, `--time-passes` add argument strings to the heap), so
    # the text report is compared with a 1 % tolerance; two runs of the same command line are exactly equal (checked below).
    if d1["peak_mem"] != d1.get("heap_peak_bytes") or abs(d1["peak_mem"] - int(rows1[-1]["heap_peak"])) * 100 > d1["peak_mem"]:
        fail("%r: peak_mem %d != heap_peak_bytes %r / text heap_peak %s" % (flags, d1["peak_mem"], d1.get("heap_peak_bytes"), rows1[-1]["heap_peak"]))
    if d1["peak_mem"] < d1["arenas"]:
        fail("%r: peak_mem %d is below the arenas %d" % (flags, d1["peak_mem"], d1["arenas"]))
    if d1["peak_mem"] != d2["peak_mem"]:
        fail("%r: peak_mem differs between two runs: %d vs %d" % (flags, d1["peak_mem"], d2["peak_mem"]))
    st = d1.get("stages")
    if [s["name"] for s in st] != ["source", "lex", "parse", "resolve", "hir", "typeck", "own"]:
        fail("%r: stage names: %r" % (flags, [s["name"] for s in st]))
    prev = 0
    for s in st:
        for key in ("elapsed_us", "peak_arena_bytes", "arenas", "heap_live_bytes", "heap_peak_bytes", "ws_peak_bytes", "commit_peak_bytes"):
            if not isinstance(s.get(key), int) or s[key] < 0:
                fail("%r: stage %s field %s: %r" % (flags, s["name"], key, s.get(key)))
        if s["peak_arena_bytes"] < prev:
            fail("%r: peak_arena_bytes decreased at %s" % (flags, s["name"]))
        prev = s["peak_arena_bytes"]
        if s["ws_peak_bytes"] <= 0:
            fail("%r: stage %s ws_peak_bytes must be > 0 natively" % (flags, s["name"]))
    if d1["peak_arena_bytes"] != st[-1]["peak_arena_bytes"]:
        fail("%r: overall peak_arena_bytes %d != last stage %d" % (flags, d1["peak_arena_bytes"], st[-1]["peak_arena_bytes"]))
    if [(s["name"], s["peak_arena_bytes"], s["arenas"]) for s in d1["stages"]] != \
            [(s["name"], s["peak_arena_bytes"], s["arenas"]) for s in d2["stages"]]:
        fail("%r: arena fields differ between two runs" % (flags,))
    # the arenas of the JSON equal the arenas of the text report
    if [s["arenas"] for s in st] != [int(r["arenas"]) for r in rows1[:7]]:
        fail("%r: JSON arenas differ from the text report" % (flags,))

jb = json_doc(["build", "--mem-report", "--json", "-o", os.path.join(TMP, "j.exe"), HELLO])
jn = [s["name"] for s in jb["stages"]]
if jn[:9] != ["source", "lex", "parse", "resolve", "hir", "typeck", "own", "mono", "build"] or "build.link_write" not in jn:
    fail("build JSON stage names: %r" % jn)

# --time-passes (human) is unchanged by the new code: still `time:` lines, no `mem:` lines
rt = run(["check", "--time-passes", HELLO])
if b"time: lex" not in rt.stdout or b"mem:" in rt.stdout:
    fail("--time-passes output changed: %r" % rt.stdout[:200])
# both human reports side by side
rtm = run(["check", "--time-passes", "--mem-report", HELLO])
if b"time: typeck" not in rtm.stdout or b"mem: typeck" not in rtm.stdout:
    fail("--time-passes with --mem-report must print both reports: %r" % rtm.stdout[:300])

# --- 7. usage: the flag takes no argument ----------------------------------------------------------------------

ru = run(["check", "--mem-report=1", HELLO], expect_rc=2)
if b"--mem-report" not in ru.stderr:
    fail("usage error must name the option: %r" % ru.stderr[:200])

# --- 8. without the flag nothing is printed ----------------------------------------------------------------------

rn = run(["check", HELLO])
if rn.stdout != b"" or rn.stderr != b"":
    fail("check without the flag must print nothing: %r %r" % (rn.stdout[:100], rn.stderr[:100]))

print("mem-report checks passed")
