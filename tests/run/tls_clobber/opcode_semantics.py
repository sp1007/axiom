#!/usr/bin/env python3
"""The opcode table of compiler/target/x64/frame.ax against the machine code it describes (T799l).

The register allocator and the peephole passes know an instruction only through that table: registers written, registers
read, effect on EFLAGS. A wrong entry is silent wrong code. This test encodes every opcode in every operand form
(`opcode_semantics.ax.in`, linked with the encoder and the table of this tree), decodes the bytes with GNU objdump, works
out from the decoded instructions what is really written and read, and requires the table to say so:

  * every register written is in the table's write set (a missing one is a clobbered value),
  * every register whose old value matters is in the read set; that includes a register of which only the low 1 or 2 bytes
    are written,
  * nothing is claimed to be written that is not, except by the opcodes in OVERCLAIM (a claimed write ends the life of the
    old value, so it lets the peephole passes delete the instruction that made it),
  * EFLAGS: read, always written, sometimes written and untouched are told apart.

An opcode that no form encodes, and a decoded instruction this file does not know, are errors.

usage: opcode_semantics.py <compiler> <tmp> <root> [--replace OLD NEW]...   (--replace edits the bundle: planted faults)
"""
import collections
import os
import pathlib
import re
import shutil
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
SEED_MODS = ["compiler.kernel.arena", "compiler.diag.format", "compiler.lir.lir", "compiler.obj.coff",
             "compiler.target.x64.encode", "compiler.target.x64.isel", "compiler.target.x64.frame"]

# Opcodes without machine code of their own in `x64_encode_mi_inst_obj`: ASSERT is expanded by the body emitter and ends
# every scan, COMPILER_BARRIER has no bytes, INLINE_ASM is checked by `opcode_table.py` (everything read and written).
NO_FORM = {"X64_MI_ASSERT", "X64_MI_COMPILER_BARRIER", "X64_MI_INLINE_ASM"}
# BSR leaves its destination alone when the source is 0; these two expansions have excluded that before the BSR.
BSR_OF_NONZERO = {"X64_MI_U128TOF": {1}, "X64_MI_CVTF16_TO_F32": {9}}
# Opcodes whose write set is a fixed scratch set and may name registers a given form does not touch.
OVERCLAIM = re.compile(r"X64_MI_(VEC_\w+|CALL|UDIV128|U128TOF|F2I128|CVTF16_TO_F32|CVTF32_TO_F16|CVTF64_TO_F16)$")

GPR = ["rax", "rcx", "rdx", "rbx", "rsp", "rbp", "rsi", "rdi"] + ["r%d" % i for i in range(8, 16)]
REG = {}  # name -> (number, size in bytes)
for _i, _n in enumerate(GPR):
    REG[_n] = (_i, 8)
    if _i < 8:
        REG["e" + _n[1:]] = (_i, 4)
        REG[_n[1:]] = (_i, 2)
    else:
        REG[_n + "d"], REG[_n + "w"], REG[_n + "b"] = (_i, 4), (_i, 2), (_i, 1)
for _i, _n in enumerate(["al", "cl", "dl", "bl", "spl", "bpl", "sil", "dil"]):
    REG[_n] = (_i, 1)
for _i, _n in enumerate(["ah", "ch", "dh", "bh"]):
    REG[_n] = (_i, 1)
for _i in range(16):
    REG["xmm%d" % _i] = (16 + _i, 16)
    REG["ymm%d" % _i] = (16 + _i, 32)
RAX, RCX, RDX, RSP = 0, 1, 2, 4
CALL_WRITES = {0, 1, 2, 8, 9, 10, 11} | set(range(16, 22))

