# T799h report

## Summary
`verify_mir_own` (`compiler/verify/verifier.ax`) now does its row work by 8-byte words. Its CPU time on the bundle fell
from 20.5 s to 7.2 s (medians of 3 runs, 2.85 times; per pair 3.08, 2.99, 2.85). **The "at least three times lower"
criterion is therefore not safely met.** Half of what is left is `drop_zero_u8` in `compiler/mir/drop.ax`, outside this
task's paths; without it the ratio would be about 5. Verdicts and diagnostics are unchanged in everything compared.

Changes:
- Rows are padded with zero bytes to whole words and allocated 8-byte aligned. Zeroing, loading `cur` (which also
  tells whether the block is reachable) and the OR into a successor go by words. OR of words equals OR of the bytes
  for every state value; "changed" is true exactly when some byte gained a bit; no padding byte is ever set.
- The masked push patches the one byte of `cur`, calls the plain push and restores the byte.
- `bb_out` and the output comparison are removed. A successor's input only grows by OR, so pushing an unchanged output
  again changes neither a byte, `dirty` nor `changed`. The scratch arena per function goes from `2*bc*lc + lc` to
  `bc*stride + stride` bytes (slightly more than before only when a function has fewer than 7 locals).
- `verify_own_async_checks` takes the row stride.

The sources compile with the frozen axiom0 (stage 1 of the official build).

## Measured CPU time (base b002fc69)
`old.exe` = the same bundle with HEAD's `verifier.ax`, compiled by the new compiler (the change touches no code
generation). Both compiled the same new bundle at `-O1`, alternating, under `tools/bench/compile_speed/sample_profile.py
record ... --time-passes`; seconds = samples times CPU per sample. The machine was shared: load at run start 94, 100, 96,
33, 53, 62 %, with other agents' processes.

| run | `verify_mir_own` old / new | of it `drop_zero_u8` old / new | whole build CPU old / new | `time-own: verify_own` (wall) old / new |
|---|---|---|---|---|
| 1 | 26.5 / 8.6 | 5.0 / 4.4 | 201.8 / 181.5 | 14.4 / 6.0 |
| 2 | 20.3 / 6.8 | 3.7 / 3.5 | 158.1 / 137.6 | 11.2 / 4.5 |
| 3 | 20.5 / 7.2 | 3.4 / 4.0 | 153.9 / 148.8 | 11.3 / 4.8 |

- `drop_zero_u8` share of the remaining `verify_mir_own`: 51, 51 and 56 %. It is the needs-drop cache being cleared
  (`drop_get_needs_cache`, reached from `verify_own_type_needs_drop`).
- Without it: old 21.5 / 16.6 / 17.1 s, new 4.2 / 3.3 / 3.2 s, that is 5.1, 5.0 and 5.3 times. This is a subtraction
  from the profile, not a run with a changed `drop.ax`.
- The new byte-level helpers left: `verify_row_or`, `verify_row_load` and `verify_row_zero` together 1.8 to 2.3 s
  (before: push, copy, fill and compare loops 15 to 19 s).
- Whole self-build CPU: median 158.1 before, 148.8 after (runs include the sampler). The spread between runs is as large
  as the gain, so only the per-function figures are reliable.

## Equality
| check | command | result |
|---|---|---|
| fixed point | `python tools/build_axiomc.py` (snapshot) | `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, sha256 `c75aeab40ba0f95e...`, 13088768 bytes |
| bundle, old vs new compiler | `measure.sh` | `-O0` both `32db44831d47a9c5...`; `-O1` both `c75aeab40ba0f95e...` |
| `check`, every `.ax`/`.mir` of `tests/ui` and `tests/verify` | `python identity.py old.exe new.exe <snap> <work> ui` | 875 comparisons, 0 differ (exit code, stdout, stderr); 778 print diagnostics |
| programs of `tests/run`, `tests/diff`, `-O0` and `-O1` | same, `run` | 3454 comparisons, 0 differ; 3344 executables byte-identical, 110 failures identical |
| the 9 async compile-fail files of `tests/conformance/p11/e11_4_async` | `check`, by hand | same output, including view and guard across await |

Scripts and logs: `C:/Users/sp/AppData/Local/Temp/claude/s/392722426017/scratchpad/T799h/`
(`measure.sh`, `identity.py`, `summ.py`, `m/*.pkl`, `measure.log`, `build-b002fc69.log`, `memgate-b002fc69.log`,
`taskgate-b002fc69.log`).

## Tests
New: `tests/perf/own_scaling/verify_rows.py` and `.test`.
- 452 generated `.mir` bodies with 1, 2, 7, 8, 9, 63, 64 and 65 locals, the broken local first, last or at a word
  border: missing drop, double drop, use after move, use of a dead local, overwrite, joins, loops, unreachable block and
  drop-flag (masked edge) shapes, each with its sound counterpart.
- Random rows (1 to 80 locals, 1600 rounds each): the row helpers and both push functions, cut out of `verifier.ax`,
  against byte-by-byte versions; native `-O0`/`-O1` and interpreter. Breaking the loop bound or the "changed" result by
  hand made it fail.
- 59 of the bodies verified by the current verifier inside the interpreter.
- The whole test passes with the old and with the new compiler, and under `axtest` in the snapshot.

The two async checks of the verifier cannot be written as `.mir` text; they rest on the existing compile-fail tests.

Other runs, in the snapshot on b002fc69:
- `python tools/taskgate.py --task T799h --compiler build/axiomc2.exe --build-dir build --exclude-requires
  axiom0-internal -j 2` -> exit 0: `TOTAL 161 PASS 161 FAIL 0 SKIP 0`, BASELINE OK, archcheck clean, memgate PASS,
  WEAK-NATIVE 0. It includes `selfhost/verify`. The `use_after_dead` and `join_dead` cases were added after this gate run;
  the changed test was then run again alone and passed.
- The gate defers 12 selfhost ids. Run separately with `--no-cache`: `--filter selfhost/verify` 7/7,
  `--filter selfhost/own_mir_verify` 6/6. The other deferred ids (backend, driver, interp_opt, obj_link_driver, opt)
  were not run.
- `python tools/memgate.py --corpus full --build-log build.log` -> `MEMGATE PASS (8 workloads)`; `b2_json_fmt_O1`
  rss 39.1 MB (+1.3 %), arenas +0.2 %. The same small corpus with `old.exe` gives the same `b2` and `b4` figures
  (39.2 MB, +1.5 % arenas on `b4`), so those drifts are not from this change. `b5`/`b6` were not compared with `old.exe`.

## For the owner of the decision
The criterion fails only because of the cache clearing in `compiler/mir/drop.ax` (T799i has the drop cache). Either
accept 2.85 times here and let T799i remove the clearing (make it cheaper, or stop the verifier and drop elaboration
from invalidating each other's cache), or widen this task's paths. Nothing inside `verifier.ax` that was looked at
removes it: the verifier has no HIR to pass, which is what changes the cache key.

## Not covered
- HEAD moved to bddc2911 (T651m) after the build; it does not touch `compiler/verify`, and nothing was rebuilt on it.
- Linux was not run.

## Files changed
- compiler/verify/verifier.ax
- tests/perf/own_scaling/verify_rows.py
- tests/perf/own_scaling/verify_rows.test

STATUS: COMPLETE round=0
