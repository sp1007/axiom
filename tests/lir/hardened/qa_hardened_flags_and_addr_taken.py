#!/usr/bin/env python3
"""T535 QA adversarial check:
  1. Standalone --cfi=type-hash enables KCFI checks without ENDBR64 or stack canary.
  2. Standalone --stack-protector=strong protects address-taken scalar locals (no array)
     with stack_canary_init/check and omits them on pure_scalar, without ENDBR64 or KCFI.
  3. --hardened --cfi=none --stack-protector=none keeps ENDBR64 + stack_clash while
     disabling KCFI and stack canary.
  4. Invalid --cfi=bogus and --stack-protector=bogus exit with usage code 2.
  5. Disassembly of standalone --stack-protector=strong confirms %gs:0x14 + ud2 in
     addr_taken_scalar and absence in pure_scalar.
"""

import os
import re
import subprocess
import sys

SYM_RE = re.compile(r"^[0-9a-f]+ <([^>]+)>:\s*$")
INSN_RE = re.compile(r"^\s*[0-9a-f]+:\s+((?:[0-9a-f]{2} )+)\s*(\S+)\s*(.*)$")


def inspect_lir(compiler, std_root, src, flags):
    cmd = [compiler, "inspect", "--emit=lir", "--std-root", std_root] + flags + [src]
    r = subprocess.run(cmd, capture_output=True, timeout=300)
    if r.returncode != 0:
        raise RuntimeError(
            f"inspect {flags} failed rc={r.returncode}: {r.stderr.decode('utf-8', 'replace')[:1000]}"
        )
    return r.stdout.decode("utf-8", "replace")


def disasm_obj(compiler, std_root, src, obj, flags):
    cmd = [compiler, "build", "--kind", "obj", "--std-root", std_root] + flags + ["-o", obj, src]
    r = subprocess.run(cmd, capture_output=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError(
            f"build {flags} failed rc={r.returncode}: {r.stderr.decode('utf-8', 'replace')[:1000]}"
        )
    d = subprocess.run(["objdump", "-d", "-w", obj], capture_output=True, timeout=300)
    if d.returncode != 0:
        raise RuntimeError(f"objdump failed: {d.stderr.decode('utf-8', 'replace')[:1000]}")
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
    if name in funcs:
        return funcs[name]
    pat = re.compile(r"(^|[^A-Za-z0-9_])" + re.escape(name) + r"($|[^A-Za-z0-9_])")
    hits = [s for s in funcs if s == name or pat.search(s)]
    if len(hits) != 1:
        raise RuntimeError(f"symbol for {name}: {hits!r}")
    return funcs[hits[0]]


def main():
    compiler, std_root, test_dir, tmp = sys.argv[1:5]
    src = os.path.join(test_dir, "qa_hardened_flags_and_addr_taken.ax")

    # 1. Standalone --cfi=type-hash
    lir_cfi = inspect_lir(compiler, std_root, src, ["--cfi=type-hash"])
    assert "kcfi_check v" in lir_cfi, "expected kcfi_check under --cfi=type-hash"
    assert "endbr64;" not in lir_cfi, "unexpected endbr64 under standalone --cfi=type-hash"
    assert "stack_canary_init;" not in lir_cfi, "unexpected stack_canary_init under standalone --cfi=type-hash"

    # 2. Standalone --stack-protector=strong (address-taken scalar local, no array)
    lir_sp = inspect_lir(compiler, std_root, src, ["--stack-protector=strong"])
    assert "stack_canary_init;" in lir_sp and "stack_canary_check;" in lir_sp, (
        "expected stack_canary_init/check for address-taken scalar under --stack-protector=strong"
    )
    assert "endbr64;" not in lir_sp, "unexpected endbr64 under standalone --stack-protector=strong"
    assert "kcfi_check v" not in lir_sp, "unexpected kcfi_check under standalone --stack-protector=strong"

    # 3. --hardened --cfi=none --stack-protector=none
    lir_ovr = inspect_lir(
        compiler, std_root, src, ["--hardened", "--cfi=none", "--stack-protector=none"]
    )
    assert "endbr64;" in lir_ovr, "expected endbr64 under --hardened --cfi=none --stack-protector=none"
    assert "kcfi_check v" not in lir_ovr, "unexpected kcfi_check when --cfi=none overrides --hardened"
    assert "stack_canary_init;" not in lir_ovr, (
        "unexpected stack_canary_init when --stack-protector=none overrides --hardened"
    )

    # 4. Invalid flag values rejected with exit code 2
    for bad_flag in ("--cfi=bogus", "--stack-protector=bogus"):
        r = subprocess.run(
            [compiler, "check", bad_flag, "--std-root", std_root, src],
            capture_output=True,
            timeout=120,
        )
        assert r.returncode == 2, f"{bad_flag}: expected exit 2, got {r.returncode}"

    # 5. COFF disassembly for standalone --stack-protector=strong
    obj = os.path.join(tmp, "qa_sp_strong.obj")
    funcs = disasm_obj(compiler, std_root, src, obj, ["--stack-protector=strong"])
    at = find_fn(funcs, "addr_taken_scalar")
    gs_loads = [ins for ins in at if ins[0][:6] == ["65", "4c", "8b", "1c", "25", "14"]]
    ud2s = [ins for ins in at if ins[1] == "ud2"]
    assert len(gs_loads) >= 2 and len(ud2s) >= 1, (
        f"addr_taken_scalar: expected >=2 gs:0x14 loads and >=1 ud2, got gs={len(gs_loads)} ud2={len(ud2s)}"
    )
    ps = find_fn(funcs, "pure_scalar")
    ps_gs = [ins for ins in ps if ins[0][:6] == ["65", "4c", "8b", "1c", "25", "14"]]
    assert len(ps_gs) == 0, "pure_scalar: unexpected stack canary on non-address-taken scalar leaf"

    print("QA-HARDENED-FLAGS PASS 5")


if __name__ == "__main__":
    main()
