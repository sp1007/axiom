#!/usr/bin/env python3
"""T535 (E13.4): Verify x86-64 hardened binary exploit mitigations in COFF output.

Builds hardened_lir.ax as a COFF object at -O0 and -O1 with --hardened, disassembles
with GNU objdump, and verifies:
  * Intel CET: `endbr64` (`f3 0f 1e fa`) is the first instruction of every function;
  * KCFI: indirect_caller checks `mov -0x4(%r10),%r11d`, `cmp $imm,%r11d`, `je`, `ud2`, `call *%r10`;
  * Stack protector strong: `buffer_frame` loads canary from `%gs:0x14` into `%r11`, stores to
    stack in prologue, and reloads/compares + `ud2` in epilogue; `scalar_leaf` has NO `%gs:0x14` canary;
  * Stack-clash guard: `large_frame` (>= 4096 bytes) has 4096-byte page probe loop + `test %eax,(%rsp)`.

Usage: check_hardened_x64.py <compiler> <std_root> <test_dir> <tmp>
"""

import os
import re
import subprocess
import sys

SYM_RE = re.compile(r"^[0-9a-f]+ <([^>]+)>:\s*$")
INSN_RE = re.compile(r"^\s*[0-9a-f]+:\s+((?:[0-9a-f]{2} )+)\s*(\S+)\s*(.*)$")


def disasm(compiler, std_root, src, obj, flags):
    cmd = [compiler, "build", "--kind", "obj", "--std-root", std_root] + flags + ["-o", obj, src]
    r = subprocess.run(cmd, capture_output=True, timeout=600)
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
    if name in funcs:
        return funcs[name]
    pat = re.compile(r"(^|[^A-Za-z0-9_])" + re.escape(name) + r"($|[^A-Za-z0-9_])")
    hits = [s for s in funcs if s == name or pat.search(s)]
    if len(hits) != 1:
        raise RuntimeError("symbol for %s: %r" % (name, hits))
    return funcs[hits[0]]


def check_mode(compiler, std_root, src, tmp, opt_flags, tag):
    obj = os.path.join(tmp, f"hardened_{tag}.obj")
    funcs = disasm(compiler, std_root, src, obj, ["--hardened"] + opt_flags)

    for fname in ("scalar_leaf", "target_fn", "indirect_caller", "buffer_frame", "large_frame", "ax_main"):
        body = find_fn(funcs, fname)
        assert body and body[0][0] == ["f3", "0f", "1e", "fa"], (
            f"{tag} {fname}: expected endbr64 (f3 0f 1e fa) at entry, got {body[:2]}"
        )

    # KCFI check in indirect_caller: mov -0x4(%r10),%r11d; cmp $imm,%r11d; je; ud2; call *%r10
    ic = find_fn(funcs, "indirect_caller")
    found_kcfi = False
    for i in range(len(ic) - 4):
        if (ic[i][0] == ["45", "8b", "5a", "fc"]
                and ic[i + 1][1] == "cmp" and "%r11d" in ic[i + 1][2]
                and ic[i + 2][1] == "je"
                and ic[i + 3][1] == "ud2"
                and "call" in (ic[i + 4][1] + " " + ic[i + 4][2]) and "*%r10" in ic[i + 4][2]):
            found_kcfi = True
            break
    assert found_kcfi, f"{tag} indirect_caller: missing KCFI check sequence in {ic}"

    # Stack canary in buffer_frame: at least 2 GS:0x14 loads (prologue + epilogue) and ud2
    bf = find_fn(funcs, "buffer_frame")
    gs_loads = [ins for ins in bf if ins[0][:6] == ["65", "4c", "8b", "1c", "25", "14"]]
    ud2s = [ins for ins in bf if ins[1] == "ud2"]
    assert len(gs_loads) >= 2 and len(ud2s) >= 1, (
        f"{tag} buffer_frame: expected >=2 gs:0x14 loads and >=1 ud2, got gs={len(gs_loads)} ud2={len(ud2s)}"
    )

    # Scalar leaf should NOT have stack canary
    sl = find_fn(funcs, "scalar_leaf")
    sl_gs = [ins for ins in sl if ins[0][:6] == ["65", "4c", "8b", "1c", "25", "14"]]
    assert len(sl_gs) == 0, f"{tag} scalar_leaf: unexpected stack canary in leaf scalar fn"

    # Large frame (>= 4096 bytes) should have stack-clash page probe `test %eax,(%rsp)`
    lf = find_fn(funcs, "large_frame")
    probes = [ins for ins in lf if ins[1] == "test" and "(%rsp)" in ins[2]]
    assert len(probes) >= 2, f"{tag} large_frame: expected >=2 stack-clash probes, got {probes}"


def main():
    compiler, std_root, test_dir, tmp = sys.argv[1:5]
    src = os.path.join(test_dir, "hardened_lir.ax")
    check_mode(compiler, std_root, src, tmp, [], "o0")
    check_mode(compiler, std_root, src, tmp, ["-O1"], "o1")
    print("HARDENED-X64 PASS 2")


if __name__ == "__main__":
    main()
