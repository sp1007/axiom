"""T799b QA: seams of the project-arena release the impl test does not combine.

usage: check_std_index_release_qa.py <compiler> <repo root> <tmp dir>

1. `--low-memory` and `--dep-file` together (both keep disk paths/texts across the release),
   with the released arena poisoned: output byte-identical to a plain build, and every dep-file
   hash equals the sha256 of the file on disk (std and user files alike).
2. A late (typeck) diagnostic after the release still renders the user source line and the
   std warning location exactly.
"""

import hashlib
import os
import subprocess
import sys

COMPILER = sys.argv[1]
ROOT = sys.argv[2]
TMP = sys.argv[3]
JSON_FMT = os.path.join(ROOT, "examples", "json_fmt", "main.ax")


def fail(msg):
    sys.stderr.write("FAIL: %s\n" % msg)
    sys.exit(1)


def run(args, poison=False, expect=0):
    env = dict(os.environ)
    env.pop("AXIOM_DEBUG_POISON_ARENA", None)
    if poison:
        env["AXIOM_DEBUG_POISON_ARENA"] = "1"
    r = subprocess.run([COMPILER] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    if r.returncode != expect:
        fail("`%s` exited %d, expected %d; stderr=%r"
             % (" ".join(args), r.returncode, expect, r.stderr[:600]))
    return r


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    os.makedirs(TMP, exist_ok=True)

    plain = os.path.join(TMP, "plain.exe")
    run(["build", "-O1", "-o", plain, JSON_FMT])

    dep = os.path.join(TMP, "combined.dep")
    combined = os.path.join(TMP, "combined.exe")
    run(["build", "-O1", "--low-memory", "--dep-file", dep, "-o", combined, JSON_FMT],
        poison=True)
    if sha(plain) != sha(combined):
        fail("low-memory+dep-file+poison output differs from plain build")

    checked = 0
    with open(dep) as f:
        for ln in f.read().splitlines():
            parts = ln.split(" ")
            if len(parts) != 2 or parts[1] in ("-", "dir"):
                continue
            path = os.path.normpath(parts[0])
            if not os.path.isfile(path):
                fail("dep file lists missing file %r" % parts[0])
            if sha(path) != parts[1]:
                fail("dep hash mismatch for %s" % path)
            checked += 1
    if checked < 10:
        fail("only %d dep hashes checked" % checked)
    print("combined low-memory+dep-file+poison: byte-identical, %d dep hashes verified" % checked)

    bad = os.path.join(TMP, "late_diag.ax")
    with open(bad, "w") as f:
        f.write('use std.fs\n\nfn main() -> i32 {\n    let x: i32 = "not a number";\n    x\n}\n')
    r = run(["check", bad], poison=True, expect=1)
    err = r.stderr.decode("utf-8", "replace") + r.stdout.decode("utf-8", "replace")
    for needle in ("AX_TYPE_MISMATCH", 'let x: i32 = "not a number";', "<std>/path/path.ax:65:18"):
        if needle not in err:
            fail("late diagnostic missing %r in %r" % (needle, err[:600]))
    print("late diagnostic after release: intact")
    print("std-index-release-qa checks passed")


if __name__ == "__main__":
    main()
