#!/usr/bin/env python3
"""T514a oracle: a freestanding image emits only std functions reachable from its roots (SPEC-52 AXS-FRE-021 item 4,
ADR-0058 D4).

For every freestanding program of this directory:
1. `build --profile freestanding -o x.exe` must succeed (no `AX_LINK_UNDEFINED_SYMBOL`), the PE32+ image must have an
   empty import directory and IAT and no `KERNEL32` string, and running it must exit 42.
2. `build --profile freestanding --emit obj -o x.obj` must succeed and the COFF symbol table must not define or
   reference any of the hosted `std.future` trace helpers (`trace_poll`, `trace_suspend`, ...) nor any `__ax_host_*`
   symbol: nothing in these programs reaches them.
The hosted counterpart must still define `trace_poll` and reference `__ax_host_print` (the fix only stops TypeIds
being read as symbols; it does not hide reachable std functions).

Usage: reachability_oracle.py <compiler> <tmpdir> <root>. Python 3 standard library only.
"""
import struct
import subprocess
import sys
from pathlib import Path

FREESTANDING = (
    "foreign_box_drop_repro.ax",
    "foreign_box_renamed_pool.ax",
    "foreign_box_layout_free_order.ax",
    "foreign_box_layout_two_owners.ax",
    "alloc_box_vec_in_drop.ax",
    "type_arg_builtin_sweep.ax",
    "marker_fn_const_only_sweep.ax",
)
HOSTED = "hosted_trace_poll_still_links.ax"
TRACE_FNS = ("trace_poll", "trace_suspend", "trace_wake", "trace_resume", "trace_complete", "trace_cancel_drop")


class OracleError(Exception):
    pass


def expect(cond, msg):
    if not cond:
        raise OracleError(msg)


def pe_imports_empty(data, what):
    expect(data[:2] == b"MZ", "%s: not an MZ image" % what)
    pe = struct.unpack_from("<I", data, 0x3C)[0]
    expect(data[pe:pe + 4] == b"PE\0\0", "%s: no PE signature" % what)
    opt = pe + 24
    expect(struct.unpack_from("<H", data, opt)[0] == 0x20B, "%s: not PE32+" % what)
    ndir = struct.unpack_from("<I", data, opt + 108)[0]
    dirs = [struct.unpack_from("<II", data, opt + 112 + 8 * i) for i in range(ndir)]
    expect(dirs[1] == (0, 0), "%s: import directory not empty: %s" % (what, dirs[1]))
    expect(ndir <= 12 or dirs[12] == (0, 0), "%s: IAT directory not empty: %s" % (what, dirs[12]))
    expect(b"KERNEL32" not in data.upper(), "%s: image mentions KERNEL32" % what)


def coff_symbols(data, what):
    """Returns {name: section_number} of every symbol of the AMD64 COFF object `data` (aux records skipped)."""
    expect(len(data) >= 20, "%s: object too short" % what)
    machine, _nsec, _ts, symptr, nsyms = struct.unpack_from("<HHIII", data, 0)
    expect(machine == 0x8664, "%s: not an AMD64 COFF object (machine %#x)" % (what, machine))
    strtab = symptr + 18 * nsyms
    out = {}
    i = 0
    while i < nsyms:
        off = symptr + 18 * i
        raw = data[off:off + 8]
        if raw[:4] == b"\0\0\0\0":
            soff = struct.unpack_from("<I", raw, 4)[0]
            end = data.index(b"\0", strtab + soff)
            name = data[strtab + soff:end].decode("utf-8", "replace")
        else:
            name = raw.rstrip(b"\0").decode("utf-8", "replace")
        secnum = struct.unpack_from("<h", data, off + 12)[0]
        naux = data[off + 17]
        if name not in out or secnum > 0:
            out[name] = secnum
        i += 1 + naux
    expect(len(out) > 0, "%s: empty symbol table" % what)
    return out


def build(compiler, root, src, out, extra):
    cmd = [compiler, "build", "--std-root", str(root / "std")] + extra + ["-o", str(out), str(src)]
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
    text = r.stdout.decode("utf-8", "replace")
    expect(r.returncode == 0 and out.exists(), "build %s %s failed (rc %d): %s" % (src.name, extra, r.returncode, text[:800]))


def check_freestanding(compiler, tmp, root, here, name):
    src = here / name
    exe = tmp / (src.stem + ".exe")
    obj = tmp / (src.stem + ".obj")
    build(compiler, root, src, exe, ["--profile", "freestanding"])
    pe_imports_empty(exe.read_bytes(), name)
    run = subprocess.run([str(exe)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
    expect(run.returncode == 42, "%s: exit code %d, expected 42" % (name, run.returncode))
    build(compiler, root, src, obj, ["--profile", "freestanding", "--emit", "obj"])
    syms = coff_symbols(obj.read_bytes(), name)
    for fn in TRACE_FNS:
        expect(fn not in syms, "%s: unreachable std.future.%s emitted (section %s)" % (name, fn, syms.get(fn)))
    host = sorted(s for s in syms if s.startswith("__ax_host_"))
    expect(not host, "%s: freestanding object references host symbols %s" % (name, host))
    expect(syms.get("_start", 0) > 0, "%s: `_start` not defined in the object" % name)


def check_hosted(compiler, tmp, root, here):
    src = here / HOSTED
    obj = tmp / (src.stem + ".obj")
    build(compiler, root, src, obj, ["--emit", "obj"])
    syms = coff_symbols(obj.read_bytes(), HOSTED)
    for fn in ("trace_poll", "trace_suspend", "trace_wake"):
        expect(syms.get(fn, 0) > 0, "%s: reachable std.future.%s not emitted" % (HOSTED, fn))
    expect("__ax_host_print" in syms, "%s: trace_poll no longer reaches __ax_host_print" % HOSTED)
    for fn in ("trace_resume", "trace_complete", "trace_cancel_drop"):
        expect(fn not in syms, "%s: unreachable std.future.%s emitted" % (HOSTED, fn))


def main(argv):
    if len(argv) != 4:
        print("usage: reachability_oracle.py <compiler> <tmpdir> <root>")
        return 2
    compiler, tmp, root = argv[1], Path(argv[2]), Path(argv[3]).resolve()
    if Path(compiler).exists():
        compiler = str(Path(compiler).resolve())
    here = Path(__file__).resolve().parent
    tmp.mkdir(parents=True, exist_ok=True)
    try:
        for name in FREESTANDING:
            check_freestanding(compiler, tmp, root, here, name)
        check_hosted(compiler, tmp, root, here)
    except OracleError as e:
        print("FREESTANDING-REACHABILITY FAIL: %s" % e)
        return 1
    print("FREESTANDING-REACHABILITY ok (%d freestanding images, 1 hosted object)" % len(FREESTANDING))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
