#!/usr/bin/env python3
"""T785 (ADR-0064 D7/D8, SPEC-27 section 5 item 2): range-checked relocation patching in the Axiom linker.

usage: reloc_range_oracle.py <axiomc> <tmp_dir> <repo_root>

Objects come from `tools/gen_coff_obj.py` (a `.text` `main` with a REL32 `lea` to `far_sym` and a REL32 load of an
ADDR32NB record; `far_sym` sits inside a huge uninitialised section, so no large file is ever written). Cases:

  1. target 2.5 GiB away            -> `AX_LINK_RELOC_OUT_OF_RANGE` (symbol, section, offset, type, value exact), no exe.
  2. target 2 GiB - 64 KiB away     -> links; the REL32 displacement and the ADDR32NB value in the written image are
                                       checked byte by byte (a truncating linker would write other bytes).
     target 1.5 GiB away            -> links AND RUNS: the exit code is 0x5A only if the REL32 displacement and the
                                       ADDR32NB record resolve to the same address.
  3. an unreferenced `.zbss` of 3 GiB -> `AX_LINK_IMAGE_TOO_LARGE` (every relocation fits, the image does not);
     a section of ~4 GiB (RVAs no longer fit 32 bits) -> `AX_LINK_IMAGE_TOO_LARGE` before anything is patched.
  4. PE header pin: default `SizeOfStackReserve` = 0x100000 and `SizeOfStackCommit` = 0x1000 (ADR-0064 D8, ADR-0003) for
     an ordinary build and for the object-only link, and `--stack-reserve 8388608` -> 0x800000.

Why the runnable displacement is 1.5 GiB and not 2 GiB - 64 KiB: the images are linked at the fixed base
0x140000000 without a base-relocation table, and on the test machines the Windows loader refuses an image larger than
about 1.85 GiB at that base ("not a valid Win32 application", observed for every size above 0x76FFFFFF with the
pre-T785 linker too), so the image of case 2a is verified statically instead. Python 3 standard library only.
"""

import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

EXIT_OK = 0x5A
EXIT_NOREF = 7

MIB = 1 << 20
GIB = 1 << 30


class OracleError(Exception):
    pass


def expect(cond, msg):
    if not cond:
        raise OracleError(msg)


def run(cmd, timeout=600):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


class Pe:
    """Minimal independent PE32+ reader."""

    def __init__(self, data):
        self.data = data
        expect(data[:2] == b"MZ", "not a PE image")
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        expect(data[pe:pe + 4] == b"PE\0\0", "bad PE signature")
        nsec = struct.unpack_from("<H", data, pe + 6)[0]
        opt_size = struct.unpack_from("<H", data, pe + 20)[0]
        self.opt = pe + 24
        expect(struct.unpack_from("<H", data, self.opt)[0] == 0x20B, "not PE32+")
        self.size_of_image = struct.unpack_from("<I", data, self.opt + 56)[0]
        self.stack_reserve = struct.unpack_from("<Q", data, self.opt + 72)[0]
        self.stack_commit = struct.unpack_from("<Q", data, self.opt + 80)[0]
        self.sections = {}
        off = self.opt + opt_size
        for i in range(nsec):
            name, vsize, rva, rsize, rptr = struct.unpack_from("<8sIIII", data, off + 40 * i)
            self.sections[name.rstrip(b"\0").decode("ascii")] = (rva, vsize, rptr, rsize)

    def u32(self, section, offset):
        rva, vsize, rptr, rsize = self.sections[section]
        return struct.unpack_from("<I", self.data, rptr + offset)[0]

    def i32(self, section, offset):
        rva, vsize, rptr, rsize = self.sections[section]
        return struct.unpack_from("<i", self.data, rptr + offset)[0]


def link_json(compiler, std_args, out_exe, objs):
    if os.path.exists(out_exe):
        os.remove(out_exe)
    rc, out, err = run([compiler, "build", "--json"] + std_args + ["-o", str(out_exe)] + [str(o) for o in objs])
    return rc, out, err


def first_diag(err, code):
    try:
        doc = json.loads(err)
    except ValueError:
        raise OracleError("stderr is not the JSON diagnostics document:\n%s" % err[:1500])
    diags = doc.get("diagnostics", [])
    expect(diags, "no diagnostics in:\n%s" % err[:1500])
    d = diags[0]
    expect(d["code"] == code, "expected %s first, got %s: %s" % (code, d["code"], d.get("message")))
    return d


