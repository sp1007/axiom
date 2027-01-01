#!/usr/bin/env python3
"""T558y: a package with more than 65536 symbols accepts closures that refill
two members of one variable (and one-member closures over the same members).

The generator emits 70000 top-level constants before `main`, so the owner
variable's symbol is past 65536: the old flag identity packed the owner into
the low 16 bits of the flag symbol and refused several places of such a
variable, so the same program compiled in a small package and stopped
compiling in a big one.
"""
import subprocess
import sys
from pathlib import Path

NCONST = 70000
PROGRAM_TAIL = """
use std.core.panics.panic
struct R { x: i32 }
impl Drop for R { fn drop(self: mut_view<R>) { print("d"); print_int(self.x as i64); print(" "); } }
fn step(r: R, at: i32) -> R { if r.x == at { panic("boom"); }; R { x: r.x + 1 } }
struct H { v: R, other: R }
fn main() -> i32 { let mut h = H { v: R { x: 1 }, other: R { x: 20 } }
 { let mut a = || -> i32 { h.v = step(h.v, 99); 0 }; a(); }
 { let mut b = || -> i32 { h.other = step(h.other, 99); 0 }; b(); }
 { let mut c = || -> i32 { h.v = step(h.v, 99); h.other = step(h.other, 99); 0 }; c(); c(); }
 0 }
"""
# Hand model for PROGRAM_TAIL: a drops d1 (v=2), b drops d20 (other=21),
# c drops d2 (v=3) and d21 (other=22), c again drops d3 (v=4) and d22
# (other=23), main drops h: d4 d23. Calling c twice is what the old
# owner>=65536 refusal broke: a refused refill leaves a once-only capture.
EXPECTED = "d1 d20 d2 d21 d3 d22 d4 d23 "


def generate(path):
    with open(path, "w") as f:
        for i in range(NCONST):
            f.write("const C%d: i32 = %d;\n" % (i, i))
        f.write(PROGRAM_TAIL)


def run(cmd, timeout=1500):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def main(argv):
    compiler, tmp = argv[1], Path(argv[3])
    tmp.mkdir(parents=True, exist_ok=True)
    src = tmp / "big_symbols.ax"
    generate(src)
    r = run([compiler, "run", "--interp", "--panic", "unwind", str(src)])
    if r.returncode != 0 or r.stdout != EXPECTED:
        print("BIG-SYMBOLS-FAIL interp rc=%d stdout=%r expected=%r stderr=%s"
              % (r.returncode, r.stdout[:200], EXPECTED, r.stderr[:400]))
        return 1
    # Probe native --panic unwind support on a tiny program first: building
    # the big program natively only to learn it is unsupported wastes minutes.
    probe_src = tmp / "probe.ax"
    probe_src.write_text("fn main() -> i32 { 0 }\n")
    probe = run([compiler, "build", "--panic", "unwind", "-o",
                 str(tmp / "probe"), str(probe_src)], timeout=300)
    native = "skipped-unwind-unsupported"
    for opt in (("-O0", "-O1") if probe.returncode == 0 else ()):
        exe = tmp / ("big_symbols_" + opt[1:])
        b = run([compiler, "build", "--panic", "unwind", opt,
                 "-o", str(exe), str(src)])
        if b.returncode != 0:
            if native == "ran":
                print("BIG-SYMBOLS-FAIL %s build rc=%d stderr=%s"
                      % (opt, b.returncode, b.stderr[:400]))
                return 1
            break
        native = "ran"
        r = run([str(exe)])
        if r.returncode != 0 or r.stdout != EXPECTED:
            print("BIG-SYMBOLS-FAIL %s rc=%d stdout=%r expected=%r stderr=%s"
                  % (opt, r.returncode, r.stdout[:200], EXPECTED,
                     r.stderr[:400]))
            return 1
    print("BIG-SYMBOLS-OK consts=%d interp=ok native=%s" % (NCONST, native))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
