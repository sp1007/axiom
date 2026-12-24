#!/usr/bin/env python3
"""T799h QA: ownership states carried over drop, call and assert edges.

Every expected list of codes is written by hand.
"""
import argparse
import os
import re
import subprocess
import sys

UAM = "AX_VERIFY_USE_AFTER_MOVE"
MISSING = "AX_VERIFY_MISSING_DROP"
DOUBLE = "AX_VERIFY_DOUBLE_DROP"


def body(n, blocks):
    lines = ["mir_body {", "    let mut _0: type#1;"]
    lines += ["    let mut _%d: type#%d;" % (j, 4 if j == 1 else 10) for j in range(1, n)]
    for i, block in enumerate(blocks):
        lines += ["    bb%d: {" % i] + ["        " + s for s in block] + ["    }"]
    return "\n".join(lines + ["}"]) + "\n"


def cases(n, k):
    """_1 is a bool, k the only local that can be wrong, the rest is dropped on every path."""
    own = list(range(2, n))
    init = ["_0 = const 0;", "_1 = const true;"] + ["_%d = const 0;" % j for j in own]
    rest = ["drop(_%d);" % j for j in own if j != k]
    end = rest + ["return;"]
    use, drop = "_0 = move _%d;" % k, "drop(_%d);" % k
    edges = "-> [return: bb1, unwind: bb2];"
    leave = {
        "drop": init + ["drop(_%d) %s" % (k, edges)],
        "call": init + ["_0 = const 1(move _%d) %s" % (k, edges)],
        "assert": init + [use, 'assert(copy _1 == true, "x") ' + edges],
    }
    for kind, first in leave.items():
        yield kind + "_ok", [first, end, end], []
        yield kind + "_return_use", [first, [use] + end, end], [UAM]
        yield kind + "_unwind_use", [first, end, [use] + end], [UAM]
        yield kind + "_return_drop", [first, [drop] + end, end], [DOUBLE]
        yield kind + "_unwind_drop", [first, end, [drop] + end], [DOUBLE]
    keep = init + ['assert(copy _1 == true, "x") ' + edges]
    yield "assert_return_leak", [keep, end, [drop] + end], [MISSING]
    yield "assert_unwind_leak", [keep, [drop] + end, end], [MISSING]
    # a block that is its own successor through an unwind edge: the state reaches it on the second round only
    yield "self_unwind", [init + ["goto -> bb1;"], ["drop(_%d) -> [return: bb2, unwind: bb1];" % k], end], [DOUBLE]
    # errors in three blocks, bb2 visited first; the .mir diagnostics have no span, so `check` prints them code by code
    yield "many_errors", [
        init + ["goto -> bb2;"],
        [use, "goto -> bb3;"],
        [drop, drop, "goto -> bb1;"],
        [drop, use, "_%d = const 0;" % k, "return;"],
    ], [UAM, UAM] + [MISSING] * len(own) + [DOUBLE, DOUBLE]
    yield "two_errors_one_word", [init + [use, use, drop] + end], [UAM, DOUBLE]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compiler", required=True)
    ap.add_argument("--tmp", required=True)
    args = ap.parse_args()
    os.makedirs(args.tmp, exist_ok=True)
    total, bad = 0, []
    for n in (9, 10, 17, 64, 65, 66):
        for k in sorted({p for p in (7, 8, 9, 63, 64, n - 1) if 2 <= p < n}):
            for name, blocks, want in cases(n, k):
                total += 1
                tag = "n%d_k%d_%s" % (n, k, name)
                path = os.path.join(args.tmp, tag + ".mir")
                with open(path, "w", encoding="utf-8", newline="\n") as fh:
                    fh.write(body(n, blocks))
                res = subprocess.run([args.compiler, "check", path], stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                     timeout=60)
                got = re.findall(r"(?:error|warning)\[(AX_\w+)\]", res.stdout.decode("utf-8", "replace"))
                if got != want or res.returncode != (1 if want else 0):
                    bad.append("%s: expected %s, got %s (exit %d)" % (tag, want, got, res.returncode))
    if bad:
        print("FAIL qa_verify_edges (%d of %d)" % (len(bad), total))
        print("\n".join(bad[:40]))
        return 1
    print("OK qa_verify_edges %d bodies" % total)
    return 0


if __name__ == "__main__":
    sys.exit(main())
