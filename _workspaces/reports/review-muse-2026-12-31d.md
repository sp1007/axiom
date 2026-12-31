# Review of branch `muse`, 32cd1cae..1ec8fdfc

Reviewer: Claude. Commits: T599i (`4a0e9350`), T662 (`fbc5d60b`), T599h (`1ec8fdfc`). Muse's CI was green on Windows and
Linux. Result: all three imported, T662 and T599h with fixes.

## Tóm tắt
- **T599i** (mảng dài trong mẫu): đạt, không phải sửa. Số lần và thứ tự drop giống hệt compiler của `main`.
- **T662** (AArch64): có lỗi nặng. Khung stack đặt tham số gọi ra, biến cục bộ hoặc X19/X20 đè lên FP/LR đã lưu; có thể
  ghép cặp X với D (không có lệnh đó); CAS bị chọn thành `LDADD`. Đã sửa và thêm phép thử mô phỏng khung. Chưa phần nào của
  compiler dùng module này.
- **T599h** (mẫu `|` gắn biến): từ chối nhầm chương trình đúng khi mẫu `|` lồng trong mẫu `|`, hoặc lồng và có `if`. Đã sửa.
- Mở thêm T662a (loại phép atomic và thứ tự bộ nhớ), T663 phải chờ nó.

## Findings

### T662: the frame plan overwrites the saved FP/LR (fixed)
The pre-indexed `STP X29, X30, [SP, #-N]!` stores the pair at the new SP. The plan put the outgoing arguments (one-step
frames) or the first callee-saved pair (two-step frames, and one-step frames without locals) at that same offset 0, and
pointed FP at the top of the frame, where nothing is saved. In two-step frames SP was also moved before the saves, with
offsets meant for the earlier SP. Now: pair at SP, FP on it, saves from 16, locals above; with outgoing arguments, or over
504 bytes, the save area is allocated first and the rest subtracted after the saves (AXS-A64-020, AXS-A64-021).
- An odd number of X registers followed by D registers gave `STP X19, D8`, which does not exist. Each bank pairs alone now.
- `+lse` compare-and-swap was answered with `LDADD`; now `A64_SEL_NO_OPCODE`.
- `a64_add_imm(i64.MIN)` negated out of range; sizes near 4 GB wrapped in the frame sum.
- Test `probe[a64-frames]` executes prologue and epilogue on a model of SP and the save slots for 675 requests. The old
  code fails it. The old test looked only at the first and the last steps.
- Left for T662a: the kind of read-modify-write and the memory ordering are missing from the query and the answer.

### T599h: nested or-patterns were refused (fixed)
`O.L(I.X(v) | I.Y(_, v)) | O.R(v, _)` gave `AX_INIT_USE_UNINIT`; `O.L(I.X(v) | I.Y(_, v)) if v > c` gave
`AX_CAP_OUTLIVES_OWNER`, for owned values and through `view` and `mut_view`. Both are right programs. Causes, all in
`compiler/mir/lower/patterns.ax`:
- the inner or-pattern declared a second set of locals instead of binding into those of the outer one;
- its "which alternative matched" local was not set on the paths through the other outer alternatives;
- the joined view for the guard borrowed a newer temporary, and the first alternative's place was computed before the
  choice was known. It is computed in its own branch now.
Tests: `tests/run/or_pattern_bind/nested.ax`, `nested_guard.ax`.

`selfhost/parse/qa_parse_native.ax` failed: T599h makes `use std.io.{a, b}` parse, so for the broken input
`use std.io.{print, println;` the missing `}` is reported at the `;` and the tree holds both names. The new answer is
right; the stored one was not updated with the task. Updated for that single case.
The test is a generated bundle, unknown in a clean checkout, so it cannot be in the CI or smoke lists (adding it turned
the CI of `main` red for one push, 2971f115); a task that changes the parser has to run `selfhost/parse` itself.

### T599i
Accepted. Twelve ownership shapes on arrays of 6 and 40 elements and six on 8, 32, 33 and 40 (rest patterns, arrays in
structs and enums, nested arrays, tuples, generic functions, guards, early return, loops, reassignment) drop each element
once and in the order of the compiler of `main`, in the interpreter and at -O0 and -O1.

## Not a regression, noted
`let J.X(a) | J.Y(a, _) = t`, which covers every variant, is refused with `AX_PAT_REFUTABLE`.

## Checks
- Chain axiom0 -> c1 -> c2 -> c3 on the final tree: FIXED-POINT (O1) f1b37ef88e4d6fc5. `axiom0_parse_check` OK, archcheck 0
  violations.
- axtest, final compiler, nothing cached (`run ui mc std build conformance lir link encode ffi parse resolve typeck mir hir
  lex fmt inspect modules verify opt opt2 abi`, matching self-host groups, `perf/array_pattern`): 10870 pass, 23 skip, 4 fail
  in two tests: `qa_parse_native` (above, passes after the update) and a 21 s timeout of
  `run/cfg_target/tuple_field_linux.ax` on the loaded machine (3 of 3 alone).
- `build/stage1_bundle/full_stage1_parity` and `reduced_compiler` run alone afterwards (4 GB); not finished when this was
  imported, the result follows in the next report.
- Not run: the rest of `tests/perf` and self-host groups not named above.

## For Muse
1. Merge `origin/main` before the next task; T662a is new and T663 depends on it.
2. A plan (frame, call, unwind) needs a test that executes it on a model and checks what overlaps, not one that looks at
   the first step.
3. For a syntax feature, test it nested in itself and combined with guards, `view` and `mut_view`.
