"""Which compiler sources are in the compiler? usage: python measure.py <bundle of axiomc .ax>

Works by function names, so it is an estimate: a file counts as present when more than half of its
functions have a namesake in the bundle. Files with fewer than three functions are left out."""
import collections
import re
import subprocess
import sys

bundle = open(sys.argv[1], encoding="utf8", errors="replace").read()
present = set(re.findall(r"\bfn (\w+)", bundle))
rows = collections.defaultdict(lambda: [0, 0])
files = subprocess.run(["git", "ls-files", "compiler/*.ax"], capture_output=True, text=True, check=True).stdout.split()
for name in files:
    text = open(name, encoding="utf8").read()
    fns = set(re.findall(r"(?m)^(?:pub )?(?:unsafe )?fn (\w+)", text))
    if len(fns) < 3:
        continue
    parts = name.split("/")
    deep = parts[1] in ("opt", "driver", "target", "build") and len(parts) > 3
    key = "/".join(parts[:3] if deep else parts[:2])
    lines = text.count("\n")
    rows[key][0] += lines
    if len(fns & present) * 2 <= len(fns):
        rows[key][1] += lines
print("total", sum(r[0] for r in rows.values()), "not in the compiler", sum(r[1] for r in rows.values()))
for key, (lines, out) in sorted(rows.items(), key=lambda r: -r[1][1]):
    if out:
        print(f"{key:34} {lines:7} lines, not in the compiler {out:7}")
