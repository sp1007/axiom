#!/usr/bin/env python3
"""T659d: a `@thread_local` static used from other modules, and relative entry paths.

Usage (from the repository root, as the `cmd:` manifest of this directory does):
    python tests/driver/tls_cross_module/check_tls_cross_module.py <tmp dir> <compiler>

A three-module project: `a` defines `@thread_local pub static mut TL`, `b` writes it through
`use a.TL`, `main` writes it directly and spawns a thread that writes its own copy. The program
must print `12 99 12` (main thread sees its increment, the spawned thread starts from the
initializer and sets 99, the main thread is unaffected).

Both targets are built at -O0 and -O1. The host target also runs; on a Windows host the Linux
program runs through WSL when available, on a Linux host the Windows program is build-only
(the link that used to fail with `AX_LINK_UNDEFINED_SYMBOL '.Lconst_<id>_TL'` is the check).

The entry point is also given as `src/main.ax` from the project folder and as `main.ax` from
inside `src`, which must resolve the project's other modules on both hosts.
"""

import os
import subprocess
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
STD = os.path.join(ROOT, "std")
WANT = "12 99 12\n"

FILES = {
    "axiom.toml": '[package]\nname = "tlsx"\n',
    "src/a.ax": "@thread_local pub static mut TL: i64 = 11\n"
                "pub fn get() -> i64 { unsafe { TL } }\n",
    "src/b.ax": "use a.TL\n"
                "pub fn bump() { unsafe { TL = TL + 1 } }\n"
                "pub fn set99() { unsafe { TL = 99 } }\n",
    "src/main.ax": "use a.TL\n"
                   "use a.get\n"
                   "use b.bump\n"
                   "use b.set99\n"
                   "use std.thread.spawn\n"
                   "use std.core.result.Result\n"
                   "fn main() -> i32 {\n"
                   "    bump();\n"
                   "    print_int(get());\n"
                   "    print(\" \");\n"
                   "    let th = spawn(|| -> i64 { set99(); get() });\n"
                   "    let r = th.join();\n"
                   "    let joined = match r { Result.Ok(v) => v, Result.Err(_e) => -1i64 };\n"
                   "    print_int(joined);\n"
                   "    print(\" \");\n"
                   "    print_int(get());\n"
                   "    print(\"\\n\");\n"
                   "    0\n"
                   "}\n",
}

failures = []


def fail(msg):
    failures.append(msg)
    print("FAIL: " + msg)


def run(cmd, cwd):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)


def build(compiler, cwd, entry, target, opt, out):
    if os.path.exists(out):
        os.remove(out)
    r = run([compiler, "build", opt, "--target", "x86_64-" + target,
             "--std-root", STD, entry, "-o", out], cwd)
    if r.returncode != 0:
        fail("build %s %s entry=%s cwd=%s rc=%d: %s" % (
            target, opt, entry, cwd, r.returncode, (r.stdout + r.stderr)[:400]))
        return False
    return True


def run_prog(prog, target, cwd, label):
    if os.name == "nt" and target == "linux":
        r = run(["wsl.exe", "--cd", cwd, "-e", "./" + os.path.basename(prog)], cwd)
    else:
        r = run([prog], cwd)
    if r.returncode != 0 or r.stdout != WANT:
        fail("run %s rc=%d stdout=%r stderr=%s" % (label, r.returncode, r.stdout, r.stderr[:200]))


def main():
    tmp = os.path.abspath(sys.argv[1])
    compiler = os.path.abspath(sys.argv[2])
    proj = os.path.join(tmp, "proj")
    for rel, text in FILES.items():
        path = os.path.join(proj, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
    entry_abs = os.path.join(proj, "src", "main.ax")
    host = "windows" if os.name == "nt" else "linux"
    for target in ("windows", "linux"):
        for opt in ("-O0", "-O1"):
            out = os.path.join(proj, "prog_%s_%s.exe" % (target, opt[1:]))
            if build(compiler, proj, entry_abs, target, opt, out):
                if target == host or os.name == "nt":
                    run_prog(out, target, proj, "%s %s" % (target, opt))
    # Relative entry paths, host target, run the result.
    out = os.path.join(proj, "prog_rel.exe")
    if build(compiler, proj, "src/main.ax", host, "-O0", out):
        run_prog(out, host, proj, "src/main.ax from project folder")
    if build(compiler, os.path.join(proj, "src"), "main.ax", host, "-O0", out):
        run_prog(out, host, proj, "main.ax from inside src")
    if failures:
        print("tls-cross-module: %d failure(s)" % len(failures))
        return 1
    print("tls-cross-module: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
