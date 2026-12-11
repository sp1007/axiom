#!/usr/bin/env python3
"""T514j oracle: the std modules the driver loads on demand depend only on the program's code (REQ-LNK-679,
REQ-DRV-012; SPEC-01: comments are trivia).

For each program below (a hosted `print` user, an atomic user, a freestanding `@entry _start` image) the oracle
compiles variants that differ only in text the lexer does not turn into code:

  base     the program, with an empty header block of HDR_LINES lines
  line     the header block holds `//` comments that mention std items (`print`, `use std.future.trace_poll`,
           `host.print`, `AtomicU32`, `fence(`, `std.core.cmp`, `std.sync.atomic`, `module std.core.cmp`), plus
           trailing `//` comments on code lines
  block    the header block is a nested `/* ... /* ... */ ... */` comment whose lines start with `use std...`,
           `module std.sync.atomic`, `host.print(...)` and `pub use std...`
  literal  the base program plus one unused binding of a string literal (and a raw string literal) holding the same
           words
  line0, block0  the blank twins of line/block: every byte of comment text replaced by a space (newlines kept)

The header block always has HDR_LINES lines and trailing comments come after the code of a line, so the line and
column of every code token is the same in all variants, and every variant is written to the same path. The object
records source byte offsets of items (symbol metadata), so a comment variant is compared with its blank twin, which
has the same byte layout and differs only in the comment text.

Checks:
  1. `build --emit obj` (with `--profile freestanding` for the image) succeeds for every variant, and the object
     bytes of line == line0 and block == block0.
  2. The `--dep-file` list of every variant, without the line of the program file itself, is identical: the same std
     files are loaded (same hashes) and the same paths and directories were probed.

Usage: determinism_oracle.py <compiler> <tmpdir> <root>. Python 3 standard library only.
"""
import subprocess
import sys
from pathlib import Path

HDR_LINES = 9

LINE_HDR = [
    "// print(\"hello\") and host.print(\"x\") are hosted calls; this text must not load std.core.host",
    "// use std.future.trace_poll",
    "// use std.collections.hash_map",
    "// AtomicU32.new(0u32) fence(Ordering.SeqCst) compiler_fence(Ordering.SeqCst) spin_loop_hint()",
    "// CasResult is_lock_free std.sync.atomic.AtomicU64",
    "// std.core.cmp.max module std.core.cmp module std.sync.atomic",
    "// fn __ax_host_print(p: *const u8, n: usize) {}",
    "// Poll Atomic host",
    "//",
]

BLOCK_HDR = [
    "/* header",
    "use std.future.trace_poll",
    "pub use std.collections.hash_map.HashMap",
    "module std.sync.atomic",
    "host.print(\"x\") AtomicU32 fence(",
    "/* nested: use std.collections.hash_set */ std.core.cmp module std.core.cmp",
    "use std.sync.atomic.AtomicU32",
    "fn __ax_host_print(p: *const u8, n: usize) {}",
    "end of header */",
]

TRAIL = "  // host.print AtomicU32 fence( std.core.cmp use std.collections.hash_map"

WORDS = ("print use std.future.trace_poll host.print AtomicU32 fence( std.core.cmp std.sync.atomic "
         "module std.core.cmp use std.collections.hash_map")

PROGRAMS = (
    {
        "name": "hosted_print",
        "flags": [],
        "head": ["module det_hosted"],
        "body_head": ["fn main() {"],
        "body": ["    print(\"det\\n\");"],
        "tail": ["}"],
    },
    {
        "name": "atomic_user",
        "flags": [],
        "head": ["module det_atomic"],
        "body_head": ["fn main() -> i32 {"],
        "body": [
            "    let a = AtomicU32.new(40u32);",
            "    let _old = a.fetch_add(2u32, Ordering.SeqCst);",
            "    if a.load(Ordering.SeqCst) != 42u32 {",
            "        return 1i32;",
            "    }",
            "    return 0i32;",
        ],
        "tail": ["}"],
    },
    {
        "name": "freestanding_start",
        "flags": ["--profile", "freestanding"],
        "head": ["module det_free"],
        "body_head": ["@entry", "pub fn _start() -> i32 {"],
        "body": [
            "    let mut acc: u32 = 0u32;",
            "    let mut i: u32 = 0u32;",
            "    while i < 7u32 {",
            "        acc = acc + i;",
            "        i = i + 1u32;",
            "    }",
            "    if acc != 21u32 {",
            "        return 1i32;",
            "    }",
            "    return 42i32;",
        ],
        "tail": ["}"],
    },
)


