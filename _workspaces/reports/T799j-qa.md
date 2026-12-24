# T799j QA

## Round 0
Compiler: a copy of the T799 scratch `c1.exe` with the std of `build-snap-T799j`. No compiler or std file is in the change set, so no bundle build.

### Checks
- Pairs: all 17 pairs read. Same work and types. C has no overflow checks, and bounds checks only in `bounds_gather`; the codegen report names the checks as a cause. `iter_chain` is a plain C loop, `generic_fn` and `closure_call` are inlined by gcc, `hash_map` uses a different table (disclosed). C takes the round count from argv and prints an accumulated value, and the times are plausible: no sign that gcc removes the work (`bytes_clear` `-O2` memset is disclosed).
- `run.py` on changed copies: wrong C sum gives `WRONG RESULT`, exit 1; C `abort()` after printing gives `WRONG RESULT`, exit 1; C compile error exit 1; missing gcc exit 1 (traceback); Axiom program that panics in its loop exit 1 (see N1).
- Table, 6 pairs, `--runs 5` (ratio `-O1` / gcc `-O1`, report value in brackets): matrix 54.1 (54.7), iter_chain 39.1 (40), struct_pass 1.2 (1.2), array_sum 21.1 (21), bytes_clear 16.0 (16.6), fib_calls 2.9 (3.3). `-O2` identical to `-O1` for all 6. Spread 8 to 57 %.
- Matrix inner loop from the disassembly: 423 instructions with 10 panic calls, 70 using the stack frame. That is 383 without the panic call sequences; matches.
- `fuzz_native.py`: the generated text of seeds 1 to 199 has the same hash across processes and hash seeds. Seeds 500 to 524: 0 differences. It compares interpreter, `-O0`, `-O1` (exit code and stdout). Planted fault: a statement shaped `v = v ^ 5; let t = unsafe { TL }; v = v ^ t` added to a scratch copy gives 12 differences in 40 seeds with `c1.exe`, so the comparison works (see N2 for the limit). The thread-local reproducer prints 1015 in the interpreter and at `-O0`, 7 at `-O1`.
- Code claims confirmed in the snapshot: `-O2` sets `opt_O1` (driver/opts.ax); `build` calls only `opt_run_in_arena`, `opt_run_with_merge` and the `opt_pe_*` specialisation from `compiler/opt` (driver/pipeline.ax, backend/session.ax; `optir` only for inspect); 19 module directories; `--panic unwind` forces `is_opt` off (lir/builder.ax:8942-8944); the forwarding needs `d_sz == 8` (isel.ax:8311).
- Drafts: each has goal, files, acceptance with a number, risk, order (draft 0 is T799k on the board). Prototype numbers carry their conditions (busy machine, minimum of seven, self-build single runs not claimed). `slot_to_vreg.patch` is tracked and applies to HEAD with `patch -p1` in `compiler/`.
- Gate parts: `archcheck` 286 files, 0 violations; `harness_check` OK (guard hook warning only); smoke, one random test per group plus the "Xin chào thế giới" run test (23 ids, substring matching ran 46), `-j 2`: TOTAL 46 PASS 44 FAIL 0 SKIP 2, WEAK-NATIVE 0; two of my ids matched nothing. `taskctl changes`: exactly the 37 listed files, no REFUSED.

### Notes (not blocking)
- N1 `tools/bench/vs_c/run.py`, calibration loop `while run(build_ax("O1"), ...)[0] < a.min_time`: the exit code is ignored. An Axiom program that crashes early doubles `ROUNDS` until the build fails with `AX_TYPE_LITERAL_OUT_OF_RANGE`. The command still fails, but with the wrong message. Stop on a non-zero exit code.
- N2 `fuzz_native.py` cannot emit statics or thread-locals. Even with random thread-local reads inside expressions (200 programs, 2528 reads) it did not find the known fault; only the statement shape above did. It also has no integer `-`, masks operands so arithmetic overflow is never reached, and has no arrays, slices, structs as values, enums or closures. T799l and drafts 1 to 4 should not rely on it alone; adding the statement shape and unmasked multiplications would be cheap.
- N3 `slot_to_vreg.patch` contains the thread-local hunks and does not apply over the T799k work now in `compiler/target/x64/frame.ax`; rebase it after T799k.
- N4 "no inlining in any build": the comptime specialisation does copy a callee into the caller (`opt_pe_inline_call`, driver/pipeline.ax:6443). General inlining is indeed absent.

## Files changed
- _workspaces/reports/T799j-qa.md

VERDICT: PASS round=0
