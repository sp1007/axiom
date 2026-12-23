#!/usr/bin/env python3
"""Oracle for T582: the formatter prints the `if comptime` marker and the AST-equivalence verifier checks it
(SPEC-02 AXS-GRM-063a, ADR-0062, SPEC-101 AXS-FMT-030..032).

Bundles `compiler/lex/*`, `compiler/syntax/*`, `compiler/fmt/{cst,printer,verify}` with the probe template
`if_comptime_probe.ax.in`, whose marker line in `main` is replaced by one generated call per data file:

* `cases/<name>.ax.in`   formatted with the full gate (re-parse, comments, AST equivalence, idempotence);
                         the printed output must equal `cases/<name>.ax.out` byte for byte.
* `pairs/<name>.a.ax.in`, `pairs/<name>.b.ax.in`, `pairs/<name>.expect`
                         the verifier on (orig, candidate); `.expect` is `ok` or `ast-mismatch`.

The probe runs under `--interp` and native -O0/-O1/-O2 --verify-each; every run must print exactly the
expected stdout (no exit-0-only checks).
"""

from __future__ import annotations

import os
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
REPO_ROOT = HERE.parent.parent.parent
sys.path.insert(0, str(REPO_ROOT / "tests" / "selfhost"))

import bundle_common as bc  # noqa: E402

TEMPLATE = HERE / "if_comptime_probe.ax.in"
CASES_MARKER = "//@CASES@"

# Order is part of the contract: it is the order of the expected stdout.
CASES = [
    "paren_form",
    "no_paren_form",
    "paren_cond_spelling_kept",
    "else_if_chain",
    "nested_in_then_and_else",
    "expression_value",
    "line_break_after_comptime",
    "block_condition_unmarked",
    "unmarked_forms_unchanged",
    "marked_after_unmarked_chain",
    # QA (T582 gate) adversarial cases
    "qa_contexts",
    "qa_identifiers",
    "qa_comment_mid",
    "qa_comment_chain",
    "qa_long_condition",
    "qa_marked_in_condition",
]

PAIRS = [
    "dropped_marker",
    "added_marker",
    "moved_marker",
    "dropped_marker_in_else_chain",
    "same_marker_reformatted",
    "block_condition_unchanged",
    # QA (T582 gate) adversarial pairs
    "qa_marked_paren_block_vs_block_condition",
    "qa_marker_moved_to_nested",
]

MODULES = [
    ("compiler.kernel.arena", "compiler"),
    ("compiler.kernel.hash", "compiler"),
    ("compiler.kernel.id", "compiler"),
    ("compiler.kernel.interner", "compiler"),
    ("compiler.source.span", "compiler"),
    ("compiler.source.manager", "compiler"),
    ("compiler.diag.code", "compiler"),
    ("compiler.diag.emitter", "compiler"),
    ("compiler.diag.format", "compiler"),
    ("compiler.lex.token", "compiler"),
    ("compiler.lex.scanner", "compiler"),
    ("compiler.syntax.ast", "compiler"),
    ("compiler.syntax.derive", "compiler"),
    ("compiler.syntax.parse", "compiler"),
    ("compiler.fmt.cst", "compiler"),
    ("compiler.fmt.printer", "compiler"),
    ("compiler.fmt.verify", "compiler"),
]


def read(path: pathlib.Path) -> str:
    return path.read_bytes().decode("utf-8").replace("\r\n", "\n")


def lit(s: str) -> str:
    out = []
    for ch in s:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        else:
            out.append(ch)
    return '"' + "".join(out) + '"'


def check_data_files() -> None:
    """Every data file on disk must be listed (a forgotten case would silently not run)."""
    want = set()
    for n in CASES:
        want.add(f"cases/{n}.ax.in")
        want.add(f"cases/{n}.ax.out")
    for n in PAIRS:
        want.add(f"pairs/{n}.a.ax.in")
        want.add(f"pairs/{n}.b.ax.in")
        want.add(f"pairs/{n}.expect")
    have = set()
    for sub in ("cases", "pairs"):
        for p in (HERE / sub).iterdir():
            if p.is_file():
                have.add(f"{sub}/{p.name}")
    missing = sorted(want - have)
    extra = sorted(have - want)
    if missing or extra:
        raise RuntimeError(f"data files out of sync with the oracle lists: missing={missing} unlisted={extra}")


