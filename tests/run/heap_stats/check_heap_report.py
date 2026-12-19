"""T779 (ADR-0064 D1/D5, SPEC-76 AXS-MEM-001): the deterministic `heap_live` / `heap_peak` fields of `--mem-report`.

usage: check_heap_report.py <compiler> <input .ax> <tmp dir>

Every check compares exact numbers: the same input gives byte-identical heap fields on three runs, the peak never decreases
along the stages, `heap_peak >= heap_live >= arenas`, the JSON `peak_mem` equals `heap_peak_bytes`, which equals the text report's
last heap_peak within 1 % (the extra `--json` argument strings are heap too), and a larger input has a larger peak (the counter observes the program).
"""

import json
import os
import re
import subprocess
import sys

COMPILER, SRC, TMP = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(TMP, exist_ok=True)
LINE = re.compile(r"^mem: (?P<name>[a-z_.]+) arenas=(?P<arenas>\d+) .* heap_live=(?P<live>\d+) heap_peak=(?P<peak>\d+) ws_peak=")


def fail(msg):
    sys.stderr.write("FAIL: %s\n" % msg)
    sys.exit(1)


def run(args):
    r = subprocess.run([COMPILER] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if r.returncode != 0:
        fail("`%s` exited %d: %r" % (" ".join(args), r.returncode, r.stderr[:400]))
    return r.stdout.decode("utf-8")


def rows_of(out):
    rows = []
    for ln in out.split("\n"):
        if not ln:
            continue
        m = LINE.match(ln)
        if not m:
            fail("not a mem line with heap fields: %r" % ln)
        rows.append((m.group("name"), int(m.group("arenas")), int(m.group("live")), int(m.group("peak"))))
    return rows


# 1. three runs, identical heap fields on every line
runs = [rows_of(run(["check", "--mem-report", SRC])) for _ in range(3)]
if runs[0] != runs[1] or runs[0] != runs[2]:
    fail("the (arenas, heap_live, heap_peak) columns differ between runs:\n%r\n%r\n%r" % (runs[0], runs[1], runs[2]))
rows = runs[0]
if not rows or rows[-1][0] != "total":
    fail("the last line must be `total`: %r" % rows[-1:])

# 2. arithmetic relations
prev_peak = 0
for name, arenas, live, peak in rows:
    if peak <= 0:
        fail("%s: heap_peak must be > 0 (is `heap_stats` lowered natively?)" % name)
    if peak < live:
        fail("%s: heap_peak %d < heap_live %d" % (name, peak, live))
    if live < arenas:
        fail("%s: heap_live %d < arenas %d (every arena chunk is a heap allocation)" % (name, live, arenas))
    if not name.startswith("build.") and peak < prev_peak:
        fail("%s: heap_peak decreased (%d < %d)" % (name, peak, prev_peak))
    if not name.startswith("build."):
        prev_peak = peak

# 3. build: three runs identical too, and the JSON documents agree with the text report
exe = os.path.join(TMP, "h.exe")
b = [rows_of(run(["build", "--mem-report", "-o", exe, SRC])) for _ in range(3)]
if b[0] != b[1] or b[0] != b[2]:
    fail("build heap fields differ between runs")
total_peak = b[0][-1][3]
for flags in (["--mem-report", "--json"], ["--time-passes", "--json"]):
    d = json.loads(run(["build"] + flags + ["-o", exe, SRC]))
    if d["peak_mem"] != d["heap_peak_bytes"]:
        fail("%r: peak_mem %d != heap_peak_bytes %d" % (flags, d["peak_mem"], d["heap_peak_bytes"]))
    # `--json` / `--time-passes` are extra argument strings on the heap, so the JSON peak is compared with the text peak at 1 %.
    if abs(d["heap_peak_bytes"] - total_peak) * 100 > total_peak:
        fail("%r: JSON heap_peak_bytes %d != text total heap_peak %d (1 %% tolerance)" % (flags, d["heap_peak_bytes"], total_peak))
    d2 = json.loads(run(["build"] + flags + ["-o", exe, SRC]))
    if d2["heap_peak_bytes"] != d["heap_peak_bytes"] or d2["peak_mem"] != d["peak_mem"]:
        fail("%r: JSON heap peak differs between two runs: %d vs %d" % (flags, d["heap_peak_bytes"], d2["heap_peak_bytes"]))
    for s in d["stages"]:
        for key in ("heap_live_bytes", "heap_peak_bytes"):
            if not isinstance(s.get(key), int) or s[key] <= 0:
                fail("%r: stage %s field %s: %r" % (flags, s["name"], key, s.get(key)))

# 4. a larger input has a larger peak
big = os.path.join(TMP, "big.ax")
with open(big, "w", encoding="utf-8", newline="\n") as f:
    f.write("fn main() -> i32 {\n    let mut s: i64 = 0;\n")
    for i in range(400):
        f.write("    s = s + %d;\n" % i)
    f.write("    0\n}\n")
small_peak = rows_of(run(["check", "--mem-report", SRC]))[-1][3]
big_peak = rows_of(run(["check", "--mem-report", big]))[-1][3]
if big_peak <= small_peak:
    fail("a 400-statement program must have a larger heap peak than the small input (%d vs %d)" % (big_peak, small_peak))

print("heap-report checks passed")
