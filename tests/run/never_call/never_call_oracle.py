#!/usr/bin/env python3
"""T599v: a `-> never` callee that returns after all traps instead of falling through.

`abs` from the C library is declared `-> never`; it returns. At -O0, -O1 and -O2 the program must
die with an illegal instruction (`ud2`: SIGILL on Linux, STATUS_ILLEGAL_INSTRUCTION on Windows)
and must not print the marker of the function that follows. An `objdump` check on the object form
asserts the function that ends in the `never` call contains `ud2` after the call and no `ret`
that the returning callee could reach by falling through.

Python 3 standard library only. A missing `objdump` is a FAIL.
"""

import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


class OracleError(Exception):
    pass


def find_objdump():
    path_env = os.environ.get("PATH", "")
    msys_bin = r"C:\msys64\ucrt64\bin"
    if os.path.isdir(msys_bin) and msys_bin not in path_env:
        path_env = msys_bin + os.pathsep + path_env
    for name in ("objdump", "objdump.exe"):
        found = shutil.which(name, path=path_env)
        if found:
            return found
    raise OracleError("mandatory external tool not found in PATH: objdump")


def run(cmd, expect_rc=0):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=240)
    out = r.stdout.decode("utf-8", "replace")
    err = r.stderr.decode("utf-8", "replace")
    if expect_rc is not None and r.returncode != expect_rc:
        raise OracleError(
            "command %s: rc=%d (expected %d)\nstdout: %s\nstderr: %s"
            % (cmd, r.returncode, expect_rc, out[:800], err[:800])
        )
    return r.returncode, out, err


def expect(cond, msg):
    if not cond:
        raise OracleError(msg)


def check_run(compiler, std_args, tmp, here):
    src = here / "never_call.ax.in"
    for opt in ("-O0", "-O1", "-O2"):
        exe = tmp / ("never_call" + opt)
        # Windows links `abs` from msvcrt; a static Linux image cannot, so link libc dynamically.
        link_args = [] if os.name == "nt" else ["--pie", "-lc"]
        run([compiler, "build"] + std_args + link_args + [opt, "-o", str(exe), str(src)])
        rc, out, err = run([str(exe)], expect_rc=None)
        expect(
            "FELL-THROUGH" not in out,
            "%s: fell through into the next function, stdout %r" % (opt, out),
        )
        # Linux: killed by SIGILL (4). Windows: STATUS_ILLEGAL_INSTRUCTION 0xC000001D (Python gives it unsigned).
        expect(
            rc == -4 or (rc & 0xFFFFFFFF) == 0xC000001D,
            "%s: exit %d, expected an illegal instruction (stdout %r, stderr %r)"
            % (opt, rc, out, err[:300]),
        )


def check_objdump(compiler, std_args, tmp, objdump, here):
    src = here / "never_call.ax.in"
    for target in ("x86_64-windows", "x86_64-linux"):
        for opt in ("-O0", "-O1", "-O2"):
            obj = tmp / ("never_call_%s%s.obj" % (target, opt))
            run(
                [compiler, "build"]
                + std_args
                + ["--target", target, opt, "--emit", "obj", "-o", str(obj), str(src)]
            )
            _rc, out, _err = run([objdump, "-dr", "-M", "intel", str(obj)])
            funcs = {}
            cur = None
            for line in out.splitlines():
                m = re.match(r"^[0-9a-f]+ <([^>]+)>:$", line)
                if m:
                    cur = m.group(1)
                    funcs[cur] = []
                    continue
                if cur is not None:
                    funcs[cur].append(line)
            caller = None
            for name, lines in funcs.items():
                if name == "caller" or name.endswith("$caller") or name.endswith("caller"):
                    caller = lines
            expect(caller is not None, "%s %s: no caller function in objdump" % (target, opt))
            text = "\n".join(caller)
            expect(
                "ud2" in text,
                "%s %s: caller has no ud2 after the never call:\n%s" % (target, opt, text),
            )
            # No return the returning callee could reach: the only way out is the trap.
            expect(
                not re.search(r"\bret\b", text),
                "%s %s: caller still contains a ret:\n%s" % (target, opt, text),
            )


def main(argv):
    if len(argv) < 4:
        print("usage: never_call_oracle.py <compiler> <tmp> <root>", file=sys.stderr)
        return 2
    compiler = str(Path(argv[1]).resolve())
    tmp_root = Path(argv[2])
    root = Path(argv[3]).resolve()
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="never-call-", dir=str(tmp_root)))
    here = Path(__file__).resolve().parent
    objdump = find_objdump()
    std_args = []
    std_dir = root / "std"
    if std_dir.is_dir():
        std_args = ["--std-root", str(std_dir)]
    try:
        check_run(compiler, std_args, tmp, here)
        check_objdump(compiler, std_args, tmp, objdump, here)
    except OracleError as e:
        print("NEVER-CALL FAIL: %s" % e)
        return 1
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)
    print("NEVER-CALL ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
