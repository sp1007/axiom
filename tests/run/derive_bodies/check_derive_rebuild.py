#!/usr/bin/env python3
"""T558b (SPEC-61 AXS-RFL-023, REQ-CORE-643..650): a derived impl depends only on its definition.

1. Repeated builds, and `--jobs 1` and `--jobs 4`, give byte-identical MIR and byte-identical executables.
2. Editing a definition regenerates its derived bodies: a new last field takes part in `==`, and undoing the edit
   gives the first executable again, byte for byte.
3. An edit elsewhere (another definition, the body of `main`) leaves the MIR of the derived methods unchanged.

usage: check_derive_rebuild.py <compiler> <std_root> <tmp dir>
"""

import os
import pathlib
import re
import subprocess
import sys

COMPILER, STD_ROOT, TMP = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3])

TEMPLATE = """use std.core.cmp.Ord
use std.core.cmp.Ordering
use std.core.cmp.PartialEq

@derive(PartialEq, Ord)
struct Point {
    x: i32,
@FIELD@}

@derive(PartialEq, Ord)
enum Shape {
    Empty,
    At(Point),
    Named { p: Point, w: [2]u8 },
}

@OTHER@fn point(x: i32, y: i32) -> Point { @MAKE@ }

fn main() -> i32 {
    let mut code: i32 = @BASE@;
    if point(1, 2) == point(1, 3) { code = code + 1; }
    if Shape.At(point(1, 2)) == Shape.At(point(1, 3)) { code = code + 2; }
    if Shape.Empty == Shape.At(point(1, 2)) { code = code + 4; }
    code
}
"""


def source(with_y: bool, base: str = "10", other: str = "") -> str:
    text = TEMPLATE.replace("@FIELD@", "    y: i32,\n" if with_y else "")
    text = text.replace("@MAKE@", "Point { x: x, y: y }" if with_y else "Point { x: x }")
    return text.replace("@BASE@", base).replace("@OTHER@", other)


def run(args: list) -> bytes:
    p = subprocess.run([str(a) for a in args], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode != 0:
        sys.exit("command failed (%d): %s\n%s" % (p.returncode, args, (p.stdout + p.stderr).decode("utf-8", "replace")))
    return p.stdout


def write(text: str) -> pathlib.Path:
    # Always the same path: the edited file is the same input of the build.
    path = TMP / "derive_rebuild.ax"
    path.write_bytes(text.encode("utf-8"))
    return path


EXE_EXT = ".exe" if os.name == "nt" else ""


def build(text: str, jobs: int) -> bytes:
    out = TMP / ("derive_rebuild" + EXE_EXT)
    if out.exists():
        out.unlink()
    run([COMPILER, "build", "-O1", "--jobs", jobs, "--std-root", STD_ROOT, write(text), "-o", out])
    return out.read_bytes()


def exit_code(exe: bytes) -> int:
    path = TMP / ("derive_rebuild_run" + EXE_EXT)
    path.write_bytes(exe)
    if os.name != "nt":
        path.chmod(0o755)
    return subprocess.run([str(path)]).returncode


def mir(text: str) -> str:
    return run([COMPILER, "inspect", "--emit=mir", "--std-root", STD_ROOT, write(text)]).decode("utf-8")


def bodies(dump: str) -> list:
    """The function bodies of the dump, without the numbers of types and callees: other definitions shift them."""
    parts = re.split(r"(?m)^(?=mir_body \{)", dump)
    return [re.sub(r"type#\d+|const \d{10}\b", "#", p).strip() for p in parts if p.startswith("mir_body")]


def check(cond: bool, what: str) -> None:
    if not cond:
        sys.exit("FAIL: " + what)


def main() -> None:
    TMP.mkdir(parents=True, exist_ok=True)
    one = source(False)
    two = source(True)

    first = build(one, 1)
    check(first == build(one, 1), "two builds of one source differ")
    check(first == build(one, 4), "--jobs 1 and --jobs 4 differ")
    # Without `y` both comparisons are equal: 10 + 1 + 2.
    check(exit_code(first) == 13, "result before the edit")

    edited = build(two, 1)
    check(edited == build(two, 4), "--jobs 1 and --jobs 4 differ after the edit")
    # The new last field makes both comparisons unequal.
    check(exit_code(edited) == 10, "result after adding a field")
    check(build(one, 1) == first, "undoing the edit does not restore the executable")

    base = mir(two)
    check(base == mir(two), "two MIR dumps of one source differ")
    before = bodies(base)
    check(len(before) >= 6, "MIR bodies not found in the dump (%d)" % len(before))
    # Every body but `main` is also in the program with an unrelated edit.
    after = bodies(mir(source(True, "20", "@derive(PartialEq)\nstruct Unrelated {\n    z: u64,\n}\n\n")))
    changed = [b for b in before if b not in after]
    check(len(changed) == 1 and "const 10" in changed[0], "an unrelated edit changed %d bodies" % len(changed))
    # `eq` and `cmp` of `Point`, `point` and `main` at least depend on the removed field.
    without = bodies(mir(one))
    check(len([b for b in before if b not in without]) >= 3, "removing a field did not change the derived bodies")
    sys.stdout.buffer.write(b"derive rebuild checks passed\n")


main()
