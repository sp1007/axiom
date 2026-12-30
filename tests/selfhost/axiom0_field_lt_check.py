#!/usr/bin/env python3
"""Pin: the axiomc bundle must not contain `field < expr` (T588z).

Frozen axiom0 parses a field access directly before `<` as generic arguments
(`place.proj_count < 2` -> AX_PARSE_EXPECTED_TYPE), which broke the Windows
bootstrap in CI #348 while the seed compiler parsed it fine. This check scans
both target bundles (the exact axiom0 input) with comments and string/char
literals blanked, and flags `.ident <` unless it is `<=`, `<<`, or a generic
method call `.ident<...>(`. Write `(place.proj_count) < 2` or `<= 1` instead.
"""

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
for p in (os.path.join(HERE, "obj_link_driver"), HERE):
    if p not in sys.path:
        sys.path.insert(0, p)
sys.dont_write_bytecode = True

import gen_obj_link_driver_tests as gen  # noqa: E402

FIELD_LT = re.compile(r"\.([A-Za-z_][A-Za-z0-9_]*)[ \t]*<(?![<=])")
GENERIC_CALL = re.compile(r"\.[A-Za-z_][A-Za-z0-9_]*[ \t]*<[^<>{};\n]*>[ \t]*\(")


def blank_comments_and_literals(src):
    out = []
    i, n = 0, len(src)
    while i < n:
        c = src[i]
        two = src[i:i + 2]
        if two == "//":
            j = src.find("\n", i)
            j = n if j < 0 else j
            out.append(" " * (j - i))
            i = j
        elif two == "/*":
            j = src.find("*/", i + 2)
            j = n if j < 0 else j + 2
            out.append("".join("\n" if ch == "\n" else " " for ch in src[i:j]))
            i = j
        elif c == '"' or (c == "b" and src[i + 1:i + 2] == '"'):
            start = i
            i += 2 if c == "b" else 1
            while i < n and src[i] != '"':
                i += 2 if src[i] == "\\" else 1
            i = min(n, i + 1)
            out.append(" " * (i - start))
        elif c == "'" or (c == "b" and src[i + 1:i + 2] == "'"):
            # Char/byte literal only if it closes shortly; else a lifetime-ish tick.
            m = re.match(r"b?'(\\.|[^'\\\n])'", src[i:])
            if m:
                out.append(" " * m.end())
                i += m.end()
            else:
                out.append(c)
                i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def violations(bundle):
    code = blank_comments_and_literals(bundle)
    bad = []
    for m in FIELD_LT.finditer(code):
        if GENERIC_CALL.match(code, m.start()):
            continue
        line = code.count("\n", 0, m.start()) + 1
        bad.append((line, bundle.splitlines()[line - 1].strip()))
    return bad


def main():
    # Self-check: the checker must catch the original bug and spare legal forms.
    assert violations("if place.proj_count < 2 { }"), "checker missed field <"
    # T588y: a later `> (` must not make the comparison look like a generic call.
    assert violations("let n = if a.proj_count < b.proj_count { a.x } else { b.x };\nif n > (m) { }"), (
        "checker missed field < field {")
    assert not violations("if (place.proj_count) < 2 { }")
    assert not violations("if place.proj_count <= 1 { }")
    assert not violations("x = a.b << 2; y = s.read_value<A>();")
    assert not violations('// place.proj_count < 2\nlet s = "a.b < c";')
    failed = 0
    for target in ("x86_64-windows", "x86_64-linux"):
        bad = violations(gen.axiomc_bundle_text(target))
        for line, text in bad:
            print("FAIL %s bundle line %d: %s" % (target, line, text))
            failed += 1
        if not bad:
            print("ok %s bundle: no field < expr" % target)
    if failed:
        print("axiom0 field-lt check: %d violation(s); parenthesise the field" % failed)
        return 1
    print("axiom0 field-lt check: clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
