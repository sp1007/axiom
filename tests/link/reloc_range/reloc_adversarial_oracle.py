#!/usr/bin/env python3
"""T785 QA adversarial oracle. usage: reloc_adversarial_oracle.py <axiomc> <tmp_dir> <repo_root>

  A1  REL32 displacement exactly 0x80000000 (one past the signed 32-bit maximum) -> AX_LINK_RELOC_OUT_OF_RANGE, the
      value in the diagnostic is exactly 2147483648.
  A2  displacement exactly 0x7FFFFFFF (fits) -> the far_sym relocation is accepted; the link still fails on the
      runtime stub's IAT reference behind the huge section (reported against the stub, not far_sym).
  B1  ADDR32 to `main` linked at the default image base 0x140000000 -> AX_LINK_RELOC_OUT_OF_RANGE (type 2, unsigned),
      value = 0x140000000 + rva (the old linker truncated it silently).
  B2  ADDR32NB with addend -0x100000 (negative RVA) -> AX_LINK_RELOC_OUT_OF_RANGE type 3, value negative.
  B3  SECREL with addend -1 (negative section offset) -> AX_LINK_RELOC_OUT_OF_RANGE type 11, value -1.
  C   control: ADDR32NB addend 8 and SECREL addend 5 link, and the bytes in the image are exactly RVA(main)+8 and 5.
Python 3 standard library only.
"""
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from pathlib import Path


class Fail(Exception):
    pass


def expect(c, m):
    if not c:
        raise Fail(m)


def run(cmd, timeout=600):
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=timeout)
    return r.returncode, r.stdout.decode("utf-8", "replace"), r.stderr.decode("utf-8", "replace")


def diag0(err, code):
    try:
        doc = json.loads(err)
    except ValueError:
        raise Fail("stderr is not JSON diagnostics:\n%s" % err[:1200])
    ds = doc.get("diagnostics", [])
    expect(ds, "no diagnostics:\n%s" % err[:1200])
    expect(ds[0]["code"] == code, "expected %s first, got %s: %s" % (code, ds[0]["code"], ds[0].get("message")))
    return ds[0]


