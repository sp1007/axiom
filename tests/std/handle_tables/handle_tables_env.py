"""T651p: AX_FT and AX_DT set by the user do not change what `handle_tables.ax` does.

Usage: handle_tables_env.py <compiler> <work directory>
"""

import os
import subprocess
import sys

VALUES = [None, "x", "not a table", "1000", "7a5100000040", "000000000014f000"]


def main():
    compiler, work = sys.argv[1], os.path.abspath(sys.argv[2])
    here = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(here, "handle_tables.ax")
    with open(source, encoding="utf-8") as f:
        line = next(line for line in f if line.startswith("// stdout: "))
    expected = line[len("// stdout: "):].rstrip("\n").replace("\\n", "\n").encode("utf-8")

    failed = 0
    for level in ("-O0", "-O1"):
        exe = os.path.join(work, "handle_tables" + level + ".exe")
        build = subprocess.run([compiler, "build", source, level, "-o", exe], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if build.returncode != 0:
            sys.stdout.write(build.stdout.decode("utf-8", "replace") + build.stderr.decode("utf-8", "replace"))
            return 1
        for value in VALUES:
            env = dict(os.environ)
            for name in ("AX_FT", "AX_DT"):
                env.pop(name, None)
                if value is not None:
                    env[name] = value
            run = subprocess.run([exe], cwd=work, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
            if run.returncode != 0 or run.stdout != expected:
                print("%s AX_FT=AX_DT=%r: exit %d, stdout %r" % (level, value, run.returncode, run.stdout))
                failed += 1
    if failed:
        return 1
    print("environment does not steer the tables")
    return 0


if __name__ == "__main__":
    sys.exit(main())
