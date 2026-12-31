# Review of branch `muse`, commits after bbfaa3ba up to 9ebd0ff2 — ACCEPTED

Head reviewed: 9ebd0ff2 (T699a; CI run 52835412010 green on Windows and Linux). Merged into `main` with the fixes below in the merge commit.
Not part of this review: T655, T655z, T655y (after 9ebd0ff2), CI red on Windows at a9bfacae, step "Hosted test subset and architecture check". Cause found and a fix tried: T655x.

## Tóm tắt
Nhập được toàn bộ 20 task tới T699a. Hai lỗi lớn của lần trước (huỷ giá trị hai lần, rò rỉ khi panic trong generator) đã hết, kiểm bằng exe Windows. Tôi sửa bốn lỗi nhỏ của T682
khi nhập (hai lỗi `@cfg` im lặng, một lỗi formatter, một test Windows hỏng mà CI không chạy) và mở bốn task cho phần còn thiếu. T655 còn đỏ trên Windows nên chưa xét.

## Tasks
T588y, T599a, T599e: passed in the review of 2026-12-30. T563 with T563a, T558s with T558w: the findings of that review are gone. T534c, T651r/s/t, T799b/o/w, T066e, T654, T654z, T652, T682z, T699a: no fault that blocks. T682: fixed here.

## Fixed in the merge commit
1. **T682, silent wrong code**: `@cfg` inside the value of a struct literal field was neither checked nor pruned, so both target arms ran (`S { a: { .. } }` gave 11, right 1). Same gap for `asm` operands. Tests `run/cfg_target/struct_literal_field_*`, `ui/cfg/struct_literal_field_err`.
2. **T682, silent**: `@cfg` on a function parameter was ignored; SPEC-88 AXS-XCMP-016 forbids it. Now `AX_NAME_INVALID_CFG_PREDICATE` with the text what to write. Test `ui/cfg/param_err`.
3. **T682, regression in the formatter**: the AST of `@cfg(all(...))` changed, printer and verifier did not follow; a file with a combinator could not be formatted, and the verifier did not compare the nested arguments. Test case `cfg_combinators` in `run/fmt_cli`.
4. **T682, test on Windows red and not seen by CI**: `link/dll/gnu_ld_run` linked the new Linux programs of `run/cfg_target` with the PE linker. The oracle skips foreign targets now; 1855 programs verified.

## Opened
| Task | Why it does not block |
|---|---|
| T563b generic `gen fn` | missing; the correct program is refused with an internal message, never wrong code |
| T599i compile time of `[x, ..]` on large arrays | 16 s for 800 elements; result right |
| T682a `@cfg` on `match` arms, literal fields, tuple fields | a syntax error today |
| T654a ABI table, arguments beyond the registers | found by reading; only tests read the table; T662 now depends on it |

## Checks (Windows, compiler built from the merge)
- `FIXED-POINT (O1)`: m2 = m3; `axiom0_parse_check` OK; archcheck 0 violations.
- 24 own programs (interp, `-O0`, `-O1`): generators (nested, reassigned, late initialised, early return, loop break, method, element state, view across `yield`), array patterns (loop, guard, reuse, generic), `@cfg` places. The 5 programs of the last review as Windows executables with `--panic unwind`: right.
- axtest, `--no-cache`: ownership, drop, async, unwind, pattern 879/879; formatter 107/107; linker, targets, methods, enums 307/308, then the one failure fixed (4.); `@cfg`, formatter CLI, GNU ld siblings 64/64. The full suite was not run here; CI runs the hosted subset.

## For Muse
- When an AST field is added, search every reader of that struct (`compiler/fmt`, `compiler/lsp`, dumps, walkers), not only the parser and the new pass.
- A pass that walks the AST needs one test for each child field of `AstExpr`.

## After the merge
CI of `main` at c049df06 (run 52882466653): green on Windows and Linux, compiler hashes equal.
