#!/usr/bin/env python3
"""E16.9 (T652): `--interp` against native Linux (SPEC-80 AXS-ELFS-033, -042..-047, -055).

Each program in `programs/` runs three ways with the same arguments, environment and an
empty working directory: under the MIR interpreter (`axiomc run --interp`), and as a static
`x86_64-linux` ELF at -O0 and -O1.  Exit code and stdout bytes must be identical in all
three and equal to the expected value written here from the program's meaning, so a native
leg that computes nothing (or an interpreter that diverges) fails.  The panic case pins
exit 101 and stdout exactly and requires the message on stderr.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import GREETING, Suite  # noqa: E402

# name, args, env, exit, stdout, stderr-contains (or None), file left behind (relpath, bytes) or None
CASES = [
    ("hello_utf8", [], {}, 7,
     (GREETING + "\nđường về quê hương 12345\n").encode("utf-8"), None, None),
    ("numeric", [], {}, 42, b"NUMERIC 325565 82\nnumeric done\n", None, None),
    ("args_env", ["một", "a b", "--flag=x"], {"AX_E16_9_ENV": "giá trị"}, 33,
     "một\na b\n--flag=x\ngiá trị\n".encode("utf-8"), None, None),
    ("args_env", [], {}, 33, b"<unset>\n", None, None),
    ("files_heap", [], {}, 0,
     (GREETING + "\nfiles heap done\n").encode("utf-8"), None,
     ("out/thư mục/tệp.txt", (GREETING + "\n").encode("utf-8"))),
    ("threads", [], {}, 0, b"THREADS 499500\nthreads done\n", None, None),
    ("panic_case", [], {}, 101, b"before panic\n",
     "lỗi có chủ ý e16-9".encode("utf-8"), None),
]


def main():
    suite = Suite(sys.argv, "interp_native")
    built = {}
    for idx, (name, args, env, code, stdout, stderr_has, leftover) in enumerate(CASES):
        src = suite.copy_program(name)
        for level in ("-O0", "-O1"):
            if (name, level) not in built:
                built[(name, level)] = suite.build_ok([src], "%s%s" % (name, level[1:]), [level])
        # Interpreter leg, in its own empty directory.
        interp_dir = os.path.join(suite.tmp, "case%d_interp" % idx)
        os.makedirs(interp_dir, exist_ok=True)
        full_env = dict(os.environ)
        full_env.pop("AX_E16_9_ENV", None)
        full_env.update(env)
        cmd = [suite.compiler, "run", "--interp", suite.std_arg(), src]
        if args:
            cmd += ["--"] + args
        r = suite.run(cmd, cwd=interp_dir, env=full_env, timeout=300)
        suite.runs += 1
        suite.expect_run("%s interp" % name, r, code, stdout, stderr_has)
        interp_obs = (r.returncode, r.stdout)
        if leftover is not None:
            path = os.path.join(interp_dir, leftover[0])
            suite.check(os.path.isfile(path) and open(path, "rb").read() == leftover[1],
                        "%s interp: leftover file %s missing or wrong" % (name, leftover[0]))
        # Native Linux legs.
        for level in ("-O0", "-O1"):
            native_dir = os.path.join(suite.tmp, "case%d_native%s" % (idx, level[1:]))
            os.makedirs(native_dir, exist_ok=True)
            r = suite.execute_linux(built[(name, level)], args,
                                    env=env if env else {"AX_E16_9_ENV": None},
                                    cwd=native_dir, timeout=120)
            suite.expect_run("%s native %s" % (name, level), r, code, stdout, stderr_has)
            suite.check((r.returncode, r.stdout) == interp_obs,
                        "%s native %s disagrees with interp: %r vs %r"
                        % (name, level, (r.returncode, r.stdout), interp_obs))
            if leftover is not None:
                path = os.path.join(native_dir, leftover[0])
                suite.check(os.path.isfile(path) and open(path, "rb").read() == leftover[1],
                            "%s native %s: leftover file %s missing or wrong"
                            % (name, level, leftover[0]))
    suite.done()


if __name__ == "__main__":
    main()
