# Review of Muse, 2027-01-02 (fifth): T558p, T599v (`940b57c2`)

CI of `muse` was red at this commit on both systems. Everything below is fixed on import.

| Task | Finding | Fix |
|------|---------|-----|
| T599v | A call in a cleanup block whose continuation is the end of the cleanup chain (`unreachable` with a `cleanup_kind`) ended in `ud2` instead of resuming the unwind: with `--panic unwind` the remaining values were not dropped and the message became "panic in a destructor during unwinding" (more than 30 tests of `closure_refill`, `closure_capture`, `catch_unwind_box`; Windows only, Linux has no unwind mode yet) | `lower_call_terminator` asks for `MIR_CLEANUP_NONE`, as the terminator code does |
| T599v | `never_call_oracle.py` compared the exit code with a negative number; Python gives it unsigned on Windows | Compared as 32 bits |
| T558p | A closure that gives a captured `let mut v: mut_view<T>` another view (`v = q`) lost the assignment without a word (`1 112` became `101 12`) | The view itself is captured only for a binding without `mut` |
| T558p | A captured read-only `view<T>` changed its capture mode; `scoped_threads`, `scope_outer_view_ok`, `move_out_view/closure_capture` failed | That branch is gone |
| T558p | `\|\| { loop {} }`, `\|\| { panic("x") }` and bodies with an error gave `AX_TYPE_UNKNOWN` | The result variable takes the type of the body when no `return` set it |
| T558p | Every closure made a type variable, which moved the type numbers of the axiom0 goldens (`qa_interp_opt_native`, `qa_own_mir_diff_native`, `recapture_operand_mir`) | Only for bodies with `return` or `?` |
| older | The x64 selector left operand kinds of a new instruction unset; `cvtf16_to_f32` was refused by the machine code verifier, depending on memory ("immediate out of range") | `isel_alloc_mi` sets them to none; 173 of 174 programs give the same bytes at `-O0` and `-O2`, the other one is the program that failed |
| older | `f(f(x))` with `F: Fn` is a move error | T599y |

## Own tests
`tests/run/closure_forms/`: `mut_view_reassigned.ax`, `mut_view_through_capture.ax`, `diverging_bodies.ax`. Values worked out by hand, same output in interp, `-O0`, `-O1`, `-O2`.

## Runs
- Windows, 5397 tests: PASS 11184 FAIL 1 SKIP 24, the one being the `f16` program of the seventh row, which passes after the fix.
- After that fix: fixed point `4e3f6be3d1a2e3ac`, axiom0 build, `full_stage1_parity`, `reduced_compiler` (stub list recorded again: `x64_ud2` is now used), and the back-end, closure, thread and unwind groups again (PASS 995 FAIL 0 SKIP 12).

## CI
The red CI of `muse` at `940b57c2` (74 more failures on Windows than the log lists, 5 on Linux) is repaired by the merge `eebc79a6`. `--panic unwind` is tested on Windows only: a task that changes calls, cleanup blocks or `unreachable` in
`compiler/lir` or `compiler/target/x64` has `run/closure_refill`, `run/closure_capture` and `run/catch_unwind_box` on Windows in its gate; with a Linux host only, the CI of Windows decides.

## Tóm tắt
Nhập T558p và T599v cùng bảy bản sửa. Nặng nhất: dọn dẹp khi panic trên Windows bị dừng giữa chừng, và phép gán lại view trong closure bị mất âm thầm. `encode/naked_body` không còn trong danh sách lỗi cho phép.
