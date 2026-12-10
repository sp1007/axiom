#!/usr/bin/env python3
"""T473d (SPEC-43 AXS-SBE-021 rule 1, ADR-0060 D2): over-aligned x86-64 frames.

Builds oa_frames.ax as a COFF object at -O0 and -O1, disassembles it with GNU objdump and checks:

  * v256_fn (`@target_feature("avx2")`, i32x8 value slots): the prologue is `push rbp; mov rbp, rsp`,
    the callee-saved pushes, then `and rsp, -32` (48 83 E4 E0), `test [rsp], eax` and `sub rsp, N`;
    every `ret` is preceded (vzeroupper aside) by the pops, which are preceded by the RSP restore from RBP
    (`lea rsp, [rbp - k]` or `mov rsp, rbp`); every YMM slot access is RSP-relative, 32-byte aligned
    (disp % 32 == 0) and uses VMOVDQA (none uses VMOVDQU, none is RBP-relative);
  * a64_fn (an `@align(64)` local): `and rsp, -64` (48 83 E4 C0) and the RSP restore from RBP;
  * scalar_fn and a16_fn (no object aligned above 16): the classic frame, unchanged -- `push rbp;
    mov rbp, rsp`, pushes, `sub rsp, N` with no `and rsp`, and `add rsp, N` + pops before `ret`
    with no RSP restore from RBP.

Every `and`/`lea`/`test`/`vmovdqa` instruction found is re-assembled with GNU as and must give the same bytes.

Usage (exec manifest): check_oa_frames.py <compiler> <std_root> <test_dir> <tmp>
Prints `OA-FRAMES PASS <n> <m>` on success. Python stdlib only.
"""

import os
import re
import subprocess
import sys
import tempfile

SYM_RE = re.compile(r"^[0-9a-f]+ <([^>]+)>:\s*$")
INSN_RE = re.compile(r"^\s*[0-9a-f]+:\s+((?:[0-9a-f]{2} )+)\s*(\S+)\s*(.*)$")
MEM_RE = re.compile(r"(-?0x[0-9a-f]+|-?\d+)?\(%(r[a-z0-9]+)\)")

AND32 = ["48", "83", "e4", "e0"]
AND64 = ["48", "83", "e4", "c0"]


def disasm(compiler, std_root, src, obj, flags):
    cmd = [compiler, "build", "--kind", "obj", "--std-root", std_root] + flags + ["-o", obj, src]
    r = subprocess.run(cmd, capture_output=True, timeout=900)
    if r.returncode != 0:
        raise RuntimeError("build %s failed rc=%d: %s" % (flags, r.returncode, r.stderr.decode("utf-8", "replace")[:2000]))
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
            funcs[cur].append((m.group(1).split(), m.group(2), m.group(3).split("#")[0].strip()))
    return funcs


def find_fn(funcs, name):
    pat = re.compile(r"(^|[^A-Za-z0-9_])" + re.escape(name) + r"($|[^A-Za-z0-9_])")
    hits = [s for s in funcs if s == name or pat.search(s)]
    if len(hits) != 1:
        raise RuntimeError("symbol for %s: %r" % (name, hits))
    return funcs[hits[0]]


def is_push(i):
    return i[1].startswith("push")


def is_pop(i):
    return i[1].startswith("pop")


def is_rsp_restore(i):
    """`lea -k(%rbp),%rsp` or `mov %rbp,%rsp`."""
    return (i[1].startswith("lea") and i[2].endswith("(%rbp),%rsp")) or (i[1].startswith("mov") and i[2] == "%rbp,%rsp")


def is_and_rsp(i):
    return i[1].startswith("and") and i[2].endswith(",%rsp")


def prologue(body):
    """(pushes after `push rbp; mov rbp,rsp`, index of the first instruction after them)."""
    if len(body) < 2 or body[0][0] != ["55"] or body[1][0] != ["48", "89", "e5"]:
        return None, 0
    k = 2
    while k < len(body) and is_push(body[k]):
        k += 1
    return k - 2, k


def ret_tails(body):
    """For every `ret`: the instructions before it, vzeroupper and pops skipped -> (pops, insn before pops)."""
    tails = []
    for n, insn in enumerate(body):
        if not insn[1].startswith("ret"):
            continue
        k = n - 1
        if k >= 0 and body[k][1] == "vzeroupper":
            k -= 1
        pops = 0
        while k >= 0 and is_pop(body[k]):
            pops += 1
            k -= 1
        tails.append((pops, body[k] if k >= 0 else None))
    return tails


def check_realigned(label, name, body, and_bytes, errs):
    npush, k = prologue(body)
    if npush is None:
        errs.append("%s: %s: no push rbp; mov rbp,rsp prologue" % (label, name))
        return
    if k >= len(body) or body[k][0] != and_bytes:
        errs.append("%s: %s: expected %s right after the %d pushes, got %r" % (label, name, " ".join(and_bytes), npush, body[k] if k < len(body) else None))
        return
    if k + 1 >= len(body) or body[k + 1][0] != ["85", "04", "24"]:
        errs.append("%s: %s: expected test [rsp] after the realignment, got %r" % (label, name, body[k + 1] if k + 1 < len(body) else None))
    if k + 2 >= len(body) or not (body[k + 2][1].startswith("sub") and body[k + 2][2].endswith(",%rsp")):
        errs.append("%s: %s: expected sub rsp after the realignment, got %r" % (label, name, body[k + 2] if k + 2 < len(body) else None))
    tails = ret_tails(body)
    if not tails:
        errs.append("%s: %s: no ret" % (label, name))
    for pops, before in tails:
        if pops != npush + 1:
            errs.append("%s: %s: %d pops before ret, expected %d" % (label, name, pops, npush + 1))
        if before is None or not is_rsp_restore(before):
            errs.append("%s: %s: pops not preceded by the RSP restore from RBP (got %r)" % (label, name, before))
    if sum(1 for i in body if is_and_rsp(i)) != 1:
        errs.append("%s: %s: expected exactly one and rsp" % (label, name))


