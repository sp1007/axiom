# T576 report

## Summary
`panic("...")` now reports `panic: <text>` and records `PanicError.message == <text>` in the oracle and in native -O0 / -O1, for
every site kind. Two mechanisms, both keeping the built-in texts (`assertion failed`, `entered unreachable code`,
`arithmetic overflow`, ...) unchanged:

1. **Non-empty constant text** (a literal or a `const` string; the common case): the hosted `MIR_TERM_ASSERT` of the explicit panic
   carries the text in its existing `msg_ptr` / `msg_len` (MIR builder `mb_hosted_panic_text` -> `mb_emit_assert_text`). The oracle,
   the LIR `LIR_TERM_ASSERT` (abort) and the unwind panic block (`lb_emit_panic_block`) already forwarded these bytes, so no
   terminator layout changed.
2. **Any other `str`** (a runtime value, an empty literal): the builder emits the same `switch false -> fail` shape as the
   `@panic_handler` forwarding and, in `fail`, a call of the `panic` intrinsic item with the value copied to a temporary
   (`mb_emit_diverging_call`, factored out of `mb_pi_call_handler`). The oracle already raised the runtime text of a `panic` call
   (`eval_core_intrinsic`; the empty text was the only gap); the LIR call lowering treats a one-argument call of `panic` exactly like
   `resume_unwind` (raise through `__ax_unwind_raise` under `--panic unwind`; under `--panic abort` report through
   `__ax_unwind_report`, which prints `panic: <text>\n`). No MIR terminator or verifier shape change, so no ADR addendum is needed.

