# T599b report (round 1)

`Str` indexing/range now rejected in typeck with `AX_TYPE_CANNOT_INDEX` at the
base expression plus help naming `let bytes: view<[u8]> = s`; the `Str` cases
were removed from the index code. The `Str` to `view<[u8]>` coercion is
desugared in typeck to `*view(<expr>)` (literal and `*s` forms record the
coerced type), and MIR materialises it through a temporary `Str` place /
`view<Str>` so the byte view keeps the source as root; `view(<value>)` of a
non-place also materialises a temporary. `std.text.chars.get_str_byte` reads
through a `view<[u8]>`.

Round 1 (paths extended to `compiler/interp/exec`): a string constant coerced
to `view<[u8]>` keeps kind `MIR_CONST_STR` but its type is the byte view, and
the interpreter keyed ptr+len materialisation on the `Str` type, so the view
read as empty (literal argument exited 9 in interp). `exec_assign_use`,
`exec_assign_aggregate` and `exec_assign_repeat` in
`compiler/interp/exec/stmt.ax` now materialise by constant kind, and
`prepare_call_args_from_term` in `compiler/interp/exec/sched.ax` does the same
for call arguments.

Verified in `build-snap-T599b` (Linux, `-j 2`, `--low-memory` stage-3 build):
FIXED-POINT (O1) OK `f12e1544…`; targeted `ui/str_index run/str_bytes
std/text_chars --no-cache` 8/8 PASS, WEAK-NATIVE 0; smoke 55 PASS / 0 FAIL /
5 skip windows-only; archcheck 534 files, 0 violations; `axiom0_parse_check`
OK. `taskctl changes T599b` refuses only because `compiler/mir/builder.ax`
also lies inside running task T798b's paths; all changed files are listed
below.

Not verified: Windows leg, `axiom0 build` on the bundle, full taskgate (QA).

## Files changed
- compiler/interp/exec/sched.ax
- compiler/interp/exec/stmt.ax
- compiler/mir/builder.ax
- compiler/types/check/exprs.ax
- std/text/chars/chars.ax
- tests/run/str_bytes/str_bytes.ax
- tests/std/text_chars/text_chars.ax
- tests/ui/str_index/str_index.ax
- tests/ui/str_index/str_index_help.ax
- _workspaces/reports/T599b-report.md

STATUS: COMPLETE round=1
