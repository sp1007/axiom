#!/usr/bin/env python3
"""T066b QA: cases of the ELF image writer beyond `elf_image_oracle.py`.

usage: qa_oracle.py <sections|bounds> <axiomc> <build_dir> <tmp_dir> <repo_root>
"""

from __future__ import annotations

import os
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import elf_image_oracle as o  # noqa: E402


def sections(axiomc, root, tmp, probe):
    """A user section whose name starts with `.debug`, `.xdata` or `.axmeta` is data like any other."""
    o.PROGRAMS = HERE
    obj = o.compile_obj(axiomc, root, tmp, "sections")
    image = o.link_ok(probe, tmp, "sections.elf", [obj])
    e = o.check_structure(image)
    loaded = [s for n, s in e.sections.items() if n in (".rodata", ".data", ".bss")]
    for want in ("QA_DBG", "QA_XD", "QA_AXM"):
        names = [n for n in e.symbols if n.endswith(want)]
        o.expect(len(names) == 1, "symbol %s is missing from the image" % want)
        value = e.symbols[names[0]][0]
        o.expect(any(s["addr"] <= value < s["addr"] + s["size"] for s in loaded),
                 "%s is at %#x, outside every data section" % (want, value))
    runner, reason = o.linux_runner(tmp)
    if runner is None:
        print("note: run part skipped: " + reason, file=sys.stderr)
    else:
        o.expect_run(runner, image, 0, b"1234\n5678\n9012\n")


def bounds(axiomc, root, tmp, probe):
    """Range limits of the relocation kinds, image size limit, zero-size and over-aligned sections, GC roots."""
    mod = 2 ** 64
    at = 0x400127  # P + 4 of the field at offset 3 of `ax_main`, the first code of a hosted image
    cases = [(1, at + 2 ** 31 - 1, True), (1, at + 2 ** 31, False), (1, (at - 2 ** 31) % mod, True),
             (1, (at - 2 ** 31 - 1) % mod, False), (2, 2 ** 32 - 1, True), (2, 2 ** 32, False),
             (2, mod - 1, False), (3, 0x1122334455667788, True)]
    for kind, value, good in cases:
        r, out = o.link(probe, tmp, "far.elf", [":%d:%d" % (kind, value)])
        what = "kind %d value %#x" % (kind, value)
        if not good:
            o.expect(r.returncode == 1 and b"DIAG 114 " in r.stdout and not out.exists(), "%s accepted: %r" % (what, r.stdout))
            continue
        o.expect(r.returncode == 0, "%s refused: %r" % (what, r.stdout))
        width = 8 if kind == 3 else 4
        field = int.from_bytes(out.read_bytes()[0x123:0x123 + width], "little")
        want = (value - at if kind == 1 else value) % (2 ** (8 * width))
        o.expect(field == want, "%s: field %#x, want %#x" % (what, field, want))

    main_obj = o.compile_obj(axiomc, root, tmp, "panic")
    r, out = o.link(probe, tmp, "huge.elf", [main_obj, ":4:2200000000", ":5:2200000000"])
    o.expect(r.returncode == 1 and b"DIAG 116 " in r.stdout and not out.exists(), "huge .bss: %r" % r.stdout)
    for align in (4096, 8192):
        e = o.check_structure(o.link_ok(probe, tmp, "align.elf", [main_obj, ":6:%d" % align]))
        o.expect(e.symbols["aligned_sym"][0] % align == 0, "section alignment %d is lost" % align)
    o.check_structure(o.link_ok(probe, tmp, "empty.elf", [main_obj, ":7:0"]))

    gc = o.compile_obj(axiomc, root, tmp, "gc")
    o.link_ok(probe, tmp, "gc.elf", [gc], gc=1)
    r, _ = o.link(probe, tmp, "gc_root.elf", [":8:0", gc], gc=1)
    o.expect(r.returncode == 1 and b"DIAG 112 elf_nobody_defines_this" in r.stdout, "gc root not kept: %r" % r.stdout)


def main():
    if len(sys.argv) < 6:
        sys.stderr.write(__doc__)
        return 2
    case = sys.argv[1]
    axiomc = os.path.abspath(sys.argv[2])
    tmp = pathlib.Path(sys.argv[4]).resolve()
    root = os.path.abspath(sys.argv[5])
    tmp.mkdir(parents=True, exist_ok=True)
    o.HERE = HERE
    probe = o.build_probe(axiomc, root, tmp)
    o.HERE = HERE.parent
    {"sections": sections, "bounds": bounds}[case](axiomc, root, tmp, probe)
    sys.stdout.buffer.write(b"QA-ELF-OK\n")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except o.Fail as ex:
        sys.stderr.write("FAIL: %s\n" % ex)
        raise SystemExit(1)