def build_cases_code() -> str:
    lines = []
    for n in CASES:
        lines.append(f"    run_case({lit(n)}, {lit(read(HERE / 'cases' / (n + '.ax.in')))});")
    for n in PAIRS:
        a = read(HERE / "pairs" / (n + ".a.ax.in"))
        b = read(HERE / "pairs" / (n + ".b.ax.in"))
        lines.append(f"    run_pair({lit(n)}, {lit(a)}, {lit(b)});")
    return "\n".join(lines)


def expected_stdout() -> str:
    out = []
    for n in CASES:
        out.append(f"=== {n} status=ok\n")
        out.append(read(HERE / "cases" / (n + ".ax.out")))
        out.append("=== end\n")
    for n in PAIRS:
        exp = read(HERE / "pairs" / (n + ".expect")).strip()
        out.append(f"pair[{n}] status={exp}\n")
    out.append("IF-COMPTIME-PROBE-DONE\n")
    return "".join(out)


def get_axiomc(compiler: str, build_dir: str) -> str:
    exe = ".exe" if os.name == "nt" else ""
    for name in (f"axiomc2{exe}", f"axiomc1{exe}", f"axiomc{exe}"):
        cand = os.path.join(build_dir, name)
        if os.path.isfile(cand):
            return cand
    return compiler


def run_cmd(cmd: list[str], cwd: str, timeout: int = 300) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout)


def first_diff(a: str, b: str) -> str:
    al, bl = a.split("\n"), b.split("\n")
    for i in range(max(len(al), len(bl))):
        x = al[i] if i < len(al) else "<eof>"
        y = bl[i] if i < len(bl) else "<eof>"
        if x != y:
            return f"line {i + 1}: expected {x!r} got {y!r}"
    return "identical"


def main() -> int:
    if len(sys.argv) < 5:
        sys.stderr.write("usage: if_comptime_oracle.py <compiler> <build> <tmp> <root>\n")
        return 2
    compiler = os.path.abspath(sys.argv[1])
    build_dir = os.path.abspath(sys.argv[2])
    tmp_dir = pathlib.Path(os.path.abspath(sys.argv[3]))
    root = os.path.abspath(sys.argv[4])
    tmp_dir.mkdir(parents=True, exist_ok=True)
    axiomc = os.path.abspath(get_axiomc(compiler, build_dir))

    check_data_files()
    template = read(TEMPLATE)
    if CASES_MARKER not in template:
        raise RuntimeError("probe template lost its //@CASES@ marker")
    main_src = template.replace(CASES_MARKER, build_cases_code(), 1)
    prelude = bc.build_prelude_text(include_sym_pad=True, include_std_sys=True, root=root)
    modules_src = bc.assemble_compiler_modules(MODULES, root=root)
    bundle = tmp_dir / "if_comptime_probe_bundle.ax"
    bundle.write_text(prelude + "\n" + modules_src + "\n" + main_src, encoding="utf-8", newline="\n")
    expected = expected_stdout()

    r = run_cmd([axiomc, "run", "--interp", str(bundle)], root)
    if r.returncode != 0:
        sys.stderr.write(f"probe --interp exited {r.returncode}:\n{r.stdout}\n{r.stderr}\n")
        return 1
    got = r.stdout.replace("\r\n", "\n")
    if got != expected:
        sys.stderr.write(f"probe --interp stdout mismatch ({first_diff(expected, got)}):\nGOT:\n{got}\n")
        return 1

    exe_ext = ".exe" if os.name == "nt" else ""
    for flag in ("-O0", "-O1", "-O2"):
        exe = tmp_dir / f"if_comptime_probe_{flag[1:]}{exe_ext}"
        b = run_cmd([axiomc, "build", "--stack-reserve=67108864", flag, "--verify-each", "-o", str(exe), str(bundle)], root)
        if b.returncode != 0:
            sys.stderr.write(f"probe build {flag} failed:\n{b.stdout}\n{b.stderr}\n")
            return 1
        p = run_cmd([str(exe)], root)
        if p.returncode != 0:
            sys.stderr.write(f"probe {flag} exited {p.returncode}:\n{p.stdout}\n{p.stderr}\n")
            return 1
        got = p.stdout.replace("\r\n", "\n")
        if got != expected:
            sys.stderr.write(f"probe {flag} stdout mismatch ({first_diff(expected, got)}):\nGOT:\n{got}\n")
            return 1

    sys.stdout.buffer.write(b"IF-COMPTIME-FMT-OK\n")
    sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
