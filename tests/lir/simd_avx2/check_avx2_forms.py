#!/usr/bin/env python3
"""T473b (SPEC-43 AXS-SBE-042 item 2, ADR-0056): whole-YMM AVX2 / FMA3 instruction selection is gated on
the body's feature mask, and VZEROUPPER is placed before every CALL and RET of a YMM-touching body.

Builds avx2_forms.ax as a COFF object three times -- no flag, `--target-feature=+avx2` and
`--target-feature=+avx2,+fma` -- disassembles it with GNU objdump and checks, per function:

  * `avx2_<form>` (`@target_feature("avx2")`) contains the VEX.256 mnemonic of <form> in every build;
    `base_<form>` contains no YMM register and no VEX.256 form without a flag (the T473a two-halves
    fallback) and the VEX.256 mnemonic with `+avx2`;
  * the FMA forms: `fma_<form>` (`@target_feature("avx2,fma")`) contains VFMADD213PS/PD in every build;
    `avx2_<form>` and `base_<form>` do only with `+avx2,+fma` (avx2 does not imply fma);
  * VZEROUPPER: in every function that names a YMM register, each `call` and `ret` is preceded by a
    `vzeroupper` with no YMM instruction in between; a function that names no YMM register contains no
    `vzeroupper` (`vz_scalar`, and every `base_*` body without a flag).

Every VEX instruction found is re-assembled with GNU as and must give the same bytes.

Usage (exec manifest): check_avx2_forms.py <compiler> <std_root> <test_dir> <tmp>
Prints `AVX2-FORMS PASS <n> <m>` on success. Python stdlib only.
"""

import os
import re
import subprocess
import sys
import tempfile

FORMS = {
    "addps": "vaddps", "addpd": "vaddpd", "mulpd": "vmulpd", "divps": "vdivps", "sqrtpd": "vsqrtpd",
    "roundps": "vroundps", "paddd": "vpaddd", "psubq": "vpsubq", "pmulld": "vpmulld", "pmullw": "vpmullw",
    "pand": "vpand", "pxor": "vpxor", "psllvd": "vpsllvd", "psrlvq": "vpsrlvq", "psravd": "vpsravd",
    "pminub": "vpminub", "pmaxsw": "vpmaxsw", "paddusb": "vpaddusb", "blendvps": "vblendvps",
    "blendvpd": "vblendvpd", "pblendvb": "vpblendvb", "permd": "vpermd", "permq": "vpermq",
    "perm2i128": "vperm2i128", "broadcastss": "vbroadcastss", "extracti128": "vextracti128",
    "inserti128": "vinserti128", "gatherdps": "vgatherdps", "gatherdpd": "vgatherdpd",
}
FMA_FORMS = {"fmaps256": "vfmadd213ps", "fmapd256": "vfmadd213pd", "fmaps128": "vfmadd213ps",
             "fmapd128": "vfmadd213pd"}

SYM_RE = re.compile(r"^[0-9a-f]+ <([^>]+)>:\s*$")
INSN_RE = re.compile(r"^\s*[0-9a-f]+:\s+((?:[0-9a-f]{2} )+)\s*(\S+)\s*(.*)$")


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
    """The symbol of Axiom function `name` (exact, or mangled with a module prefix / id suffix)."""
    pat = re.compile(r"(^|[^A-Za-z0-9_])" + re.escape(name) + r"($|[^A-Za-z0-9_])")
    hits = [s for s in funcs if s == name or pat.search(s)]
    if len(hits) != 1:
        raise RuntimeError("symbol for %s: %r" % (name, hits))
    return funcs[hits[0]]


def has_ymm(insn):
    return "%ymm" in insn[2]


def is_vex(insn):
    return insn[0][0] in ("c4", "c5")


