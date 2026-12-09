#!/usr/bin/env python3
"""T472a (ADR-0060 D1): machine-code check of the vector fma without and with the `fma` feature.

Builds fma_forms.ax as a COFF object (no flag), disassembles it with GNU objdump and checks, per function:
  * `base_<v>` / `nofma_<v>` (no `fma`): no multiply or add instruction of any width (MULPD/MULPS/ADDPD/ADDPS and
    their VEX and scalar SD/SS forms, so neither the old T472 mul + add fallback nor an inline variant), no VFMADD,
    and one `call` per lane (the std.core.float.fma_f64 / fma_f32 callee);
  * `fma_<v>` (`@target_feature("avx2,fma")`): exactly one VFMADD213PD/PS (on YMM for the 256-bit vectors) and no
    `call` (the T473b path is unchanged);
  * the object defines `fma_f64` and `fma_f32` (emitted because the MIR calls them).

Usage (exec manifest): check_fma_forms.py <compiler> <std_root> <test_dir> <tmp>
Prints `FMA-FORMS PASS <n>` on success. Python stdlib only.
"""

import os
import re
import subprocess
import sys
import tempfile

SYM_RE = re.compile(r"^[0-9a-f]+ <([^>]+)>:\s*$")
INSN_RE = re.compile(r"^\s*[0-9a-f]+:\s+((?:[0-9a-f]{2} )+)\s*(\S+)\s*(.*)$")
# name -> (lanes, fma mnemonic, 256-bit)
FORMS = {"pd2": (2, "vfmadd213pd", False), "pd4": (4, "vfmadd213pd", True),
         "ps4": (4, "vfmadd213ps", False), "ps8": (8, "vfmadd213ps", True)}
ARITH = re.compile(r"^v?(mul|add)(pd|ps|sd|ss)$")


def disasm(compiler, std_root, src, obj):
    cmd = [compiler, "build", "--kind", "obj", "--std-root", std_root, "-o", obj, src]
    r = subprocess.run(cmd, capture_output=True, timeout=900)
    if r.returncode != 0:
        raise RuntimeError("build failed rc=%d: %s" % (r.returncode, r.stderr.decode("utf-8", "replace")[:2000]))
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
        print("usage: check_fma_forms.py <compiler> <std_root> <test_dir> <tmp>", file=sys.stderr)
        return 2
    compiler, std_root, test_dir, tmp = (os.path.abspath(a) for a in sys.argv[1:5])
    os.makedirs(tmp, exist_ok=True)
    work = tempfile.mkdtemp(prefix="fma_forms_", dir=tmp)
    funcs = disasm(compiler, std_root, os.path.join(test_dir, "fma_forms.ax"), os.path.join(work, "forms.obj"))
    errors = []
    checked = 0
    for form, (lanes, fmn, wide) in FORMS.items():
        for pre in ("base", "nofma"):
            name = "%s_%s" % (pre, form)
            body = find_fn(funcs, name)
            mns = [i[0] for i in body]
            arith = sorted({m for m in mns if ARITH.match(m)})
            if arith:
                errors.append("%s: unfused arithmetic %s" % (name, arith))
            if any(m.startswith("vfmadd") for m in mns):
                errors.append("%s: VFMADD without fma" % name)
            calls = [i for i in body if i[0].startswith("call")]
            if len(calls) < lanes:
                errors.append("%s: %d calls, expected >= %d (one per lane)" % (name, len(calls), lanes))
            checked += 1
        name = "fma_%s" % form
        body = find_fn(funcs, name)
        hits = [i for i in body if i[0] == fmn]
        if len(hits) != 1:
            errors.append("%s: %d %s, expected 1" % (name, len(hits), fmn))
        elif wide and "%ymm" not in hits[0][1]:
            errors.append("%s: %s not on YMM" % (name, fmn))
        if any(i[0].startswith("call") for i in body):
            errors.append("%s: has a call" % name)
        checked += 1
    for callee in ("fma_f64", "fma_f32"):
        try:
            find_fn(funcs, callee)
        except RuntimeError as e:
            errors.append("callee not emitted: %s" % e)
    if errors:
        for e in errors:
            print("FAIL " + e)
        return 1
    print("FMA-FORMS PASS %d" % checked)
    return 0


if __name__ == "__main__":
    sys.exit(main())
