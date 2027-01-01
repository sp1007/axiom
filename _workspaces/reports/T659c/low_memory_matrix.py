#!/usr/bin/env python3
"""A three-module project (heap, drop, statics, generics, traits), built normally and with `--low-memory`.

Usage, from the repository root: python _workspaces/reports/T659c/low_memory_matrix.py <axiomc> <work dir> [targets]
Variants: plain; tls (a `@thread_local` static used from other modules); no_mangle (an `extern "C"` definition called
from another module). Every build must give the same output and exit code. Linux programs run through WSL on Windows."""
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WANT = (42, "d1 d2 1241|121|51|3|1005|107|13|1001|")
compiler, work = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
targets = sys.argv[3:] or (["windows", "linux"] if os.name == "nt" else ["linux"])
base = {n: open(os.path.join(HERE, "src", n + ".ax"), encoding="utf-8").read() for n in ("shape", "other", "main")}
bad = 0
for variant in ("plain", "tls", "no_mangle"):
    text = dict(base)
    if variant != "tls":
        text["shape"] = text["shape"].replace("@thread_local pub static", "pub static")
    if variant != "no_mangle":
        text["other"] = text["other"].replace('@no_mangle pub extern "C" fn', "pub fn")
    d = os.path.join(work, variant)
    os.makedirs(os.path.join(d, "src"), exist_ok=True)
    with open(os.path.join(HERE, "axiom.toml")) as f, open(os.path.join(d, "axiom.toml"), "w") as g:
        g.write(f.read())
    for n, s in text.items():
        with open(os.path.join(d, "src", n + ".ax"), "w", encoding="utf-8", newline="\n") as f:
            f.write(s)
    for target in targets:
        for opt in ("-O0", "-O1"):
            for lm in ([], ["--low-memory"]):
                out = os.path.join(d, "prog.exe")
                if os.path.exists(out):
                    os.remove(out)
                r = subprocess.run([compiler, "build", opt, *lm, "--target", "x86_64-" + target, "--std-root", os.path.abspath("std"),
                                    os.path.join(d, "src", "main.ax"), "-o", out], capture_output=True, text=True)
                if r.returncode:
                    got = "BUILD " + (re.findall(r"error.*", r.stdout + r.stderr) or ["?"])[0][:160]
                else:
                    wsl = os.name == "nt" and target == "linux"
                    q = subprocess.run(["wsl.exe", "--cd", d, "-e", "./prog.exe"] if wsl else [out], capture_output=True, text=True)
                    got = (q.returncode, q.stdout.replace("\n", "|"))
                if got != WANT:
                    bad += 1
                    print("WRONG", variant, target, opt, *lm, got)
print("%d wrong" % bad)
sys.exit(bad != 0)