def check_classic(label, name, body, errs):
    npush, k = prologue(body)
    if npush is None:
        errs.append("%s: %s: no push rbp; mov rbp,rsp prologue" % (label, name))
        return
    if k < len(body) and not (body[k][1].startswith("sub") and body[k][2].endswith(",%rsp")):
        errs.append("%s: %s: expected sub rsp after the pushes, got %r" % (label, name, body[k]))
    if any(is_and_rsp(i) for i in body):
        errs.append("%s: %s: classic frame realigns RSP" % (label, name))
    if any(is_rsp_restore(i) for i in body):
        errs.append("%s: %s: classic frame restores RSP from RBP" % (label, name))
    tails = ret_tails(body)
    if not tails:
        errs.append("%s: %s: no ret" % (label, name))
    for pops, before in tails:
        if pops != npush + 1:
            errs.append("%s: %s: %d pops before ret, expected %d" % (label, name, pops, npush + 1))
        if before is None or not (before[1].startswith("add") and before[2].endswith(",%rsp")):
            errs.append("%s: %s: pops not preceded by add rsp (got %r)" % (label, name, before))


def check_ymm_slots(label, name, body, errs):
    aligned = 0
    for insn in body:
        if "%ymm" not in insn[2]:
            continue
        m = MEM_RE.search(insn[2])
        if not m:
            continue
        base = m.group(2)
        disp = int(m.group(1), 0) if m.group(1) else 0
        if base == "rbp":
            errs.append("%s: %s: RBP-relative YMM slot access %s %s" % (label, name, insn[1], insn[2]))
        elif base == "rsp":
            if insn[1] == "vmovdqu":
                errs.append("%s: %s: unaligned slot form %s %s" % (label, name, insn[1], insn[2]))
            if disp % 32 != 0:
                errs.append("%s: %s: misaligned slot %s %s" % (label, name, insn[1], insn[2]))
            if insn[1] == "vmovdqa":
                aligned += 1
    if aligned < 2:
        errs.append("%s: %s: %d aligned VMOVDQA ymm slot accesses, expected >= 2" % (label, name, aligned))
    return aligned


def check_bytes(insns, work):
    src = os.path.join(work, "reasm.s")
    obj = os.path.join(work, "reasm.o")
    with open(src, "w", encoding="ascii", newline="\n") as f:
        f.write(".text\n")
        for _, mn, ops in insns:
            f.write("\t%s %s\n" % (mn, ops))
    r = subprocess.run(["as", "--64", "-o", obj, src], capture_output=True, timeout=120)
    if r.returncode != 0:
        return ["as failed: %s" % r.stderr.decode("utf-8", "replace")[:2000]]
    d = subprocess.run(["objdump", "-d", "-w", obj], capture_output=True, timeout=120)
    got = []
    for line in d.stdout.decode("utf-8", "replace").splitlines():
        m = INSN_RE.match(line)
        if m:
            got.append(m.group(1).split())
    while len(got) > len(insns) and got[-1] == ["90"]:
        got.pop()
    if len(got) != len(insns):
        return ["re-assembled %d instructions, expected %d" % (len(got), len(insns))]
    bad = []
    for (want, mn, ops), have in zip(insns, got):
        if want != have:
            bad.append("%s %s: axiom %s, gas %s" % (mn, ops, " ".join(want), " ".join(have)))
    return bad


def main():
    if len(sys.argv) != 5:
        print("usage: check_oa_frames.py <compiler> <std_root> <test_dir> <tmp>", file=sys.stderr)
        return 2
    compiler, std_root, test_dir, tmp = (os.path.abspath(a) for a in sys.argv[1:5])
    os.makedirs(tmp, exist_ok=True)
    work = tempfile.mkdtemp(prefix="oa_frames_", dir=tmp)
    src = os.path.join(test_dir, "oa_frames.ax")
    errors = []
    seen = {}
    checked = 0
    for n, (label, flags) in enumerate((("O0", []), ("O1", ["-O1"]))):
        funcs = disasm(compiler, std_root, src, os.path.join(work, "oa_%d.obj" % n), flags)
        v = find_fn(funcs, "v256_fn")
        check_realigned(label, "v256_fn", v, AND32, errors)
        check_ymm_slots(label, "v256_fn", v, errors)
        check_realigned(label, "a64_fn", find_fn(funcs, "a64_fn"), AND64, errors)
        check_classic(label, "scalar_fn", find_fn(funcs, "scalar_fn"), errors)
        check_classic(label, "a16_fn", find_fn(funcs, "a16_fn"), errors)
        checked += 4
        for name in ("v256_fn", "a64_fn", "scalar_fn", "a16_fn"):
            for insn in find_fn(funcs, name):
                if insn[1] in ("vmovdqa", "vmovdqu") or is_and_rsp(insn) or is_rsp_restore(insn) or insn[0] == ["85", "04", "24"]:
                    seen.setdefault((insn[1], insn[2]), insn)
    insns = list(seen.values())
    errors += check_bytes(insns, work)
    if errors:
        for e in errors:
            print("FAIL " + e)
        return 1
    print("OA-FRAMES PASS %d %d" % (checked, len(insns)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
