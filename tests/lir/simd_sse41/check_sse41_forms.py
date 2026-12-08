#!/usr/bin/env python3
"""T473a (SPEC-43 AXS-SBE-042, ADR-0056): SSE4.1 instruction selection is gated on the body's feature mask.

Builds sse41_forms.ax as a COFF object three times -- no flag, `--target-feature=+sse4.1` and
`--target-feature=+avx2` -- disassembles it with GNU objdump and checks, per function:

  * `s41_<form>` (`@target_feature("sse4.1")`) and `avx2_<form>` (`@target_feature("avx2")`, sse4.1 by
    implication) contain the SSE4.1 mnemonic of <form> in every build;
  * `base_<form>` contains no SSE4.1 instruction at all without a flag (the SSE2 sequence of T472) and
    the SSE4.1 mnemonic with `+sse4.1` and with `+avx2`.

Every SSE4.1 instruction found is re-assembled with GNU as and must give the same bytes.

Usage (exec manifest): check_sse41_forms.py <compiler> <std_root> <test_dir> <tmp>
Prints `SSE41-FORMS PASS <n>` on success. Python stdlib only.
"""

import os
import re
import subprocess
import sys
import tempfile

FORMS = {
    "mulld": "pmulld", "minud": "pminud", "maxsd": "pmaxsd", "minsb": "pminsb", "maxuw": "pmaxuw",
    "eqq": "pcmpeqq", "blendvb": "pblendvb", "blendvps": "blendvps", "blendvpd": "blendvpd",
    "insb": "pinsrb", "insd": "pinsrd", "insq": "pinsrq", "extb": "pextrb", "extd": "pextrd",
    "extq": "pextrq", "movsxwd": "pmovsxwd", "movzxbd": "pmovzxbd", "ptest": "ptest",
    "roundps": "roundps", "roundpd": "roundpd",
}

SSE41_MNEMONICS = {
    "pmulld", "pminsb", "pminsd", "pminuw", "pminud", "pmaxsb", "pmaxsd", "pmaxuw", "pmaxud",
    "pcmpeqq", "pblendvb", "blendvps", "blendvpd", "pinsrb", "pinsrd", "pinsrq", "pextrb", "pextrd",
    "pextrq", "ptest", "roundps", "roundpd",
    "pmovsxbw", "pmovsxbd", "pmovsxbq", "pmovsxwd", "pmovsxwq", "pmovsxdq",
    "pmovzxbw", "pmovzxbd", "pmovzxbq", "pmovzxwd", "pmovzxwq", "pmovzxdq",
}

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
    # GNU as pads .text to 16 bytes with NOPs.
    while len(got) > len(insns) and got[-1] == ["90"]:
        got.pop()
    bad = []
    if len(got) != len(insns):
        return ["re-assembled %d instructions, expected %d" % (len(got), len(insns))]
    for (want, mn, ops), have in zip(insns, got):
        if want != have:
            bad.append("%s %s: axiom %s, gas %s" % (mn, ops, " ".join(want), " ".join(have)))
    return bad


def main():
    if len(sys.argv) != 5:
        print("usage: check_sse41_forms.py <compiler> <std_root> <test_dir> <tmp>", file=sys.stderr)
        return 2
    compiler, std_root, test_dir, tmp = (os.path.abspath(a) for a in sys.argv[1:5])
    os.makedirs(tmp, exist_ok=True)
    work = tempfile.mkdtemp(prefix="sse41_forms_", dir=tmp)
    src = os.path.join(test_dir, "sse41_forms.ax")
    errors = []
    seen = {}
    checked = 0
    for label, flags in (("default", []), ("+sse4.1", ["--target-feature=+sse4.1"]),
                         ("+avx2", ["--target-feature=+avx2"])):
        funcs = disasm(compiler, std_root, src, os.path.join(work, "forms_%d.obj" % len(seen)), flags)
        seen[label] = True
        for form, mn in FORMS.items():
            for pre in ("s41", "avx2", "base"):
                body = find_fn(funcs, "%s_%s" % (pre, form))
                mns = [i[1] for i in body]
                sse41 = [i for i in body if i[1] in SSE41_MNEMONICS]
                if pre == "base" and label == "default":
                    if sse41:
                        errors.append("%s: base_%s uses SSE4.1 %s" % (label, form, sorted({i[1] for i in sse41})))
                elif mn not in mns:
                    errors.append("%s: %s_%s lacks %s" % (label, pre, form, mn))
                for insn in sse41:
                    key = (insn[1], insn[2])
                    if key not in seen:
                        seen[key] = insn
                checked += 1
    insns = [v for k, v in seen.items() if isinstance(k, tuple)]
    errors += check_bytes(insns, work)
    if errors:
        for e in errors:
            print("FAIL " + e)
        return 1
    print("SSE41-FORMS PASS %d %d" % (checked, len(insns)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