class OracleError(Exception):
    pass


def expect(cond, msg):
    if not cond:
        raise OracleError(msg)


def variant_text(prog, kind):
    assert len(LINE_HDR) == HDR_LINES and len(BLOCK_HDR) == HDR_LINES
    blank = kind.endswith("0")
    base_kind = kind[:-1] if blank else kind
    hdr = {"base": [""] * HDR_LINES, "line": LINE_HDR, "block": BLOCK_HDR, "literal": [""] * HDR_LINES}[base_kind]
    trail = TRAIL
    if blank:
        hdr = [" " * len(ln) for ln in hdr]
        trail = " " * len(TRAIL)
    body = list(prog["body"])
    if base_kind == "line":
        body = [ln + trail for ln in body]
    lit = []
    if kind == "literal":
        lit = ["    let _unused_words = \"%s\";" % WORDS, "    let _unused_raw = r\"%s\";" % WORDS]
    lines = prog["head"] + hdr + prog["body_head"] + lit + body + prog["tail"]
    return "\n".join(lines) + "\n"


def compile_variant(compiler, root, tmp, prog, kind):
    src = tmp / prog["name"] / "main.ax"
    src.parent.mkdir(parents=True, exist_ok=True)
    src.write_bytes(variant_text(prog, kind).encode("utf-8"))
    obj = tmp / prog["name"] / ("%s.obj" % kind)
    dep = tmp / prog["name"] / ("%s.dep" % kind)
    for p in (obj, dep):
        if p.exists():
            p.unlink()
    cmd = ([compiler, "build", "--std-root", str(root / "std")] + prog["flags"] +
           ["--emit", "obj", "--dep-file=%s" % dep, "-o", str(obj), str(src)])
    r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
    text = r.stdout.decode("utf-8", "replace")
    expect(r.returncode == 0 and obj.exists(),
           "%s/%s: build --emit obj failed (rc %d): %s" % (prog["name"], kind, r.returncode, text[:1200]))
    expect(dep.exists(), "%s/%s: no --dep-file written" % (prog["name"], kind))
    lines = dep.read_bytes().decode("utf-8", "replace").split("\n")
    # Every line but the program file's own (its hash differs between variants by construction).
    deps = sorted(ln for ln in lines if ln and not ln.rsplit(" ", 1)[0].endswith("/main.ax"))
    return obj.read_bytes(), deps


def check_program(compiler, root, tmp, prog):
    objs = {}
    deps = {}
    for kind in ("base", "line", "line0", "block", "block0", "literal"):
        objs[kind], deps[kind] = compile_variant(compiler, root, tmp, prog, kind)
    for kind in ("line", "line0", "block", "block0", "literal"):
        if deps[kind] != deps["base"]:
            extra = sorted(set(deps[kind]) - set(deps["base"]))
            missing = sorted(set(deps["base"]) - set(deps[kind]))
            raise OracleError("%s: loaded/probed std set of `%s` differs from base: +%s -%s"
                              % (prog["name"], kind, extra[:8], missing[:8]))
    for kind in ("line", "block"):
        expect(objs[kind] == objs[kind + "0"],
               "%s: `--emit obj` of comment-only variant `%s` differs from its blank twin (%d vs %d bytes)"
               % (prog["name"], kind, len(objs[kind]), len(objs[kind + "0"])))
    return len(deps["base"])


def main(argv):
    if len(argv) != 4:
        print("usage: determinism_oracle.py <compiler> <tmpdir> <root>")
        return 2
    compiler, tmp, root = argv[1], Path(argv[2]).resolve(), Path(argv[3]).resolve()
    if Path(compiler).exists():
        compiler = str(Path(compiler).resolve())
    tmp.mkdir(parents=True, exist_ok=True)
    failures = []
    counts = []
    for prog in PROGRAMS:
        try:
            counts.append("%s=%d" % (prog["name"], check_program(compiler, root, tmp, prog)))
        except OracleError as e:
            failures.append(str(e))
            print("FAIL: %s" % e)
    if failures:
        print("STD-LOADER-DETERMINISM FAIL (%d of %d programs)" % (len(failures), len(PROGRAMS)))
        return 1
    print("STD-LOADER-DETERMINISM ok (%d programs x 6 variants; dep entries %s)" % (len(PROGRAMS), " ".join(counts)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
