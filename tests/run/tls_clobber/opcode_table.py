"""Every `X64_MI_*` opcode must be classified in compiler/target/x64/frame.ax (T799k).

The register allocator and the peephole passes know an instruction only through `mi_inst_phys_def_mask`,
`mi_inst_phys_read_mask` and `x64_mi_flags_effect`. An opcode that is not named there is treated as writing and reading
everything (safe, but slow and never intended), so a new opcode must be added to each of them. Whether the entries are
right is the subject of opcode_semantics.py; `NO_FORM` lists the opcodes that test cannot encode.
"""
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]
X64 = ROOT / "compiler" / "target" / "x64"


def read(name):
    return (X64 / name).read_text(encoding="utf-8")


def function(src, name):
    m = re.search(r"^(?:pub )?fn %s\(.*?^}$" % name, src, re.M | re.S)
    if not m:
        sys.exit("opcode table: function %s not found" % name)
    return re.sub(r"//[^\n]*", "", m.group(0))


def main():
    opcodes = {}
    for f in ("encode.ax", "isel.ax"):
        for m in re.finditer(r"^pub const (X64_MI_\w+): u32 = (\d+)u32;", read(f), re.M):
            opcodes[m.group(1)] = int(m.group(2))
    if len(opcodes) < 80 or len(set(opcodes.values())) != len(opcodes):
        sys.exit("opcode table: could not read the opcode constants (%d found)" % len(opcodes))

    frame = read("frame.ax")
    ranges = {}
    for helper in ("mi_is_i128_opcode", "mi_is_float_opcode", "mi_is_vec_opcode"):
        lo, hi = re.findall(r"X64_MI_\w+", function(frame, helper))[:2]
        ranges[helper] = {n for n, v in opcodes.items() if opcodes[lo] <= v <= opcodes[hi]}

    def named(*functions):
        out = set()
        for name in functions:
            body = function(frame, name)
            out |= set(re.findall(r"X64_MI_\w+", body))
            for helper, members in ranges.items():
                if helper + "(opc)" in body:
                    out |= members
        return out

    tables = {
        "registers written (mi_inst_phys_def_mask)": named("mi_inst_phys_def_mask", "mi_opcode_has_no_reg_def"),
        "registers read (mi_inst_phys_read_mask)": named("mi_inst_phys_read_mask", "mi_opcode_has_no_reg_use"),
        "EFLAGS (x64_mi_flags_effect)": named("x64_mi_flags_effect"),
    }
    missing = ["%s (%d) not in %s" % (n, v, t)
               for t, have in tables.items() for n, v in sorted(opcodes.items(), key=lambda kv: kv[1]) if n not in have]
    if "X64_ALL_REGS_MASK" not in function(frame, "mi_inst_phys_def_mask"):
        missing.append("mi_inst_phys_def_mask: an unknown opcode no longer writes everything")
    if "X64_ALL_REGS_MASK" not in function(frame, "mi_inst_phys_read_mask"):
        missing.append("mi_inst_phys_read_mask: an unknown opcode no longer reads everything")
    for name in ("mi_inst_phys_use_mask", "peep_inst_phys_use_mask"):
        if "mi_inst_phys_read_mask(" not in function(frame, name):
            missing.append("%s: does not use the table mi_inst_phys_read_mask" % name)
    if missing:
        print("\n".join(missing))
        sys.exit(1)
    print("opcode table: OK (%d opcodes)" % len(opcodes))


if __name__ == "__main__":
    main()