def check_vzeroupper(label, name, body):
    """Errors for one function body: YMM body -> vzeroupper before every call/ret; no YMM -> none."""
    errs = []
    touches = any(has_ymm(i) for i in body)
    mns = [i[1] for i in body]
    if not touches:
        if "vzeroupper" in mns:
            errs.append("%s: %s has vzeroupper but no YMM instruction" % (label, name))
        return errs
    clean = False  # a vzeroupper has been seen since the last YMM instruction
    for insn in body:
        mn = insn[1]
        if mn == "vzeroupper":
            clean = True
        elif has_ymm(insn):
            clean = False
        elif mn.startswith("call") or mn.startswith("ret"):
            if not clean:
                errs.append("%s: %s: %s %s without a preceding vzeroupper" % (label, name, mn, insn[2]))
    return errs


def check_bytes(insns, work):
    """Re-assembles every (bytes, mnemonic, operands) with GNU as; returns a list of mismatches."""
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
        print("usage: check_avx2_forms.py <compiler> <std_root> <test_dir> <tmp>", file=sys.stderr)
        return 2
    compiler, std_root, test_dir, tmp = (os.path.abspath(a) for a in sys.argv[1:5])
    os.makedirs(tmp, exist_ok=True)
    work = tempfile.mkdtemp(prefix="avx2_forms_", dir=tmp)
    src = os.path.join(test_dir, "avx2_forms.ax")
    errors = []
    seen = {}
    checked = 0
    builds = (("default", []), ("+avx2", ["--target-feature=+avx2"]),
              ("+avx2,+fma", ["--target-feature=+avx2,+fma"]))
    for n, (label, flags) in enumerate(builds):
        funcs = disasm(compiler, std_root, src, os.path.join(work, "forms_%d.obj" % n), flags)
        bodies = {}
        for form, mn in FORMS.items():
            for pre in ("avx2", "base"):
                name = "%s_%s" % (pre, form)
                body = find_fn(funcs, name)
                bodies[name] = body
                mns = [i[1] for i in body]
                if pre == "base" and label == "default":
                    ymm = [i for i in body if has_ymm(i) or i[1] == "vzeroupper"]
                    if ymm:
                        errors.append("%s: %s uses YMM %s" % (label, name, sorted({i[1] for i in ymm})))
                elif mn not in mns:
                    errors.append("%s: %s lacks %s" % (label, name, mn))
                elif form not in ("extracti128",) and not any(i[1] == mn and has_ymm(i) for i in body):
                    errors.append("%s: %s has %s but not on YMM" % (label, name, mn))
                checked += 1
        for form, mn in FMA_FORMS.items():
            for pre in ("fma", "avx2", "base"):
                name = "%s_%s" % (pre, form)
                body = find_fn(funcs, name)
                bodies[name] = body
                fused = any(i[1].startswith("vfmadd") for i in body)
                want = pre == "fma" or label == "+avx2,+fma"
                if fused != want:
                    errors.append("%s: %s %s VFMADD" % (label, name, "lacks" if want else "has"))
                elif want and mn not in [i[1] for i in body]:
                    errors.append("%s: %s lacks %s" % (label, name, mn))
                elif want and form.endswith("256") and not any(i[1] == mn and has_ymm(i) for i in body):
                    errors.append("%s: %s has %s but not on YMM" % (label, name, mn))
                checked += 1
        for name in ("vz_call", "vz_scalar", "vz_callee"):
            bodies[name] = find_fn(funcs, name)
        vzc = [i[1] for i in bodies["vz_call"]]
        if vzc.count("vzeroupper") < 3:
            errors.append("%s: vz_call has %d vzeroupper, expected >= 3 (call + 2 returns)" % (label, vzc.count("vzeroupper")))
        for name, body in bodies.items():
            errors += check_vzeroupper(label, name, body)
            checked += 1
            for insn in body:
                if is_vex(insn):
                    key = (insn[1], insn[2])
                    if key not in seen:
                        seen[key] = insn
    insns = list(seen.values())
    errors += check_bytes(insns, work)
    if errors:
        for e in errors:
            print("FAIL " + e)
        return 1
    print("AVX2-FORMS PASS %d %d" % (checked, len(insns)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
