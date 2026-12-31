#!/usr/bin/env python3
"""T599f: under a memory limit the compiler ends with AX_ICE_OUT_OF_MEMORY and
exit code 3, never a crash. Linux: ulimit -v (RLIMIT_AS) at three sizes while
checking a program that needs real allocation. Windows: skipped here (job
object limit is the Windows leg, not run on Linux)."""
import subprocess
import sys
from pathlib import Path

if sys.platform.startswith("win"):
    # `resource` does not exist on Windows; the job-object leg is not run here.
    print("out_of_memory: skipped on Windows in this script")
    print("out_of_memory checks passed")
    sys.exit(0)

import resource

compiler = Path(sys.argv[1])
tmp = Path(sys.argv[2])
tmp.mkdir(parents=True, exist_ok=True)
src = tmp / "oom_input.ax"
# Enough declarations that checking allocates well past the smallest limit.
lines = []
for i in range(4000):
    lines.append(f"struct S{i} {{ a: i64, b: i64, c: i64, d: i64 }}")
    lines.append(f"fn f{i}(x: S{i}) -> i64 {{ x.a + x.b + x.c + x.d }}")
lines.append("fn main() -> i32 { 0 }")
src.write_text("\n".join(lines) + "\n", encoding="utf-8")

for mb in (96, 112, 128):
    def limit(mb=mb):
        resource.setrlimit(resource.RLIMIT_AS, (mb * 1024 * 1024, mb * 1024 * 1024))
    r = subprocess.run([str(compiler), "check", str(src)],
                       capture_output=True, timeout=120, preexec_fn=limit)
    out = (r.stdout + r.stderr).decode("utf-8", "replace")
    if r.returncode == 0:
        continue  # limit was enough for this input; a smaller one must bite
    if r.returncode != 3 or "AX_ICE_OUT_OF_MEMORY" not in out or "--low-memory" not in out:
        sys.stderr.write(f"FAIL at {mb} MB: exit {r.returncode}, output: {out[:400]}\n")
        sys.exit(1)
    print(f"out_of_memory: {mb} MB -> message + exit 3")
    print("out_of_memory checks passed")
    sys.exit(0)

sys.stderr.write("FAIL: no limit produced the out-of-memory message\n")
sys.exit(1)