def main(argv):
    compiler = str(Path(argv[1]).resolve())
    tmp_root = Path(argv[2])
    root = Path(argv[3]).resolve()
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="reloc-range-", dir=str(tmp_root)))
    gen = str(root / "tools" / "gen_coff_obj.py")
    std_args = ["--std-root", str(root / "std")] if (root / "std").is_dir() else []

    def make_obj(name, *gen_args):
        p = tmp / name
        rc, out, err = run([sys.executable, gen, str(p)] + [str(a) for a in gen_args])
        expect(rc == 0, "gen_coff_obj failed: %s %s" % (out, err))
        expect(p.stat().st_size < 1024, "object %s is not small (%d bytes)" % (name, p.stat().st_size))
        return p

    try:
        # ---- 1. target 2.5 GiB away: exact diagnostic, no output file
        far = 0xA0000000
        obj1 = make_obj("far.obj", "--bss-size", far + 16, "--target-offset", far)
        exe1 = tmp / "far.exe"
        rc, out, err = link_json(compiler, std_args, exe1, [obj1])
        expect(rc != 0, "case 1: a REL32 to a target 2.5 GiB away linked (rc=0); the displacement was truncated silently")
        expect(not exe1.exists(), "case 1: an output file was written for an out-of-range relocation")
        d = first_diag(err, "AX_LINK_RELOC_OUT_OF_RANGE")
        data = d["data"]
        text_rva, bss_rva = 0x1000, 0x3000   # canonical order .text, .rdata, .bss; one page each
        reloc_off = 3                        # `lea rax,[rip+far_sym]`: the REL32 field is at +3 of `main`
        want_val = (bss_rva + far) - (text_rva + reloc_off) - 4
        expect(want_val > 0x7FFFFFFF, "oracle bug: case 1 displacement is not out of range")
        expect(data.get("symbol") == "far_sym", "case 1: symbol %r" % data.get("symbol"))
        expect(data.get("section") == ".text", "case 1: section %r" % data.get("section"))
        expect(data.get("offset") == reloc_off, "case 1: offset %r, expected %d" % (data.get("offset"), reloc_off))
        expect(data.get("type") == 4, "case 1: type %r, expected 4 (IMAGE_REL_AMD64_REL32)" % data.get("type"))
        expect(data.get("value") == want_val, "case 1: value %r, expected %d" % (data.get("value"), want_val))
        msg = d["message"]
        for need in ("relocation out of range", "far_sym", "'.text'", "offset 3", str(want_val), "signed 32-bit"):
            expect(need in msg, "case 1: message lacks %r: %s" % (need, msg))

        # ---- 2a. target 2 GiB - 64 KiB away: links, bytes verified (not runnable at this size, see the docstring)
        near = 0x7FFF0000
        obj2 = make_obj("near.obj", "--bss-size", near + 16, "--target-offset", near)
        exe2 = tmp / "near.exe"
        rc, out, err = link_json(compiler, std_args, exe2, [obj2])
        expect(rc == 0 and exe2.exists(), "case 2a: link failed although every relocation fits:\n%s" % err[:1500])
        pe = Pe(exe2.read_bytes())
        expect(pe.size_of_image <= 0x80000000, "case 2a: SizeOfImage 0x%X is above 2 GiB" % pe.size_of_image)
        t_rva = pe.sections[".text"][0]
        b_rva = pe.sections[".bss"][0]
        r_rva = pe.sections[".rdata"][0]
        far_rva = b_rva + near
        want = far_rva - (t_rva + 3) - 4
        expect(0x7FF00000 < want <= 0x7FFFFFFF, "case 2a: displacement 0x%X is not near 2 GiB" % want)
        got = pe.i32(".text", 3)
        expect(got == want, "case 2a: REL32 field 0x%X, expected 0x%X" % (got & 0xFFFFFFFF, want))
        got_nb = pe.u32(".rdata", 0)
        expect(got_nb == far_rva, "case 2a: ADDR32NB field 0x%X, expected 0x%X" % (got_nb, far_rva))
        expect(r_rva < b_rva, "case 2a: unexpected section order")

        # ---- 2b. target 1.5 GiB away: links and runs, exit code 0x5A proves the relocated bytes
        mid = 0x60000000
        obj3 = make_obj("mid.obj", "--bss-size", mid + 16, "--target-offset", mid)
        exe3 = tmp / "mid.exe"
        rc, out, err = link_json(compiler, std_args, exe3, [obj3])
        expect(rc == 0 and exe3.exists(), "case 2b: link failed:\n%s" % err[:1500])
        try:
            pr = subprocess.run([str(exe3)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=120)
        except OSError as e:
            raise OracleError("case 2b: the 1.5 GiB image does not start: %s" % e)
        expect(pr.returncode == EXIT_OK, "case 2b: exit code %d, expected %d (relocated bytes wrong)" % (pr.returncode, EXIT_OK))

        # ---- 3. image too large
        obj4 = make_obj("big.obj", "--mode", "noref", "--bss-name", ".zbss", "--bss-size", 3 * GIB)
        exe4 = tmp / "big.exe"
        rc, out, err = link_json(compiler, std_args, exe4, [obj4])
        expect(rc != 0, "case 3: a 3 GiB image linked (rc=0)")
        expect(not exe4.exists(), "case 3: an output file was written for an oversized image")
        d = first_diag(err, "AX_LINK_IMAGE_TOO_LARGE")
        size = d["data"].get("size_of_image")
        expect(isinstance(size, int) and 3 * GIB <= size < 3 * GIB + 16 * MIB, "case 3: size_of_image %r" % size)
        expect(d["data"].get("limit") == 0x80000000, "case 3: limit %r" % d["data"].get("limit"))
        expect("image too large" in d["message"] and str(size) in d["message"] and "2147483648" in d["message"],
               "case 3: message %r" % d["message"])

        obj5 = make_obj("huge.obj", "--mode", "noref", "--bss-name", ".zbss", "--bss-size", 0xFFFFFFF0)
        exe5 = tmp / "huge.exe"
        rc, out, err = link_json(compiler, std_args, exe5, [obj5])
        expect(rc != 0 and not exe5.exists(), "case 3b: a ~4 GiB image linked or was written (rc=%d)" % rc)
        d = first_diag(err, "AX_LINK_IMAGE_TOO_LARGE")
        # The JSON writer prints integer data as u32 (compiler/diag/json.ax), so the full 64-bit size is read from the message.
        m = re.search(r"SizeOfImage (\d+) bytes", d["message"])
        expect(m is not None and int(m.group(1)) >= 1 << 32, "case 3b: message %r" % d["message"])

        # ---- 4. stack reserve / commit pin (ADR-0064 D8)
        app = tmp / "app.ax"
        app.write_text("module app\n\npub fn main() -> i32 {\n    return 3;\n}\n", encoding="utf-8", newline="\n")
        exe_def = tmp / "app_default.exe"
        rc, out, err = run([compiler, "build"] + std_args + ["-o", str(exe_def), str(app)])
        expect(rc == 0, "case 4: build failed:\n%s%s" % (out, err))
        pe = Pe(exe_def.read_bytes())
        expect(pe.stack_reserve == 0x100000, "case 4: default SizeOfStackReserve 0x%X" % pe.stack_reserve)
        expect(pe.stack_commit == 0x1000, "case 4: default SizeOfStackCommit 0x%X" % pe.stack_commit)
        exe_8m = tmp / "app_8m.exe"
        rc, out, err = run([compiler, "build", "--stack-reserve", "8388608"] + std_args + ["-o", str(exe_8m), str(app)])
        expect(rc == 0, "case 4: --stack-reserve build failed:\n%s%s" % (out, err))
        pe = Pe(exe_8m.read_bytes())
        expect(pe.stack_reserve == 0x800000, "case 4: --stack-reserve 8388608 gave 0x%X" % pe.stack_reserve)
        expect(pe.stack_commit == 0x1000, "case 4: commit with --stack-reserve 0x%X" % pe.stack_commit)
        # the object-only link path (no Axiom source) pins the same defaults
        obj6 = make_obj("small.obj", "--mode", "noref", "--bss-size", 0x1000)
        exe6 = tmp / "small.exe"
        rc, out, err = link_json(compiler, std_args, exe6, [obj6])
        expect(rc == 0, "case 4: object-only link failed:\n%s" % err[:1500])
        pe = Pe(exe6.read_bytes())
        expect(pe.stack_reserve == 0x100000 and pe.stack_commit == 0x1000,
               "case 4: object-only link reserve/commit 0x%X/0x%X" % (pe.stack_reserve, pe.stack_commit))
        pr = subprocess.run([str(exe6)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        expect(pr.returncode == EXIT_NOREF, "case 4: small image exit code %d" % pr.returncode)
    except OracleError as e:
        print("RELOC-RANGE FAIL: %s" % e)
        return 1
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)
    print("RELOC-RANGE ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
