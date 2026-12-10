# T514c report — E13.3 `PanicInfo` forwarding to `@panic_handler`

## Summary

In a freestanding / kernel image with a user `@panic_handler`, every panic site built by the MIR builder now hands the
handler a `PanicInfo { message, file, line, col }` with the real message and the 1-based location of the panic
expression (SPEC-52 AXS-FRE-011 item 3, ADR-0058 D3). Hosted images are unchanged.

Design (all in `compiler/mir/builder.ax`):

- Mode: `mb_pi_enabled` turns forwarding on once per builder when `thir.interner.fixed_unhosted` is set (the driver
  derives it from `--profile freestanding|kernel`, T504) and the HIR has a `@panic_handler` fn whose signature is
  `fn() -> never` or `fn(view<S>) -> never` with a 40-byte `S` (typeck already checks the `PanicInfo` name). Two
  `MirBuilder` fields hold the state (`pi_state`, `pi_handler`). Hosted builds never enter this path, so their MIR,
  LIR and bytes are unchanged.
- Lowering: `mb_emit_assert` (all explicit `panic(msg)` / `unreachable()` / `assert(c)` and compiler-inserted
  overflow, bounds, division, shift and char checks) becomes, in forwarding mode,
  `switch cond { expected => ok, otherwise => fail }`, and `fail:` builds the descriptor as an ordinary local
  (`info = PanicInfo { message, file, line, col }`), borrows it (`v = view(info)`) and calls the handler
  (`call handler(v) -> never`, then an unreachable block). A `fn() -> never` handler is called without arguments.
- Message: the `Str` operand of `panic(msg)` (constant or not) is the first aggregate operand, so a non-constant
  message lives in the stack slot of the descriptor (REQ-RT-018: no heap). Compiler-inserted checks use fixed texts:
  `attempt to add/subtract/multiply/divide with overflow`, `attempt to calculate the remainder with overflow`,
  `attempt to negate with overflow`, `attempt to shift left/right with overflow`, `index out of bounds`,
  `division by zero`, `assertion failed`, `entered unreachable code`, `invalid char value`.
