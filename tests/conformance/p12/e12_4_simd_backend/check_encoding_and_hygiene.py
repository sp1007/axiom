#!/usr/bin/env python3
"""T474 (SPEC-43 AXS-SBE-022, 030..032, 040..043): machine-code encoding & VZEROUPPER hygiene check.

Compiles encoding_kernels.ax as a COFF object under baseline SSE2 and under
`--target-feature=+avx2,+fma`, disassembles with GNU objdump, and verifies:
  1. Baseline SSE2 body uses SSE2 instructions, zero YMM registers, zero vzeroupper.
  2. `@target_feature("sse4.1")` body emits 0F 38 / 0F 3A instructions (pmulld, roundps).
  3. `@target_feature("avx2,fma")` body emits VEX-256 YMM ops (vfmadd213ps, vfmadd213pd,
     vpaddd, vpmulld) and places `vzeroupper` (c5 f8 77) before every `call` and `ret`
     with no YMM instruction in between.
  4. `@target_feature("avx2")` gather body emits `vgatherdps` and proper `vzeroupper`.
  5. `nt_prefetch_fence_kernel` emits prefetcht0/t1/t2/nta, movntdq/movntps/movntpd,
     sfence/lfence/mfence, and pause.
  6. Every VEX (c4/c5) and 3-byte escape (0f 38 / 0f 3a) instruction in both objects
     re-assembles via GNU `as --64` to identical machine-code bytes (ADR-0034).

Usage: check_encoding_and_hygiene.py <compiler> <std_root> <test_dir> <tmp>
"""

import os
import re
import subprocess
import sys
import tempfile

SYM_RE = re.compile(r"^[0-9a-f]+ <([^>]+)>:\s*$")
INSN_RE = re.compile(r"^\s*[0-9a-f]+:\s+((?:[0-9a-f]{2} )+)\s*(\S+)\s*(.*)$")