W = set("""mov movabs lea movzx movsx movsxd movaps movups movapd movupd movdqa movdqu movd movq lzcnt tzcnt popcnt
pshufd sqrtps sqrtpd cvtdq2ps cvttsd2si cvttss2si pmovmskb pextrw pextrb pextrd pextrq roundps roundpd
movntps movntpd movntdq pmovsxbw pmovsxbd pmovsxbq pmovsxwd pmovsxwq pmovsxdq pmovzxbw pmovzxbd pmovzxbq pmovzxwd
pmovzxwq pmovzxdq""".split())
# These keep upper lanes of the destination that nothing ever uses (the value is a scalar or the low half of a vector).
W_SCALAR = set("movhlps cvtsi2sd cvtsi2ss cvtss2sd cvtsd2ss sqrtss sqrtsd".split())
RW = set("""add sub and or xor adc sbb shl shr sar neg not bswap shld shrd bsr bsf addss addsd subss subsd mulss mulsd divss
divsd addps addpd subps subpd mulps mulpd divps divpd minps minpd maxps maxpd andps andpd xorps xorpd
pand por pxor pandn paddb paddw paddd paddq psubb psubw psubd psubq pmullw pmulld pmuludq pcmpeqb pcmpeqw pcmpeqd pcmpeqq
pcmpgtb pcmpgtw pcmpgtd shufps shufpd punpcklbw punpcklwd punpckldq punpcklqdq punpckhbw punpckhwd punpckhdq punpckhqdq
packsswb packssdw psllw pslld psllq psrlw psrld psrlq psraw psrad psrldq pslldq pinsrw pinsrb pinsrd pinsrq
unpckhpd paddsb paddsw paddusb paddusw psubsb psubsw psubusb psubusw pminub pmaxub pminsw pmaxsw pminsb pmaxsb pminsd
pmaxsd pminuw pmaxuw pminud pmaxud pblendvb blendvps blendvpd""".split())
SAME_REG_IS_CONSTANT = set("xor pxor xorps xorpd pcmpeqb pcmpeqw pcmpeqd pcmpeqq pcmpgtb psubb psubd vpxor vpcmpeqd".split())
READ = set("cmp test ucomiss ucomisd ptest prefetchnta prefetcht0 prefetcht1 prefetcht2 push".split())
VEX_RW = re.compile(r"vfmadd213p[sd]$")
VEX_W = set("""vmovaps vmovups vmovupd vmovdqa vmovdqu vmovd vmovq vpbroadcastb vpbroadcastw vpbroadcastd vpbroadcastq
vbroadcastss vbroadcastsd vinserti128 vextracti128 vperm2i128 vpermd vpermq vpand vpor vpxor vpandn vaddps vaddpd vsubps
vsubpd vmulps vmulpd vdivps vdivpd vpaddb vpaddw vpaddd vpaddq vpsubb vpsubw vpsubd vpsubq vpmullw vpmulld vpsllvd vpsllvq
vpsrlvd vpsrlvq vpsravd vpminsb vpmaxsb vpminub vpmaxub vpminsw vpmaxsw vpminuw vpmaxuw vpminsd vpmaxsd vpminud vpmaxud
vpaddsb vpaddsw vpaddusb vpaddusw vpsubsb vpsubsw vpsubusb vpsubusw vsqrtps vsqrtpd vpcmpeqd vpcmpgtb vxorps vxorpd vandps
vandpd vpabsb vpabsw vpabsd vroundps vroundpd vpmovsxbw vpmovsxbd vpmovsxbq vblendvps vblendvpd vpblendvb
vpmovmskb""".split())
NOTHING = set("""mfence sfence lfence pause endbr64 nop ud2 vzeroupper fld fstp fprem fxch fdivp fmul fild fadd""".split())
FLAGS_WRITTEN = set("""add sub and or xor adc sbb neg cmp test ucomiss ucomisd ptest mul imul div idiv bsr bsf lzcnt tzcnt
popcnt cmpxchg xadd sahf""".split())
FLAG_READERS = re.compile(r"(j(?!mp)|set|cmov)[a-z]+$")


