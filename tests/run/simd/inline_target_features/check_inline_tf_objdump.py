#!/usr/bin/env python3
"""T472c (SPEC-44 AXS-CPU-013): machine-code check of native-O1 baseline callers of `@target_feature` callees.

Builds fma_avx2_boundary.ax as a COFF object at `-O1`, disassembles with GNU objdump, and verifies:
  * baseline callers `base_calls_fma`, `base_calls_fma_always`, `base_calls_avx2_always`:
      - contain NO `vfmadd*` instruction
      - contain NO `%ymm` register operand
      - DO contain at least one `call` instruction (the `@target_feature` callee was not inlined)
  * `@target_feature("fma")` callees (`callee_fma`, `callee_fma_always`) contain `vfmadd*`

Usage (exec manifest): check_inline_tf_objdump.py <compiler> <std_root> <test_dir> <tmp>
Prints `INLINE-TF-OBJDUMP PASS <n>` on success. Python stdlib only.
"""

import os
import re
import subprocess
import sys
import tempfile

SYM_RE = re.compile(r"^[0-9a-f]+ <([^>]+)>:\s*$")
INSN_RE = re.compile(r"^\s*[0-9a-f]+:\s+((?:[0-9a-f]{2} )+)\s*(\S+)\s*(.*)$")


def disasm(compiler, std_root, src, obj):
    cmd = [compiler, "build", "--kind", "obj", "-O1", "--std-root", std_root, "-o", obj, src]
    r = subprocess.run(cmd, capture_output=True, timeout=900)
    if r.returncode != 0:
        raise RuntimeError("build -O1 failed rc=%d: %s" % (r.returncode, r.stderr.decode("utf-8", "replace")[:2000]))
    d = subprocess.run(["objdump", "-d", "-w", obj], capture_output=True, timeout=300)
    if d.returncode != 0:
        raise RuntimeError("objdump failed: %s" % d.stderr.decode("utf-8", "replace")[:2000])
    funcs = {}
    cur = None
    for line in d.stdout.decode("utf-8", "replace").splitlines():
        m = SYM_RE.match(line)
        if m:
            cur = m.group(1)
            funcs.setdefault(cur, [])
            continue
        m = INSN_RE.match(line)
        if m and cur is not None:
            funcs[cur].append((m.group(2), m.group(3).split("#")[0].strip()))
    return funcs


def find_fn(funcs, name):
    pat = re.compile(r"(^|[^A-Za-z0-9_])" + re.escape(name) + r"($|[^A-Za-z0-9_])")
    hits = [s for s in funcs if s == name or pat.search(s)]
    if len(hits) != 1:
        raise RuntimeError("symbol for %s: %r" % (name, hits))
    return funcs[hits[0]]


def main():
    if len(sys.argv) != 5:
        print("usage: check_inline_tf_objdump.py <compiler> <std_root> <test_dir> <tmp>", file=sys.stderr)
        return 2
    compiler, std_root, test_dir, tmp = (os.path.abspath(a) for a in sys.argv[1:5])
    os.makedirs(tmp, exist_ok=True)
    work = tempfile.mkdtemp(prefix="inline_tf_objdump_", dir=tmp)
    funcs = disasm(
        compiler,
        std_root,
        os.path.join(test_dir, "fma_avx2_boundary.ax"),
        os.path.join(work, "fma_avx2_boundary.obj"),
    )
    errors = []
    checked = 0

    for caller in ("base_calls_fma", "base_calls_fma_always", "base_calls_avx2_always"):
        body = find_fn(funcs, caller)
        mns = [i[0] for i in body]
        if any(m.startswith("vfmadd") for m in mns):
            errors.append("%s: VFMADD leaked into baseline caller" % caller)
        if any("%ymm" in i[1] for i in body):
            errors.append("%s: YMM register leaked into baseline caller" % caller)
        if not any(m.startswith("call") for m in mns):
            errors.append("%s: expected call to @target_feature callee, found none" % caller)
        checked += 1

    for callee in ("callee_fma", "callee_fma_always"):
        body = find_fn(funcs, callee)
        if not any(i[0].startswith("vfmadd") for i in body):
            errors.append("%s: expected VFMADD in @target_feature(\"fma\") callee" % callee)
        checked += 1

    if errors:
        for e in errors:
            print("FAIL " + e)
        return 1
    print("INLINE-TF-OBJDUMP PASS %d" % checked)
    return 0


if __name__ == "__main__":
    sys.exit(main())