def disasm(compiler, std_root, src, obj, flags):
    cmd = [compiler, "build", "--kind", "obj", "--std-root", std_root] + flags + ["-o", obj, src]
    r = subprocess.run(cmd, capture_output=True, timeout=900)
    if r.returncode != 0:
        raise RuntimeError(
            "build %s failed rc=%d: %s"
            % (flags, r.returncode, r.stderr.decode("utf-8", "replace")[:2000])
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
            funcs[cur].append((m.group(1).split(), m.group(2).lower(), m.group(3).split("#")[0].strip()))
    return funcs


def find_fn(funcs, name):
    pat = re.compile(r"(^|[^A-Za-z0-9_])" + re.escape(name) + r"($|[^A-Za-z0-9_])")
    hits = [s for s in funcs if s == name or pat.search(s)]
    if len(hits) != 1:
        raise RuntimeError("symbol for %s: %r" % (name, hits))
    return funcs[hits[0]]


def has_ymm(insn):
    return "%ymm" in insn[2]


def is_vex_or_3byte_escape(insn):
    bs = insn[0]
    if bs[0] in ("c4", "c5"):
        return True
    for idx in range(len(bs) - 1):
        if bs[idx] == "0f" and bs[idx + 1] in ("38", "3a"):
            return True
    return False


def check_vzeroupper(label, name, body):
    errs = []
    touches = any(has_ymm(i) for i in body)
    mns = [i[1] for i in body]
    if not touches:
        if "vzeroupper" in mns:
            errs.append("%s: %s has vzeroupper without touching YMM" % (label, name))
        return errs
    clean = False
    for insn in body:
        mn = insn[1]
        if mn == "vzeroupper":
            if insn[0] != ["c5", "f8", "77"]:
                errs.append("%s: %s vzeroupper bytes %s != c5 f8 77" % (label, name, " ".join(insn[0])))
            clean = True
        elif has_ymm(insn):
            clean = False
        elif mn.startswith("call") or mn.startswith("ret"):
            if not clean:
                errs.append("%s: %s: %s %s without preceding vzeroupper" % (label, name, mn, insn[2]))
    return errs


def reassemble_check(insns, work, tag):
    if not insns:
        return ["%s: zero VEX/0F38/0F3A instructions found" % tag]
    src = os.path.join(work, "reasm_%s.s" % tag)
    obj = os.path.join(work, "reasm_%s.o" % tag)
    with open(src, "w", encoding="ascii", newline="\n") as f:
        f.write(".text\n")
        for _, mn, ops in insns:
            f.write("\t%s %s\n" % (mn, ops))
    r = subprocess.run(["as", "--64", "-o", obj, src], capture_output=True, timeout=120)
    if r.returncode != 0:
        return ["%s: gas failed: %s" % (tag, r.stderr.decode("utf-8", "replace")[:2000])]
    d = subprocess.run(["objdump", "-d", "-w", obj], capture_output=True, timeout=120)
    got = []
    for line in d.stdout.decode("utf-8", "replace").splitlines():
        m = INSN_RE.match(line)
        if m:
            got.append(m.group(1).split())
    while len(got) > len(insns) and got[-1] == ["90"]:
        got.pop()
    if len(got) != len(insns):
        return ["%s: gas count %d != %d" % (tag, len(got), len(insns))]
    errs = []
    for (want, mn, ops), have in zip(insns, got):
        if want != have:
            errs.append("%s: %s %s: axiom=%s gas=%s" % (tag, mn, ops, " ".join(want), " ".join(have)))
    return errs


def main():
    if len(sys.argv) != 5:
        print("usage: check_encoding_and_hygiene.py <compiler> <std_root> <test_dir> <tmp>", file=sys.stderr)
        return 2
    compiler, std_root, test_dir, tmp = (os.path.abspath(a) for a in sys.argv[1:5])
    os.makedirs(tmp, exist_ok=True)
    work = tempfile.mkdtemp(prefix="e12_4_enc_", dir=tmp)
    src = os.path.join(test_dir, "encoding_kernels.ax")

    errs = []
    base_funcs = disasm(compiler, std_root, src, os.path.join(work, "base.obj"), [])
    avx_funcs = disasm(
        compiler, std_root, src, os.path.join(work, "avx.obj"), ["--target-feature=+avx2,+fma"]
    )

    # 1. Baseline SSE2 kernel: SSE2 ops, no YMM, no vzeroupper
    b_sse2 = find_fn(base_funcs, "base_sse2_kernel")
    b_sse2_mns = {i[1] for i in b_sse2}
    for req in ("addps", "mulps", "paddd"):
        if req not in b_sse2_mns:
            errs.append("base_sse2_kernel missing %s (got %s)" % (req, sorted(b_sse2_mns)))
    if any(has_ymm(i) for i in b_sse2):
        errs.append("base_sse2_kernel unexpectedly uses YMM in baseline build")
    errs.extend(check_vzeroupper("base", "base_sse2_kernel", b_sse2))

    # 2. SSE4.1 kernel: 0F 38 / 0F 3A instructions (pmulld, roundps)
    b_sse41 = find_fn(base_funcs, "sse41_kernel")
    b_sse41_mns = {i[1] for i in b_sse41}
    for req in ("pmulld", "roundps"):
        if req not in b_sse41_mns:
            errs.append("sse41_kernel missing %s (got %s)" % (req, sorted(b_sse41_mns)))

    # 3. AVX2+FMA kernel with call: VEX-256 YMM + FMA3 + VZEROUPPER before CALL and RET
    for label, fdict in (("base", base_funcs), ("avx", avx_funcs)):
        fn_fma = find_fn(fdict, "avx2_fma_with_call")
        mns = {i[1] for i in fn_fma}
        for req in ("vfmadd213ps", "vfmadd213pd", "vpaddd", "vpmulld", "vzeroupper"):
            if req not in mns:
                errs.append("%s avx2_fma_with_call missing %s" % (label, req))
        vz_count = sum(1 for i in fn_fma if i[1] == "vzeroupper")
        if vz_count < 2:
            errs.append("%s avx2_fma_with_call expected >= 2 vzeroupper (call+ret), got %d" % (label, vz_count))
        errs.extend(check_vzeroupper(label, "avx2_fma_with_call", fn_fma))

        fn_g = find_fn(fdict, "avx2_gather_kernel")
        gmns = {i[1] for i in fn_g}
        if "vgatherdps" not in gmns:
            errs.append("%s avx2_gather_kernel missing vgatherdps" % label)
        errs.extend(check_vzeroupper(label, "avx2_gather_kernel", fn_g))

    # 4. Non-temporal stores, prefetch hints, and hardware fences
    fn_nt = find_fn(base_funcs, "nt_prefetch_fence_kernel")
    nt_mns = {i[1] for i in fn_nt}
    for req in (
        "prefetcht0", "prefetcht1", "prefetcht2", "prefetchnta",
        "movntdq", "movntps", "movntpd",
        "sfence", "lfence", "mfence", "pause",
    ):
        if req not in nt_mns:
            errs.append("nt_prefetch_fence_kernel missing %s (got %s)" % (req, sorted(nt_mns)))

    # 5. VZEROUPPER hygiene across EVERY function in both objects
    for label, fdict in (("base", base_funcs), ("avx", avx_funcs)):
        for fname, body in fdict.items():
            errs.extend(check_vzeroupper(label, fname, body))

    # 6. GNU `as` byte-exact verification for every VEX and 0F 38 / 0F 3A instruction
    checked = 0
    for tag, fdict in (("base", base_funcs), ("avx", avx_funcs)):
        insns = []
        seen = set()
        for body in fdict.values():
            for insn in body:
                if is_vex_or_3byte_escape(insn):
                    key = (tuple(insn[0]), insn[1], insn[2])
                    if key not in seen:
                        seen.add(key)
                        insns.append(insn)
        errs.extend(reassemble_check(insns, work, tag))
        checked += len(insns)

    if errs:
        for e in errs[:40]:
            print("FAIL:", e)
        print("E12_4-ENCODING FAIL (%d errors)" % len(errs))
        return 1
    print("E12_4-ENCODING PASS (%d unique VEX/0F38/0F3A forms verified against GNU as)" % checked)
    return 0


if __name__ == "__main__":
    sys.exit(main())