Supporting changes: the MIR text printer escapes the assert text (`"`, `\`, control bytes, non-ASCII as `\xHH`) and both MIR text
parsers (`mir.ax` and the verifier's standalone parser) decode the same escapes; the interpreter classifies a comptime panic whose
text is not a built-in check as `AX_CTM_PANIC` (previously decided by comparing with the three fixed texts); the `run` driver prints
`panic: ` + newline for an empty message (it skipped empty messages).

## Per-path result (message text carried; exact stderr / payload checked)
| Path | oracle (`--interp`) | native -O0 | native -O1 | test |
|------|--------------------|-----------|------------|------|
| uncaught, `--panic unwind`, literal | `panic: boom in inner`, exit 101, Drops run | same | same | `literal_uncaught_unwind` |
| `--panic abort`, literal | exact stderr, exit 101, no Drop | same | same | `literal_abort_exact`, `abort_mode_no_cleanup_run` |
| FFI barrier site (`extern "C"` panic, abort) | `panic: export panic` | same | same | `abort_mode_ffi_panic_site_run` |
| `catch_unwind` -> `Err(e)` -> `e.message` | literal text | same | same | `payload_message_run`, `catch_and_resume` |
| `resume_unwind(e)` | same text re-raised | same | same | `catch_and_resume` |
| panic two frames below the boundary | own literal | same | same | `catch_and_resume` |
| generic function | each instance | same | same | `generic_function_message` |
| text with spaces, quotes, `\n`, `\t`, `\\`, UTF-8 | byte exact | byte exact | byte exact | `payload_special_chars` |
| empty message (catch / uncaught abort) | `[]` len 0 / `panic: \n` | same | same | `empty_message`, `empty_message_uncaught` |
| message from a `const` | text of the const | same | same | `const_message` |
| non-literal `str` (param, call result, empty), unwind + uncaught | runtime text | same | same | `non_literal_str` |
| non-literal `str`, `--panic abort` | `panic: from a runtime str`, exit 101 | same | same | `non_literal_str_abort` |
| freestanding `@panic_handler` (`PanicInfo.message`, T514c) | unchanged (still the forwarded `Str`; `pi` path is taken before `mb_hosted_panic_text`) | unchanged | unchanged | `tests/link/freestanding_panic_info`, `freestanding_abort_handler_skips_drops_run` |
| built-in texts (overflow, division, bounds, assert, unreachable) | unchanged | unchanged | unchanged | `tests/run/panic*`, `tests/ui/panic`, e13_5 suite |

MIR text round trip (`msg_text_roundtrip.test`): the escaped text parses and re-prints byte for byte.

## Test results (own build `build-T576`, `axtest.py -j 2 --no-cache`)
- `panic_message` (new, 14 test files incl. `.test`), whole `conformance/p13/e13_5_panic_unwinding`, `run/panic*`, `ui/panic`,
  overflow, freestanding_panic_info, ctm_panic, float_fmt/clamp: 419 results, 418 PASS; the one failure
  (`qa_fiber_thread_mix` interp) was a wrong expectation of mine (`panic: race`, which the oracle does not print for contained panics);
  fixed to `panic: main end` (the final main-thread panic, printed by both). `WEAK-NATIVE 0`.
- Old compiler (`build/axiomc.exe`) on the new tests: 15/15 legs FAIL (the tests do detect the bug).
- Mutation proof (scratch root `build-T576/mutroot`, one expected text changed in `literal_abort_exact` and `catch_and_resume`):
  all 6 legs (interp, native, native-O1 of both) FAIL with the byte diff.

## Snapshot build and taskgate (`build-snap-T576`)
- `python tools/build_axiomc.py` in the snapshot: `FIXED-POINT (O1) OK` (sha256 axiomc2_O1 == axiomc3_O1 == 1a69f753...5d32, seeded B==C).
- `tools/taskgate.py --task T576 -j 2`: 1052 planned ids (own 15, affected 1024, smoke 36), `TOTAL 2058 PASS 2027 FAIL 31` (legs), archcheck clean,
  smoke-check OK, `WEAK-NATIVE 0` for own/changed tests. The 31 failing legs belong to 12 ids outside the baseline:
  `selfhost/driver/qa_driver_full_native`, `link/dll/gnu_ld_run.test`, `std/async/io/{async_file_overlapped,qa_file_edges}`,
  `std/async/reactor/{iocp_completion_wakeup,qa_reactor_timer_edge_cases}`, `std/async/waker_qa/qa_wake_during_poll` and five
  `conformance/p11/e11_6_async_io/*`. None involves panic text. They failed while three other agents and my own extra runs loaded the machine
  (file-creation errors `ERR create` / `ERR open_write`, a timer edge, a lost wake count, 400 s+ timeouts of the heavy selfhost/ld tests).
  Rerun alone on the same snapshot compiler (`axtest.py -j 2 --no-cache`): all 59 legs of those ids PASS
  (`qa_driver_full_native` 14 min, `gnu_ld_run` also PASS alone). The gate verdict as printed is therefore `exit=1` (load flakiness), not a defect
  of T576; QA should rerun those ids on a quiet machine (`async` tests share temp file names across concurrent agents).

## Decisions / deviations to review
- **Paths widened** (task file edited; all are direct consequences of the fix):
  - `compiler/interp/interp.ax` moved from `locks:` to `paths:` (no other task holds it).
  - `compiler/driver/pipeline.ax` (one line: the `run` driver printed the panic report only for a non-empty message).
  - `compiler/verify/verifier.ax` (standalone MIR text parser decodes the escaped assert text; the verifier rules are unchanged).
  - Nine more test files pinned the old text `explicit panic` for explicit panics and would fail after the fix:
    `tests/run/panic_hook_slot/*` (5 `.ax` + `qa_two_modules_oracle.py`), `tests/run/panic_native/{qa_realigned_regs_restore,uncaught_root_panic}.ax`,
    `tests/std/float_fmt/clamp_panic.ax`. Expectations now name the literal text (`clamp` reports the std literal `min > max in clamp`).
    `isel.ax` stayed in `locks:` (not needed; abort-mode text goes through the existing pipeline path).
- `lb_sym_is(isv, "panic")` is name based like the existing `catch_unwind` / `resume_unwind` hooks: a user function named `panic` taking one
  argument that is lowered as a MIR call would be treated the same way. Explicit `panic(..)` intrinsic calls reach LIR as calls only
  from the new builder path.
- Abort-mode non-literal text goes through `__ax_unwind_report`; referencing a `__ax_unwind_*` symbol makes the linker emit the unwind runtime
  (and `__ax_main_guard`) in that image. A message longer than 1000 bytes is truncated by that routine (same as the uncaught-unwind report).
  Constant texts in abort mode are exact for any length (static `.rdata`).
- Comptime: a `panic("...")` whose text equals a built-in check text (for example `panic("arithmetic overflow")`) is classified by that text, not
  as `AX_CTM_PANIC` (edge case; the common comptime path calls the intrinsic directly and is unchanged).

## Follow-ups
- None blocking. Optional: the name-based `panic` hook could become an attribute-based check once LIR carries item attributes.

## Files changed
- compiler/mir/builder.ax
- compiler/mir/mir.ax
- compiler/lir/builder.ax
- compiler/interp/value.ax
- compiler/interp/interp.ax
- compiler/driver/pipeline.ax
- compiler/verify/verifier.ax
- tests/conformance/p13/e13_5_panic_unwinding/abort_mode_no_cleanup_run.ax
- tests/conformance/p13/e13_5_panic_unwinding/unwind_uncaught_root_run.ax
- tests/conformance/p13/e13_5_panic_unwinding/payload_message_run.ax
- tests/conformance/p13/e13_5_panic_unwinding/abort_mode_ffi_panic_site_run.ax
- tests/run/panic_hook_slot/hook_registered_main_panic.ax
- tests/run/panic_hook_slot/no_hook_panic.ax
- tests/run/panic_hook_slot/qa_exit101_fiber_on_thread.ax
- tests/run/panic_hook_slot/qa_fiber_thread_mix.ax
- tests/run/panic_hook_slot/qa_hook_cleared.ax
- tests/run/panic_hook_slot/qa_two_modules_oracle.py
- tests/run/panic_native/qa_realigned_regs_restore.ax
- tests/run/panic_native/uncaught_root_panic.ax
- tests/std/float_fmt/clamp_panic.ax
- tests/run/panic_message/literal_uncaught_unwind.ax
- tests/run/panic_message/literal_abort_exact.ax
- tests/run/panic_message/payload_special_chars.ax
- tests/run/panic_message/empty_message.ax
- tests/run/panic_message/empty_message_uncaught.ax
- tests/run/panic_message/const_message.ax
- tests/run/panic_message/catch_and_resume.ax
- tests/run/panic_message/generic_function_message.ax
- tests/run/panic_message/non_literal_str.ax
- tests/run/panic_message/non_literal_str_abort.ax
- tests/run/panic_message/msg_text_roundtrip.mir
- tests/run/panic_message/msg_text_roundtrip.test
- tests/run/panic_message/qa_long_literal_abort.ax
- tests/run/panic_message/qa_long_literal_catch.ax
- tests/run/panic_message/qa_nested_and_chosen.ax
- tests/run/panic_message/qa_user_fn_named_panic.ax
- _workspaces/reports/T576-report.md

## Fix round 1
QA verdict FAIL round=0 (`_workspaces/reports/T576-qa.md`). Findings and fixes:

1. **User function named `panic` hijacked by the native call lowering.** `compiler/lir/builder.ax`: new
   `lb_fn_sym_is_intrinsic(b, sym_v)` (looks the callee item up the same way `get_fn_sym_name` does, symbol cache then the item
   list, and tests `has_intrinsic_attr`). `lower_call_terminator` now treats a one-argument call as `catch_unwind` /
   `resume_unwind` / `panic` only when the callee item is an `@intrinsic` item (std declares all three with `@intrinsic`;
   the MIR builder's call of the `panic` item is that same intrinsic item). A user `fn panic(code: i32) -> i32` has no
   such attribute and is lowered as an ordinary call. The check was applied to all three names (QA follow-up: `catch_unwind` /
   `resume_unwind` had the same weakness). Regression test: `tests/run/panic_message/qa_user_fn_named_panic.ax` (interp,
   native, native-O1: stdout `user-panic-ran`, exit 7) now PASS.
2. **`qa_fiber_thread_mix` racy stderr.** The racing thread `d` now panics with the same text `race` as the 60 racing fiber
   panics (a distinct text made the position of that line vary). The text propagation itself stays covered by the
   non-racing `panic_message` tests; the oracle of `link/dll/gnu_ld_run.test` is unchanged. Ten consecutive native runs:
   stderr md5 identical (`69288e82...`), exit 101 each time.
3. **Files changed** now lists the four QA-added tests (above).

Verification (snapshot `build-snap-T576`, refreshed after the edits; T557's two `interp.ax` hunks that reference a module not
in the snapshot were removed from the snapshot copy only, the main tree is untouched): `build_axiomc.py --out build
--opt both`: `FIXED-POINT (O1) OK` (sha256 02517867dfabd815...), `FIXED-POINT (O0) OK` (e5ba430244e6d23e...),
`STAGE0-GUARD OK`. `axtest.py --no-cache -j 2` on `run/panic_message`, `run/panic_hook_slot`, `run/panic_native`:
TOTAL 116 PASS 116 FAIL 0, `WEAK-NATIVE 0`. Second run (`--no-cache -j 2 --timeout-scale 3`): `link/dll/gnu_ld_run.test`,
`conformance/p13/e13_5_panic_unwinding`, `run/panic*` (incl. `panic_oracle/catch_unwind_*`), `ui/panic`,
`freestanding_panic_info`, `ctm_panic`, `float_fmt/clamp`: TOTAL 252 PASS 252 FAIL 0, `WEAK-NATIVE 0`
(`gnu_ld_run` PASS, so the byte-exact stderr oracle is deterministic again). Comptime panic classification and the
1000-byte runtime-text truncation are untouched by this round. Not rerun by me: the full taskgate (the machine is shared with another gate).

STATUS: COMPLETE round=1
