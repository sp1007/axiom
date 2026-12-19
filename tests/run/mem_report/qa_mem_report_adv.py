"""T778 QA adversarial checks of `--mem-report`: seams the engineer's checker does not cover.

usage: qa_mem_report_adv.py <compiler> <fixtures dir> <tmp dir>
"""

import os
import re
import subprocess
import sys

COMPILER, FIX, TMP = sys.argv[1], sys.argv[2], sys.argv[3]
EXIT3 = os.path.join(FIX, "exit3.ax")
HELLO = os.path.join(FIX, "hello.ax")
os.makedirs(TMP, exist_ok=True)
MEM = re.compile(rb"^mem: [a-z_.]+ arenas=\d+ ", re.M)


def fail(msg):
    sys.stderr.write("FAIL: %s\n" % msg)
    sys.exit(1)


def run(args):
    return subprocess.run([COMPILER] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE)


# 1. `run` propagates the program's exit code; program output comes first, then the mem lines, ending with `total`.
r = run(["run", "--mem-report", EXIT3])
if r.returncode != 3:
    fail("run --mem-report exit code %d, expected 3 (stderr=%r)" % (r.returncode, r.stderr[:300]))
if not r.stdout.startswith(b"abc\n"):
    fail("program output must precede the mem lines: %r" % r.stdout[:80])
lines = [l for l in r.stdout.split(b"\n")[1:] if l]
if not lines or not lines[-1].startswith(b"mem: total "):
    fail("report must end with `mem: total`: %r" % lines[-1:])
if not all(MEM.match(l) for l in lines):
    fail("non-mem line after program output")
plain = run(["run", EXIT3])
if plain.returncode != 3 or plain.stdout != b"abc\n":
    fail("run without the flag changed: rc=%d out=%r" % (plain.returncode, plain.stdout))

# 2. `--emit=obj` bytes are identical with and without the flag.
o1, o2 = os.path.join(TMP, "a.obj"), os.path.join(TMP, "b.obj")
for p, extra in ((o1, []), (o2, ["--mem-report"])):
    r = run(["build", "--emit=obj"] + extra + ["-o", p, EXIT3])
    if r.returncode != 0:
        fail("build --emit=obj %s failed rc=%d %r" % (extra, r.returncode, r.stderr[:300]))
if open(o1, "rb").read() != open(o2, "rb").read():
    fail("--emit=obj output differs with --mem-report")

# 3. Repeating the flag is accepted and reports exactly once (one `total` line).
r = run(["check", "--mem-report", "--mem-report", HELLO])
if r.returncode != 0 or r.stdout.count(b"mem: total ") != 1:
    fail("repeated flag: rc=%d totals=%d" % (r.returncode, r.stdout.count(b"mem: total ")))

# 4. The memory counters grow with the program: exit3 (print + literal) has more arena bytes at `own` than at `hir`.
def arenas(out, name):
    m = re.search(rb"^mem: %s arenas=(\d+) " % name, out, re.M)
    if not m:
        fail("no `%s` line" % name)
    return int(m.group(1))

r = run(["check", "--mem-report", EXIT3])
if not (arenas(r.stdout, b"own") > arenas(r.stdout, b"hir") > arenas(r.stdout, b"parse") > arenas(r.stdout, b"source")):
    fail("arena bytes not strictly growing source < parse < hir < own")

# 5. Missing input: exit 1, diagnostic on stderr, stdout still only mem lines.
r = run(["check", "--mem-report", os.path.join(TMP, "no_such_file.ax")])
if r.returncode != 1 or b"AX_IO_FILE_NOT_FOUND" not in (r.stdout + r.stderr):
    fail("missing input: rc=%d" % r.returncode)
if any(l and not MEM.match(l) for l in r.stdout.split(b"\n")):
    fail("stdout of a failed check holds a non-mem line: %r" % r.stdout[:200])

sys.stdout.buffer.write(b"qa mem-report adversarial checks passed\n")