class Inst:
    def __init__(self, at, size, text):
        self.at, self.end, self.text = at, at + size, text
        self.reads, self.writes, self.partial = set(), set(), set()
        self.low_byte = set()  # registers of which only bits 0..7 are read
        self.f_read, self.f_write, self.f_maybe = False, False, False
        self.next = [self.end]
        self.pure = False  # writes nothing but registers
        self.decode()

    def mem_regs(self, op):
        body = op[op.index("[") + 1:op.index("]")]
        return {REG[t][0] for t in re.findall(r"[a-z][a-z0-9]*", body) if t in REG}

    def decode(self):
        text = re.sub(r"\s+", " ", self.text.split("#")[0].strip())
        words = text.split(" ")
        while words[0] in ("lock", "rex", "notrack", "data16") or words[0].startswith("rex."):
            words.pop(0)
        m, rest = words[0], " ".join(words[1:])
        ops = [o.strip() for o in re.split(r",(?![^\[]*\])", rest)] if rest else []
        reg = [REG.get(o) for o in ops]
        mem = [("[" in o) for o in ops]
        for o, is_mem in zip(ops, mem):
            if is_mem:
                self.reads |= self.mem_regs(o)

        def read(k):
            if k < len(ops) and reg[k]:
                self.reads.add(reg[k][0])

        def write(k):
            if reg[k]:
                n, size = reg[k]
                self.writes.add(n)
                if size <= 2:
                    self.partial.add(n)

        if FLAG_READERS.match(m):
            self.f_read = True
        if m in FLAGS_WRITTEN:
            self.f_write = True
        if m in ("shl", "shr", "sar", "shld", "shrd"):
            count = ops[-1]
            if count == "cl":
                self.f_maybe = True
            elif int(count, 0) & 63:
                self.f_write = True
        if m in ("adc", "sbb"):
            self.f_read = True

        if m in ("ret", "ud2"):
            self.next = []
        elif m == "jmp":
            self.next = [int(ops[0], 16)]
        elif re.match(r"j[a-z]+$", m):
            self.next = [self.end, int(ops[0], 16)]
        elif m == "call":
            read(0)
            self.writes |= CALL_WRITES
            self.f_write = True
        elif re.match(r"set[a-z]+$", m):
            write(0)
        elif re.match(r"cmov[a-z]+$", m):
            read(0), read(1), write(0)
        elif m in ("mul", "div", "idiv") or (m == "imul" and len(ops) == 1):
            read(0)
            self.reads |= {RAX} if m in ("mul", "imul") else {RAX, RDX}
            self.writes |= {RAX, RDX}
        elif m == "cqo":
            self.reads.add(RAX)
            self.writes.add(RDX)
        elif m == "imul":
            write(0), read(1)
            if len(ops) == 2:
                read(0)
        elif m == "cmpxchg":
            read(1)
            self.reads.add(RAX)
            self.writes.add(RAX)
            if reg[0]:
                read(0), write(0)
        elif m in ("xadd", "xchg"):
            read(0), read(1), write(0), write(1)
        elif m == "push":
            read(0)
        elif m == "pop":
            write(0)
        elif m == "fnstsw":
            write(0)
        elif m == "sahf":
            self.reads.add(RAX)
        elif re.match(r"cmp\w*p[sd]$", m) and m != "cmp":
            read(0), read(1), write(0)
        elif m in ("movss", "movsd"):
            write(0), read(1)
            if reg[0] and reg[1]:
                read(0)
        elif re.match(r"vgatherdp[sd]$", m):  # dst (passthrough) and mask are both read and written
            read(0), read(2), write(0), write(2)
        elif VEX_RW.match(m):
            read(0), read(1), read(2), write(0)
        elif m in W or m in W_SCALAR or m in VEX_W:
            write(0)
            same = m in SAME_REG_IS_CONSTANT and len(ops) == 3 and ops[1] == ops[2]
            if not same:
                for k in range(1, len(ops)):
                    read(k)
        elif m in RW:
            write(0)
            self.pure = bool(reg[0]) and reg[0][0] >= 16
            same = m in SAME_REG_IS_CONSTANT and len(ops) == 2 and ops[0] == ops[1]
            if m == "and" and reg[0] and re.match(r"0x[0-9a-f]+$", ops[1]) and int(ops[1], 16) <= 255:
                self.low_byte.add(reg[0][0])
            if not same:
                for k in range(len(ops)):
                    read(k)
            if m in ("pblendvb", "blendvps", "blendvpd"):
                self.reads.add(16)
        elif m in READ:
            for k in range(len(ops)):
                read(k)
        elif m not in NOTHING:
            sys.exit("opcode semantics: unknown instruction `%s` (%s)" % (self.text, m))