def main(argv):
    compiler = str(Path(argv[1]).resolve())
    tmp_root = Path(argv[2])
    root = Path(argv[3]).resolve()
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="reloc-adv-", dir=str(tmp_root)))
    sys.path.insert(0, str(root / "tools"))
    import gen_coff_obj as g
    std_args = ["--std-root", str(root / "std")] if (root / "std").is_dir() else []

    def link(obj, name):
        exe = tmp / name
        rc, out, err = run([compiler, "build", "--json"] + std_args + ["-o", str(exe), str(obj)])
        return rc, err, exe

    def gen(name, *a):
        p = tmp / name
        rc, out, err = run([sys.executable, str(root / "tools" / "gen_coff_obj.py"), str(p)] + [str(x) for x in a])
        expect(rc == 0, "gen failed %s %s" % (out, err))
        return p

    def rdata_obj(name, reloc_type, addend, size=4):
        text = g.MAIN_NOREF
        sections = [
            (".text", len(text), text, [], g.SCN_CODE_X16_RX),
            (".rdata", size, struct.pack("<i", addend) + bytes(size - 4), [(0, 0, reloc_type)], g.SCN_RDATA_X4_R),
        ]
        symbols = [g.sym_record("main", 0, 1, g.IMAGE_SYM_CLASS_EXTERNAL, 0x20)]
        p = tmp / name
        p.write_bytes(g.build_coff(sections, symbols))
        return p

    def msg_value(d):
        m = re.search(r"value (-?\d+) does not fit", d["message"])
        expect(m is not None, "no value in message %r" % d["message"])
        return int(m.group(1))

    try:
        # A1 / A2: .text 0x1000, .rdata 0x2000, .bss 0x3000 -> displacement = off + 0x1FF9
        off = 0x7FFFE007
        rc, err, exe = link(gen("a1.obj", "--bss-size", off + 16, "--target-offset", off), "a1.exe")
        expect(rc != 0 and not exe.exists(), "A1: linked (rc=%d)" % rc)
        d = diag0(err, "AX_LINK_RELOC_OUT_OF_RANGE")
        expect(msg_value(d) == 0x80000000, "A1: value %d, expected 2147483648" % msg_value(d))
        expect(d["data"].get("type") == 4, "A1: type %r" % d["data"].get("type"))

        # A2: displacement exactly 0x7FFFFFFF fits, so the far_sym relocation (processed before the runtime stub's, as A1
        # shows) is accepted; the link still fails because the stub's IAT slot lies behind the huge section, and that is
        # reported against the stub symbol, never against far_sym.
        off = 0x7FFFE006
        rc, err, exe = link(gen("a2.obj", "--bss-size", off + 16, "--target-offset", off), "a2.exe")
        expect(rc != 0 and not exe.exists(), "A2: linked (rc=%d)" % rc)
        d = diag0(err, "AX_LINK_RELOC_OUT_OF_RANGE")
        expect(d["data"].get("symbol") != "far_sym" and d["data"].get("offset") != 3,
               "A2: the in-range far_sym relocation was rejected: %r" % d["data"])
        expect(msg_value(d) > 0x7FFFFFFF, "A2: value %d" % msg_value(d))

        # B1: ADDR32 at the default base
        rc, err, exe = link(rdata_obj("b1.obj", 2, 0), "b1.exe")
        expect(rc != 0 and not exe.exists(), "B1: ADDR32 against base 0x140000000 linked (rc=%d)" % rc)
        d = diag0(err, "AX_LINK_RELOC_OUT_OF_RANGE")
        expect(d["data"].get("type") == 2 and d["data"].get("symbol") == "main", "B1: data %r" % d["data"])
        v = msg_value(d)
        expect(0x140000000 < v < 0x140100000, "B1: value %d (0x%X)" % (v, v))
        expect("unsigned 32-bit" in d["message"], "B1: message %r" % d["message"])

        # B2: ADDR32NB with a negative result
        rc, err, exe = link(rdata_obj("b2.obj", 3, -0x100000), "b2.exe")
        expect(rc != 0 and not exe.exists(), "B2: negative ADDR32NB linked (rc=%d)" % rc)
        d = diag0(err, "AX_LINK_RELOC_OUT_OF_RANGE")
        expect(d["data"].get("type") == 3, "B2: type %r" % d["data"].get("type"))
        v = msg_value(d)
        expect(v == 0x1000 - 0x100000, "B2: value %d, expected %d" % (v, 0x1000 - 0x100000))

        # B3: SECREL with a negative offset
        rc, err, exe = link(rdata_obj("b3.obj", 11, -1), "b3.exe")
        expect(rc != 0 and not exe.exists(), "B3: negative SECREL linked (rc=%d)" % rc)
        d = diag0(err, "AX_LINK_RELOC_OUT_OF_RANGE")
        expect(d["data"].get("type") == 11 and msg_value(d) == -1, "B3: data %r msg %r" % (d["data"], d["message"]))

        # C: in-range controls, bytes verified
        text = g.MAIN_NOREF
        sections = [
            (".text", len(text), text, [], g.SCN_CODE_X16_RX),
            (".rdata", 8, struct.pack("<ii", 8, 5), [(0, 0, 3), (4, 0, 11)], g.SCN_RDATA_X4_R),
        ]
        symbols = [g.sym_record("main", 0, 1, g.IMAGE_SYM_CLASS_EXTERNAL, 0x20)]
        pc = tmp / "c.obj"
        pc.write_bytes(g.build_coff(sections, symbols))
        rc, err, exe = link(pc, "c.exe")
        expect(rc == 0 and exe.exists(), "C: control link failed:\n%s" % err[:1200])
        data = exe.read_bytes()
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        nsec = struct.unpack_from("<H", data, pe + 6)[0]
        opt = struct.unpack_from("<H", data, pe + 20)[0]
        secs = {}
        for i in range(nsec):
            n, vs, rva, rs, rp = struct.unpack_from("<8sIIII", data, pe + 24 + opt + 40 * i)
            secs[n.rstrip(b"\0").decode()] = (rva, rp)
        t_rva = secs[".text"][0]
        nb, so = struct.unpack_from("<Ii", data, secs[".rdata"][1])
        expect(nb == t_rva + 8, "C: ADDR32NB field 0x%X, expected 0x%X" % (nb, t_rva + 8))
        expect(so == 5, "C: SECREL field %d, expected 5" % so)
        pr = subprocess.run([str(exe)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        expect(pr.returncode == 7, "C: exit code %d, expected 7" % pr.returncode)
    except Fail as e:
        print("RELOC-ADVERSARIAL FAIL: %s" % e)
        return 1
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)
    print("RELOC-ADVERSARIAL ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