- Location: `source_db_line_col` on the span of the panic expression (`line`, `col` in Unicode scalar values, both
  1-based); `file` is `source_db_path` (the path as given to the compiler) with `\` rewritten to `/`. Constant
  strings are `.rdata` string literals (ADR-0004).
- Why MIR and not LIR/isel: the descriptor is ordinary MIR, so every pass handles it without new cases. An extra
  message operand on `MIR_TERM_ASSERT` would be invisible to the inliner (`compiler/opt/inline` remaps only
  `cond`), DCE, the ownership checkers and the verifier, all outside this task's paths; with the call form `-O1`
  inlining, DCE and the verifiers need no change. The LIR, isel, backend session and pipeline needed no edit.
- Remaining sub-MIR panics (SIMD checks emitted directly in LIR, drop/async glue asserts) still go through the T513
  `axiom_panic` thunk: message only, empty file, zero location (unchanged behaviour, noted as follow-up).
- `--interp`: the interpreter executes the same MIR, so in an image with a handler it now calls the handler instead
  of exiting 101 (the semantic oracle and native agree). Images without a handler keep the `ud2` trap natively and
  exit 101 under `--interp` (unchanged, checked by the T513 oracle).

## Files changed

- compiler/mir/builder.ax
- tests/link/freestanding_panic_info/panic_boom.ax
- tests/link/freestanding_panic_info/panic_dynamic_message.ax
- tests/link/freestanding_panic_info/assert_false.ax
- tests/link/freestanding_panic_info/add_overflow_i32.ax
- tests/link/freestanding_panic_info/index_out_of_bounds.ax
- tests/link/freestanding_panic_info/handler_without_info.ax
- tests/link/freestanding_panic_info/zero_imports.test
- tests/link/freestanding_panic_info/zero_imports_oracle.py
- tests/link/freestanding_panic_info/fixtures/zero_imports_panic.ax
- tests/link/freestanding/fixtures/fs_panic_handler.ax
- tests/link/freestanding/freestanding_image_oracle.py
- tests/std/freestanding_core/panic_handler_fmt.ax
- _workspaces/reports/T514c-report.md

## Tests

Snapshot `build-snap-T514c` (HEAD b69bb06 + this change set). The compiler was built with
`python tools/build_axiomc.py --out ../build-T514c`: BUILD-AXIOMC OK, fixed point B==C,
sha256 8ffa5a0281cace9b. The baseline was the same snapshot before the edits, in `build-snap-T514c/build-base`,
sha256 9dbb7caf7a2bbe83. All runs used `-j 2`.

- Task, freestanding, panic and assert tests:
  `axtest.py --compiler ../build-T514c/axiomc.exe --no-cache -j 2 --filter link/freestanding --filter std/freestanding_core --filter run/panic --filter run/assert --filter run/intrinsics`
  gave **TOTAL 118 PASS 118 FAIL 0**. That covers `link/freestanding_panic_info` (6 run tests x native/native-O1 plus
  `zero_imports.test`), `link/freestanding` (the T513 oracle with the updated `fs_panic_handler`),
  `link/freestanding_reachability`, `std/freestanding_core` (`panic_handler_fmt` now checks the exact text and
  location, and `zero_os_imports.test`), `run/panic_hook_slot` and the `run/intrinsics` canaries `assert_false` and
  `panic_abort`.
- Selfhost groups of the changed module (`axtest.py --affected compiler/mir/builder.ax`, that is `selfhost/mir`,
  `selfhost/drop`, plus every `bundles_current.test` that embeds `compiler.mir.builder`): **TOTAL 22 PASS 22**. The 14
  heavy bundle runs are DEFERRED by the affected rule and left to the periodic full run.
- Smoke: `axtest.py --smoke -j 2` gave **TOTAL 58 PASS 58**. Its 3 WEAK-NATIVE lines are pre-existing smoke picks
  unrelated to this change.
- Acceptance checks:
  - `panic("boom")` gives `panicked at tests/link/freestanding_panic_info/panic_boom.ax:70:9: boom`.
  - A non-constant `Str` message: `panic_dynamic_message.ax`.
  - `assert(false)` gives `assertion failed` at the call.
  - An `i32` add overflow gives `attempt to add with overflow` at the `+` expression.
  - An out-of-bounds index gives `index out of bounds`.
  - A `fn() -> never` handler: `handler_without_info.ax`.
  - Each case runs native and native-O1, has distinct exit codes per mismatch, and exits 77 on success.
- Zero OS imports: `zero_imports_oracle.py` builds a handler image with no FFI at `-O0` and `-O1`. The import
  directory and IAT are empty, there is no `KERNEL32` string, and the handler matches the exact text, so it raises
  `int3` (STATUS_BREAKPOINT). The same oracle covers a no-handler image (`fs_panic_trap`): it still traps with `ud2`
  and has no imports.
- Hosted panic output is byte-identical. 26 hosted builds compiled with the baseline and with the final compiler
  (`run/intrinsics/*` and `run/panic_hook_slot/*`, at `-O0` and `-O1`) give the same exe sha256, exit code, stdout and
  stderr (`panic: explicit panic`, `panic: assertion failed`, `panic: index out of bounds`, ...). The comparison script
  lives in the scratchpad and is not part of the change set.
- Mutation proof:
  - In the snapshot, the expected line in `panic_boom.ax` was changed from `70` to `71`. The result was
    `FAIL ... [native]` and `[native-O1]: exit code 5, expected 77`, TOTAL 2 FAIL 2. The file was then restored and
    checked byte-identical with `cmp`.
  - `zero_imports_oracle.py` runs its own mutation on every run (expected line 46 changed to 47). It must end with
    STATUS_ILLEGAL_INSTRUCTION, and it does.

## Spec deviations

None.
- The formatted text comes from the existing `std.core.panic.PanicInfo.write_to`:
  `panicked at <file>:<line>:<col>: <message>`. That module is outside this task's paths and is unchanged. The tests
  assert that exact form.
- `col` counts Unicode scalar values, which equals bytes for the ASCII test sources.

## Follow-ups

- Panics raised below MIR still go through the T513 thunk with the message only and no location (file empty, line
  and col zero). These are the SIMD checks emitted directly in LIR (`lb_emit_simd_assert`) and the asserts built by
  `compiler/mir/drop.ax` and `compiler/mir/async_lower.ax`. Proposal: route them through the same MIR lowering, or
  give the thunk a location argument (E13.3 polish, low priority).
- `--interp` now calls a user `@panic_handler` because it runs the same MIR. A handler that relies on FFI therefore
  needs `modes: native`, which all current handler tests already declare. The architect may want to note this
  change to the T513 interp decision in SPEC-52.
- Process note: while restarting my own interrupted build, I ran `taskkill /F /IM axiomc_A.exe`. That kills by image
  name. Only my own seed process appeared in `tasklist` at that moment, but a parallel task's seed build with the
  same image name would also have been stopped.

STATUS: COMPLETE round=0
