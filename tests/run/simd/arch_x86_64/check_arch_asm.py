#!/usr/bin/env python3
"""T473c (SPEC-43 AXS-SBE-003, AXS-SBE-043): machine-code check for std.arch.x86_64 intrinsics.

Builds arch_asm_forms.ax as a COFF object, disassembles with GNU objdump, and verifies
that `emit_prefetch_and_nt` emits real PREFETCHT0/T1/T2/NTA, MOVNTDQ/MOVNTPS/MOVNTPD,
SFENCE/LFENCE/MFENCE, and PAUSE instructions.

Usage (exec manifest): check_arch_asm.py <compiler> <std_root> <test_dir> <tmp>
"""

import os
import re
import subprocess
import sys
import tempfile

SYM_RE = re.compile(r"^[0-9a-f]+ <([^>]+)>:\s*$")
INSN_RE = re.compile(r"^\s*[0-9a-f]+:\s+((?:[0-9a-f]{2} )+)\s*(\S+)\s*(.*)$")

REQUIRED = [
    "prefetcht0",
    "prefetcht1",
    "prefetcht2",
    "prefetchnta",
    "movntdq",
    "movntps",
    "movntpd",
    "sfence",
    "lfence",
    "mfence",
    "pause",
]


def disasm(compiler, std_root, src, obj):
    cmd = [compiler, "build", "--kind", "obj", "--std-root", std_root, "-o", obj, src]
    r = subprocess.run(cmd, capture_output=True, timeout=900)
    if r.returncode != 0:
        raise RuntimeError(
            "build failed rc=%d: %s" % (r.returncode, r.stderr.decode("utf-8", "replace")[:2000])
        )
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
        print("usage: check_arch_asm.py <compiler> <std_root> <test_dir> <tmp>", file=sys.stderr)
        return 2
    compiler, std_root, test_dir, tmp = (os.path.abspath(a) for a in sys.argv[1:5])
    os.makedirs(tmp, exist_ok=True)
    work = tempfile.mkdtemp(prefix="arch_asm_", dir=tmp)
    funcs = disasm(
        compiler,
        std_root,
        os.path.join(test_dir, "arch_asm_forms.ax"),
        os.path.join(work, "arch_asm_forms.obj"),
    )
    body = find_fn(funcs, "emit_prefetch_and_nt")
    mnemonics = {m.lower() for m, _ in body}
    missing = [req for req in REQUIRED if req not in mnemonics]
    if missing:
        print("FAIL missing mnemonics: %s (got: %s)" % (missing, sorted(mnemonics)))
        return 1
    print("ARCH-ASM PASS %d" % len(REQUIRED))
    return 0


if __name__ == "__main__":
    sys.exit(main())
