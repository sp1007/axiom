#!/usr/bin/env python3
"""QA boundary cross-check for T547: the post-freeze skip rule must not hide real parity bugs.

Usage: qa_t547_post_freeze_edges.py <root> <tmp>
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stage1_oracle as oracle  # noqa: E402

CODE = "AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP"


def doc(*codes, **extra):
    d = {"schema": 1, "errors": len(codes), "warnings": 0, "diagnostics": [{"code": c, "message": "m"} for c in codes]}
    d.update(extra)
    return json.dumps(d).encode()


def test_rule_edges():
    skip = oracle.stage0_reports_post_freeze
    # The code appearing only in a message / related field is not axiom0 reporting it.
    mentions = json.dumps({"diagnostics": [{"code": "AX_TYPE_MISMATCH", "message": CODE, "related": [CODE]}]}).encode()
    assert not skip((1, b"", mentions))
    # Prefix / suffix lookalikes are different codes.
    assert not skip((1, b"", doc(CODE + "_X")))
    assert not skip((1, b"", doc("X" + CODE)))
    # stdout is used when stderr is empty (same precedence as canonical_json_diag).
    assert skip((1, doc(CODE), b""))
    # stderr wins when both are present: a non-post-freeze stderr is still compared.
    assert not skip((1, doc(CODE), doc("AX_TYPE_MISMATCH")))
    # Malformed shapes never skip (they reach the comparison, which fails loudly).
    assert not skip((1, b"", b"[]"))
    assert not skip((1, b"", b'{"diagnostics": "x"}'))
    assert not skip((1, b"", b'{"diagnostics": [1, null, "AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP"]}'))
    assert not skip((1, b"", b"{"))
    assert not skip((139, b"", b""))  # crash with no output
    # Exit code alone never decides.
    assert skip((0, b"", doc(CODE)))


def test_sample_edges(tmp):
    root = os.path.join(tmp, "t547_edges")
    for d in ("p", "q", "h"):
        os.makedirs(os.path.join(root, "tests", d), exist_ok=True)

    def mk(rel, helper=False):
        with open(os.path.join(root, rel), "w", encoding="utf-8", newline="\n") as f:
            f.write("// test: helper\n" if helper else "// test: ui\n")

    for n in ("a1", "a2", "a3", "a4"):
        mk("tests/p/%s.ax" % n)
    mk("tests/q/b1.ax")
    mk("tests/q/b2.ax")
    mk("tests/h/helper1.ax", helper=True)

    # Accept-all filter is identical to no filter.
    pats = ["tests/p/*.ax", "tests/q/*.ax", "tests/h/*.ax"]
    plain = oracle.collect_sample(root, pats, per_pattern=3)
    skipped, starved = [], []
    filt = oracle.collect_sample(root, pats, per_pattern=3, accept=lambda r: True, skipped=skipped, starved=starved)
    assert plain == filt, (plain, filt)
    assert skipped == [] and starved == [], (skipped, starved)
    # Helper-only pattern has no candidates, so it is not "starved".
    assert "tests/h/*.ax" not in starved

    # Everything in one pattern skipped: that pattern (and only it) is starved; others still fill.
    skipped, starved = [], []
    got = oracle.collect_sample(
        root, pats, per_pattern=3, accept=lambda r: not r.startswith("tests/q/"), skipped=skipped, starved=starved
    )
    assert starved == ["tests/q/*.ax"], starved
    assert skipped == ["tests/q/b1.ax", "tests/q/b2.ax"], skipped
    assert got == ["tests/p/a1.ax", "tests/p/a2.ax", "tests/p/a3.ax"], got

    # The filter is consulted only until per_pattern files are kept (no needless stage-0 runs).
    seen = []

    def accept(rel):
        seen.append(rel)
        return True

    oracle.collect_sample(root, ["tests/p/*.ax"], per_pattern=3, accept=accept)
    assert seen == ["tests/p/a1.ax", "tests/p/a2.ax", "tests/p/a3.ax"], seen

    # Partial starvation (1 of 3 kept) is not an error by itself: the rule only forbids 0.
    skipped, starved = [], []
    got = oracle.collect_sample(
        root, ["tests/p/*.ax"], per_pattern=3, accept=lambda r: r.endswith("a4.ax"), skipped=skipped, starved=starved
    )
    assert got == ["tests/p/a4.ax"] and starved == [], (got, starved)


def ui_doc(*diags, rc=None):
    """Fake `axiom0 check --json` triple; diags are (severity, code, line)."""
    body = {
        "schema": 1,
        "errors": sum(1 for d in diags if d[0] == "error"),
        "warnings": sum(1 for d in diags if d[0] == "warning"),
        "diagnostics": [
            {"severity": sev, "code": code, "message": "m", "primary": {"file": "f.ax", "line": line}}
            for sev, code, line in diags
        ],
    }
    if rc is None:
        rc = 1 if body["errors"] else 0
    return (rc, b"", json.dumps(body).encode() + b"\n")


UI_SRC = (
    b"// test: ui\n"
    b"fn a() {\n"
    b"    let x: Unknown<T> = 0; //~ ERROR AX_NAME_UNRESOLVED\n"
    b"    //~^ ERROR AX_NAME_UNRESOLVED\n"
    b"}\n"
    b"fn b() { break 'foo; } //~ ERROR AX_NAME_UNRESOLVED\n"
)


def test_own_expectations_rule(root):
    """T548: a sampled file is skipped only when axiom0's own output misses/adds a `//~` expectation."""
    ax = oracle.load_axtest(root)
    fails = lambda res, src=UI_SRC: oracle.stage0_fails_own_expectations(res, src, ax)  # noqa: E731
    E = "error"
    full = ui_doc((E, "AX_NAME_UNRESOLVED", 3), (E, "AX_NAME_UNRESOLVED", 3), (E, "AX_NAME_UNRESOLVED", 6))
    assert not fails(full), "axiom0 meeting every annotation must be compared"
    # The T428m shape: axiom0 reports only the first of the two line-3 diagnostics -> skipped.
    assert fails(ui_doc((E, "AX_NAME_UNRESOLVED", 3), (E, "AX_NAME_UNRESOLVED", 6)))
    # One expectation missing entirely / one extra diagnostic / wrong line / wrong code / wrong severity.
    assert fails(ui_doc((E, "AX_NAME_UNRESOLVED", 3), (E, "AX_NAME_UNRESOLVED", 3)))
    assert fails(ui_doc((E, "AX_NAME_UNRESOLVED", 3), (E, "AX_NAME_UNRESOLVED", 3), (E, "AX_NAME_UNRESOLVED", 6),
                        (E, "AX_TYPE_MISMATCH", 6)))
    assert fails(ui_doc((E, "AX_NAME_UNRESOLVED", 3), (E, "AX_NAME_UNRESOLVED", 3), (E, "AX_NAME_UNRESOLVED", 5)))
    assert fails(ui_doc((E, "AX_NAME_UNRESOLVED", 3), (E, "AX_NAME_UNRESOLVED", 3), (E, "AX_NAME_DUPLICATE", 6)))
    assert fails(ui_doc((E, "AX_NAME_UNRESOLVED", 3), (E, "AX_NAME_UNRESOLVED", 3), ("warning", "AX_NAME_UNRESOLVED", 6)))
    # Exit code inconsistent with the error count is also "fails its own expectations" (axtest rule).
    assert fails(ui_doc((E, "AX_NAME_UNRESOLVED", 3), (E, "AX_NAME_UNRESOLVED", 3), (E, "AX_NAME_UNRESOLVED", 6), rc=0))
    # A clean file (no annotations) with a clean axiom0 run is compared; with a stray diagnostic it is skipped.
    assert not fails(ui_doc(), b"// test: ui\nfn a() {}\n")
    assert fails(ui_doc((E, "AX_NAME_UNRESOLVED", 2)), b"// test: ui\nfn a() {}\n")
    # `//~?` matches any line.
    assert not fails(ui_doc((E, "AX_TYPE_MISMATCH", 9)), b"fn a() {} //~? ERROR AX_TYPE_MISMATCH\n")
    # Never skip on things that are not a definite mismatch: crash, junk, malformed annotation.
    assert not fails((139, b"", b""))
    assert not fails((1, b"", b"not json"))
    assert not fails(full, b"fn a() {} //~ ERROR\n")
    # stdout is used when stderr is empty (same precedence as canonical_json_diag).
    assert not fails((1, full[2], b""))
    assert fails((1, ui_doc((E, "AX_NAME_UNRESOLVED", 3))[2], b""))
    # The skip decision depends on axiom0's output only: the same output gives the same answer
    # regardless of what any other compiler says (the function has no axiomc input at all).
    import inspect
    assert list(inspect.signature(oracle.stage0_fails_own_expectations).parameters) == ["result", "source", "axtest"]
    # Decision line + "axiom0 right, axiomc differs": the file is compared and the comparison fails.
    line = oracle.frozen_subset_skip_line("tests/ui/resolve/ui_tests.ax", ui_doc((E, "AX_NAME_UNRESOLVED", 3), (E, "AX_NAME_UNRESOLVED", 6)), UI_SRC, ax)
    assert line == "STAGE1-PARITY skipped-post-freeze: tests/ui/resolve/ui_tests.ax (axiom0 fails its own expectations)", line
    legacy = oracle.frozen_subset_skip_line("x.ax", (1, b"", doc(CODE)), UI_SRC, ax)
    assert legacy == "STAGE1-PARITY skipped-post-freeze: x.ax", legacy
    assert oracle.frozen_subset_skip_line("x.ax", full, UI_SRC, ax) is None
    axiomc_extra = ui_doc((E, "AX_NAME_UNRESOLVED", 3), (E, "AX_NAME_UNRESOLVED", 3), (E, "AX_NAME_UNRESOLVED", 6),
                          (E, "AX_TYPE_MISMATCH", 6))
    axiomc_less = ui_doc((E, "AX_NAME_UNRESOLVED", 3), (E, "AX_NAME_UNRESOLVED", 6))
    for diverged in (axiomc_extra, axiomc_less):
        assert oracle.frozen_subset_skip_line("x.ax", full, UI_SRC, ax) is None  # axiomc output is not an input
        assert oracle.canonical_json_diag(full) != oracle.canonical_json_diag(diverged)
    # An unreadable source never skips.
    assert oracle.frozen_subset_skip_line("x.ax", axiomc_less, None, ax) is None
    # The reused parser is axtest's own (no second parser in the oracle).
    src = open(os.path.join(HERE, "stage1_oracle.py"), "r", encoding="utf-8").read()
    assert "collect_annotations(" in src and "ANNOTATION_RE" not in src and "re.compile" not in src


def test_no_hardcoded_exclusions():
    src = open(os.path.join(HERE, "stage1_oracle.py"), "r", encoding="utf-8").read()
    assert "bug_float" not in src and "float_unsupported" not in src, "hand-maintained exclusion in the oracle"
    # The skip decision must be taken from stage-0's output, not from axiomc's.
    assert "run_cmd([stage0, \"check\", \"--json\"" in src.replace("\n", " ").replace("  ", " ") or "[stage0, \"check\"" in src


def main():
    tmp = os.path.abspath(sys.argv[2]) if len(sys.argv) > 2 else os.path.join(HERE, "_tmp_t547")
    os.makedirs(tmp, exist_ok=True)
    root = os.path.abspath(sys.argv[1]) if len(sys.argv) > 1 else os.path.abspath(os.path.join(HERE, "..", "..", ".."))
    test_rule_edges()
    test_own_expectations_rule(root)
    test_sample_edges(tmp)
    test_no_hardcoded_exclusions()
    print("QA-T547-POST-FREEZE-EDGES OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
