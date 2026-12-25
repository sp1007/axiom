# T599d — QA gate

## Round 0

Paused for quota; no verdict yet.

### Done
- `taskctl changes T599d`: no REFUSED line with the test below listed. Commit set: the two reports, `compiler/mir/builder.ax`, `tests/run/char_zero/{char_zero,qa_literal_values}.ax`.
- `build-snap-T599d/build/axiomc2.exe` (sha256 423197b2a22bef3a...): all 342 source hashes in its `.inputs.json` match the snapshot sources.
- Code review: the deleted second readings only differ from the decoded value when the decoded value is 0; token copies (`copy_token_into`, `hir_copy_token`, `tc_fold_neg_literal`) keep `char_val`, `int_val`, `str_len`; compiler-built literals (`dg_u32`, `make_int_literal`, attribute literal) do not rely on the old re-reading. No finding.
- Added `tests/run/char_zero/qa_literal_values.ax` (expected output computed in Python: u128/i128 limits and low-64-bits-zero values, all bases, patterns, ranges, const/static, all char and byte escapes, integer literals in float context, float literals, derive, comptime). New compiler: interp, -O0, -O1 match. HEAD builder (`build-snap-T651f/build/axiomc2.exe`, read-only): fails on `'\x00'`, `'\u{0}'`, `'\u{000000}'` and a comptime `'\u{0}'` (117/120 instead of 0).
- Task gate (`tools/taskgate.py --task T599d -j 2`): exit 0, 502 ids, `TOTAL 935 PASS 933 FAIL 0 SKIP 2 XFAIL 0`, archcheck clean, MEMGATE PASS (5 workloads), 0 WEAK-NATIVE in own tests, 14 heavy selfhost ids deferred. Log: `_workspaces/artifacts/T599d/gate-qa.log` (taskgate Markdown block from line 509; paste here).
- `inspect --emit=mir`, old against new, over 1882 files (tests/run, tests/diff, std, examples): 6 differ, 1823 identical with exit 0.

### Left
1. Explain the 4 MIR differences outside `char_zero` before the verdict (script: scratchpad `T599d-qa/mirdiff.py`):
   - `tests/run/async/addr_stable_locals/tcp_local_stream.ax`
   - `tests/run/async/oracle_determinism/borrow_programs.ax`
   - `tests/run/async/oracle_trace/nested_cancellation_trace.ax`
   - `tests/run/async/qa_nested_cancel_reverse_drop_order.ax`
   Possible causes, not checked: a fixed zero literal; a difference of the reference binary from HEAD (it is from another snapshot); non-determinism in async lowering (run each compiler twice).
2. Paste the taskgate block; native-evidence mutation spot-proof on `char_zero`; final verdict line.

## Files changed
- tests/run/char_zero/qa_literal_values.ax