def analyse(insts, end):
    """(registers written, registers read, EFLAGS read, written on every path, written on some path)."""
    by_at = {i.at: i for i in insts}
    written = set().union(*[i.writes for i in insts])
    # A register-only instruction whose result is overwritten before any use needs none of its operands.
    needed, changed = {i.at: set() for i in insts}, True
    while changed:
        changed = False
        for i in reversed(insts):
            out = set().union(*[needed[n] if n in by_at else written for n in i.next]) if i.next else set()
            i.dead = i.pure and not (i.writes & out)
            new = out if i.dead else (out - (i.writes - i.partial)) | i.reads | i.partial
            if new != needed[i.at]:
                needed[i.at], changed = new, True
    for i in insts:
        if i.dead:
            i.reads, i.partial = set(), set()
    live = {i.at: set() for i in insts}
    flag_live = {i.at: False for i in insts}
    must = {i.at: True for i in insts}  # EFLAGS written on every path from here to the end
    changed = True
    while changed:
        changed = False
        for i in reversed(insts):
            out, fl, mu = set(), False, True
            for n in i.next:
                if n in by_at:
                    out |= live[n]
                    fl |= flag_live[n]
                    mu &= must[n]
                else:
                    mu = False
            part = {x for x in i.partial if not all(n in by_at and x in by_at[n].low_byte for n in i.next)}
            new = (out - (i.writes - part)) | i.reads | part
            nf = i.f_read or (fl and not i.f_write)
            nm = i.f_write or mu
            if new != live[i.at] or nf != flag_live[i.at] or nm != must[i.at]:
                live[i.at], flag_live[i.at], must[i.at] = new, nf, nm
                changed = True
    first = insts[0].at
    return written, live[first], flag_live[first], must[first], any(i.f_write or i.f_maybe for i in insts)


def names(regs):
    return " ".join(GPR[r].upper() if r < 16 else "XMM%d" % (r - 16) for r in sorted(regs)) or "-"


def bits(mask):
    return {r for r in range(32) if mask >> r & 1}


def opcode_names(root):
    out = {}
    for f in ("encode.ax", "isel.ax"):
        src = (root / "compiler" / "target" / "x64" / f).read_text(encoding="utf-8")
        for m in re.finditer(r"^pub const (X64_MI_\w+): u32 = (\d+)u32;", src, re.M):
            out[int(m.group(2))] = m.group(1)
    return out


def disassemble(tmp, blob):
    objdump = shutil.which("objdump")
    if not objdump:
        sys.exit("opcode semantics: GNU objdump is not in PATH")
    raw = tmp / "forms.bin"
    raw.write_bytes(blob)
    txt = subprocess.run([objdump, "-D", "-w", "-b", "binary", "-m", "i386:x86-64", "-M", "intel", str(raw)],
                         capture_output=True, text=True, check=True).stdout
    out = []
    for line in txt.splitlines():
        p = line.split("\t")
        if len(p) >= 3 and p[0].strip().endswith(":"):
            out.append((int(p[0].strip()[:-1], 16), len(p[1].split()), p[2].strip()))
    return out


