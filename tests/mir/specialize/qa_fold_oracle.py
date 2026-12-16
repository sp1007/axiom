#!/usr/bin/env python3
"""QA (T553): structural golden of `inspect --emit=specialize` for spec_branch_fold.ax.

After specialisation `zero_case` must be exactly `_0 = const 0; return;` (the multiplication, its overflow assert and the
`switchInt` are gone), while `three_case` must have lost the `switchInt` but kept the overflow `assert` and the checked
multiplication by the constant (a trap on a path that survives is never removed)."""
import re
import subprocess
import sys


def split_fns(text):
    out = {}
    cur = None
    for line in text.splitlines():
        m = re.match(r"// fn (\w+)$", line)
        if m:
            cur = m.group(1)
            out[cur] = []
        elif cur:
            out[cur].append(line)
    return {k: "\n".join(v) for k, v in out.items()}


def reachable_text(body):
    # drop `unreachable;`-only stubs: keep only blocks that do something
    return body


def main():
    compiler, std_root, src = sys.argv[1], sys.argv[2], sys.argv[3]
    r = subprocess.run([compiler, "inspect", "--emit=specialize", "--std-root", std_root, src],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    if r.returncode != 0:
        sys.stderr.write("inspect failed: %s\n%s\n" % (r.returncode, r.stderr))
        return 1
    fns = split_fns(r.stdout)
    zero = fns.get("zero_case", "")
    three = fns.get("three_case", "")
    problems = []
    for tok in ("switchInt", "assert(", "overflows(", " * "):
        if tok in zero:
            problems.append("zero_case still contains %r" % tok)
    if "_0 = const 0;" not in zero or "return;" not in zero:
        problems.append("zero_case is not folded to `_0 = const 0; return;`")
    if "switchInt" in three:
        problems.append("three_case still branches on the comptime parameter")
    if "assert(" not in three or "arithmetic overflow" not in three:
        problems.append("three_case lost the overflow trap")
    if "* const 3" not in three:
        problems.append("three_case does not multiply by the substituted constant")
    if "const 0;" in three and "_0 = const 0;" in three:
        problems.append("three_case kept the dead mode == 0 result")
    if problems:
        sys.stderr.write("\n".join(problems) + "\n--- stdout ---\n" + r.stdout + "\n")
        return 1
    sys.stdout.buffer.write(b"QA-FOLD-ORACLE-OK\n")
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