def check(root, tmp, lines):
    names_of = opcode_names(root)
    forms, blob = [], bytearray()
    for line in lines:
        kind, opc, size, form, wr, rd, fl, hx = line.split(" ")
        code = bytes((ord(hx[k]) - 97) << 4 | (ord(hx[k + 1]) - 97) for k in range(0, len(hx), 2))
        forms.append((kind, int(opc), int(size), form, int(wr), int(rd), int(fl), len(blob), len(blob) + len(code)))
        blob += code
    dis = disassemble(tmp, bytes(blob))
    at = {a: k for k, (a, _, _) in enumerate(dis)}
    errors, seen = [], collections.Counter()
    for kind, opc, size, form, wr, rd, fl, beg, end in forms:
        name = names_of.get(opc, "opcode %d" % opc)
        seen[name] += 1
        if beg not in at:
            errors.append("%s: the bytes of the form before it do not end where it starts" % name)
            break
        insts, k = [], at[beg]
        while k < len(dis) and dis[k][0] < end:
            insts.append(Inst(*dis[k]))
            k += 1
        written, read, f_read, f_must, f_any = analyse(insts, end)
        written.discard(RSP)
        read.discard(RSP)
        read -= BSR_OF_NONZERO.get(name, set())
        said_w, said_r = bits(wr) - {RSP}, bits(rd) - {RSP}
        bad = []
        if name == "X64_MI_RET":  # the epilogue restores registers and leaves; RAX and XMM0 are the result
            written, read = set(), {RAX, 16}
            f_must = f_any = True
        if name == "X64_MI_CALL":
            said_r |= read & {RCX, RDX, 8, 9, 16, 17, 18, 19}
        if written - said_w:
            bad.append("writes %s, not in the table" % names(written - said_w))
        if read - said_r:
            bad.append("reads %s, not in the table" % names(read - said_r))
        if said_w - written and not OVERCLAIM.match(name):
            bad.append("the table says it writes %s, it does not" % names(said_w - written))
        if kind == "E":  # EFLAGS: 1 written, 2 read, 3 untouched, 4 destroyed, 5 read and written, 6 written in some forms
            if f_read and fl not in (2, 5):
                bad.append("reads EFLAGS, the table says effect %d" % fl)
            if f_any and fl not in (1, 4, 5, 6):
                bad.append("writes EFLAGS, the table says effect %d" % fl)
            if not f_must and fl in (1, 4):
                bad.append("does not write EFLAGS on every path, the table says effect %d" % fl)
        if bad:
            errors.append("%s size %d (%s) [%s]: %s" % (name, size, form, "; ".join(re.sub(r"\s+", " ", i.text) for i in insts[:6]),
                                                       "; ".join(bad)))
    for opc, name in sorted(names_of.items()):
        if (name in seen) == (name in NO_FORM):
            errors.append("%s: %s" % (name, "encodes now, remove it from NO_FORM" if name in seen else "no operand form encodes"))
    return errors, len(forms), len(seen)


def main():
    compiler, tmp, root = sys.argv[1], pathlib.Path(sys.argv[2]).resolve(), pathlib.Path(sys.argv[3]).resolve()
    tmp.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(root / "tests" / "selfhost"))
    import bundle_common as bc
    text = bc.assemble_template_bundle(str(HERE / "opcode_semantics.ax.in"), SEED_MODS, include_std_sys=True, root=str(root))
    rest = sys.argv[4:]
    while rest:
        if rest[0] != "--replace" or text.count(rest[1]) < 1:
            sys.exit("opcode semantics: --replace text not found: %r" % rest[:2])
        text, rest = text.replace(rest[1], rest[2]), rest[3:]
    src, exe = tmp / "opcode_semantics.ax", tmp / ("opcode_semantics" + (".exe" if os.name == "nt" else ""))
    src.write_text(text, encoding="utf-8", newline="\n")
    r = subprocess.run([compiler, "build", "-O1", "--stack-reserve=67108864", "-o", str(exe), str(src)], cwd=str(root),
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode:
        sys.exit("opcode semantics: build failed (%d)\n%s" % (r.returncode, (r.stdout + r.stderr)[-4000:]))
    r = subprocess.run([str(exe)], cwd=str(tmp), capture_output=True, text=True)
    lines = r.stdout.splitlines()
    if r.returncode or not lines or lines[-1] != "END":
        sys.exit("opcode semantics: the encoder run failed (%d) %s" % (r.returncode, r.stderr[-500:]))
    (tmp / "forms.txt").write_text(r.stdout, encoding="utf-8")
    errors, forms, opcodes = check(root, tmp, lines[:-1])
    if errors:
        print("\n".join(errors[:60]))
        print("opcode semantics: %d of %d forms disagree with the table" % (len(errors), forms))
        sys.exit(1)
    print("opcode semantics: OK (%d opcodes, %s forms)" % (opcodes, "at least 3000" if forms >= 3000 else forms))


if __name__ == "__main__":
    main()
