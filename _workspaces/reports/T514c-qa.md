# T514c QA — E13.3 `PanicInfo` forwarding to `@panic_handler`

## Round 0

### Setup
- Gate run only in the snapshot `build-snap-T514c` (HEAD b69bb06a + 14 changed files). `taskctl.py changes T514c` printed only `stage` lines: no REFUSED.
- Own build, not the implementer's: `python tools/build_axiomc.py --out build` in the snapshot gave `BUILD-AXIOMC OK`, `seeded B==C`, `STAGE0-GUARD OK`, sha256 546b0756a7c026b2. This differs from the implementer's 8ffa5a02 only because the snapshot was refreshed afterwards (input manifests differ in unrelated files).
- The baseline compiler for byte comparisons is `build-snap-T514c/build-base/axiomc2.exe`. Its input manifest has the same `compiler/mir/builder.ax` sha256 as `git show HEAD:compiler/mir/builder.ax` (25f6f87a...), so it is a true HEAD build.

### Gate command (per-task scope)
`python tools/taskgate.py --task T514c --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --no-cache --json-out _workspaces/artifacts/taskgate-T514c.json`

Result: `TASKGATE T514c exit=0`, `axtest: TOTAL 933 PASS 931 FAIL 0 SKIP 0 XFAIL 0` (the 2 SKIPs are `requires axiom0-internal`: `mir/build/ice_unhandled.test`, `selfhost/drop/drop_oracle.test`). Failing ids: none. `archcheck: clean (270 files, 0 violations)`. `WEAK-NATIVE: 3 in the run; 0 in the task's own/changed tests`. Baseline OK. No UNMATCHED, UNRESOLVED or MAP-NOTE. Cache: 0 hits (`--no-cache`), no CACHE-MISMATCH.

| part | ids | results | PASS | FAIL |
|---|---|---|---|---|
| own (`tests/link/freestanding_panic_info`, changed link/std tests, my QA tests) | 22 | 44 | 44 | 0 |
| affected | 468 | 879 | 877 | 0 (2 SKIP) |
| smoke | 35 | 56 | 56 | 0 |
| total (dedup) | 501 | 933 | 931 | 0 |

Affected-set derivation (rules in `tools/axtest_affected.py`; full list in the JSON):
- `compiler/mir/builder.ax` maps to `tests/mir` (163 ids), `tests/conformance/p13/e13_1_unsafe_ffi_addr`, `tests/run/unsafe`, `tests/verify`, `tests/ui`, `tests/run` and the selfhost groups `selfhost/mir`, `selfhost/drop`. It also pulls the `bundles_current.test` of every bundle embedding `compiler.mir.builder`.
- The edited fixture `tests/link/freestanding/fixtures/fs_panic_handler.ax` selects the whole `tests/link/freestanding` directory.
- 14 heavy selfhost bundle runs are DEFERRED to the periodic full run (`affected.deferred`).

Extra targeted run, because the gate's own set might skip a requested group: `axtest.py ... --no-cache -j 2 --filter link/freestanding --filter std/freestanding_core --filter run/panic --filter run/assert --filter run/intrinsics --filter ui/freestanding --filter link/reach`
gave `TOTAL 155 PASS 155 FAIL 0 SKIP 0 XFAIL 0`, WEAK-NATIVE 0. This includes the T134 canaries `run/intrinsics/assert_false.ax` and `panic_abort.ax`, `run/panic_hook_slot/*`, `std/freestanding_core/panic_handler_fmt.ax` and `zero_os_imports.test`.

### Acceptance criteria
1. `tests/link/freestanding_panic_info/`: exact `panicked at <file>:<line>:<col>: <msg>` compare plus separate `info.line`/`info.col` checks, distinct exit codes, `exit: 77`, native and native-O1. Covers `panic("boom")`, a non-constant `Str`, `assert(false)`, an `i32` add overflow and an out-of-bounds index: all PASS in both legs. Native evidence is met: every test has `exit: 77` plus exact-text compare in the handler (non-zero exit, not assert-only).
2. `fn() -> never` handler (`handler_without_info.ax`) PASS. Image without a handler still traps: my run of `fs_panic_trap` gives `Illegal instruction` rc=132 in both builds, and the exe is byte-identical to baseline at O0 and O1. Hosted `run/panic_hook_slot` PASS.
3. Zero imports: `zero_imports.test` PASS (oracle builds a handler image with no FFI at O0/O1, empty import directory, runs its own mutation). `zero_os_imports.test` PASS.
4. Mutation proof (mine, in the snapshot only): `panic_boom.ax` `info.line != 70u32` changed to `71u32` gave `FAIL [native]: exit code 5, expected 77` and the same for `[native-O1]`, TOTAL 2 FAIL 2. The file was restored (`cmp` identical) and re-ran PASS 2/2. This also proves the reported line is exactly 70.
5. Report has `## Files changed` and `STATUS: COMPLETE round=0`.

### Hosted byte-identity (spec: hosted unchanged)
The script (scratchpad, not in the change set) built 58 programs x {-O0, -O1} with the HEAD compiler and with the snapshot compiler, then compared the exe sha256, exit code, stdout and stderr:
- my own hosted samples: add overflow (loop and straight), index out of bounds, division by zero, shift overflow, negate overflow, `u8` multiply loop overflow, non-constant `panic(msg)`, `assert`;
- `tests/run/intrinsics/*`, `tests/run/panic_hook_slot/*`, six `tests/run/basic` programs, `std/float_fmt/clamp_panic.ax`.

Result: every pair SAME, TOTAL DIFF 0. The runtime output is unchanged (`panic: arithmetic overflow`, `index out of bounds`, `division by zero`, `shift amount out of range`, `assertion failed`, `explicit panic`, all exit 101).

### Runtime/constant messages, location correctness
- Adversarial tests I added, all `modes: native` (native and native-O1), exact text, 1-based line and col computed by a generator from a marker at the panic expression:
  - `qa_div_zero` (`division by zero` at the `/` expression);
  - `qa_rem_zero` (`%`, same text);
  - `qa_neg_overflow` (`attempt to negate with overflow` at `-x`);
  - `qa_shift_overflow` (`attempt to shift left with overflow`);
  - `qa_sub_mul_overflow` (`u8` multiply in a loop, non-first iteration);
  - `qa_generic_closure` (panic in a generic fn instance called from a closure; the location is the panic expression, not the call, also at O1 where inlining happens);
  - `qa_multibyte_col` (a multibyte literal before the panic on the same line; col counts Unicode scalar values);
  - `qa_assert_msg_in_nested` (`assertion failed` from a method).
  All PASS at O0 and O1 (O1 inlining keeps the callee's location).
- A std-internal panic gives a deterministic path (`panicked at <std>/core/float.ax:540:13: min > max in clamp`): no host absolute path leaks into the image.
- `--profile kernel` also forwards (panic_boom exits 77).
- A panic inside the handler recurses until stack overflow (0xC00000FD). The baseline compiler behaves the same way (via the T513 thunk), so this is not a regression.

### Heap-free and imports
The descriptor is an ordinary stack local (`PanicInfo` aggregate, `view` borrow) and the constant fields are `.rdata` literals; the implementation calls no allocator. `zero_imports_oracle.py` verifies the empty import directory and IAT, and the freestanding handler tests have only the explicit `ExitProcess` import.

### Message format
`std.core.panic.PanicInfo.write_to` (outside this task's paths, unchanged) prints `panicked at <file>:<line>:<col>: <message>`, and `panicked: <message>` when `file` is empty (no location). The tests assert this exact format and the separate `line`/`col` fields. This matches the task text (`file`, 1-based line/col, fixed messages for compiler-inserted checks) and ADR-0058 D3. The fixed texts match ADR-0058 D3 (`attempt to add with overflow`, `index out of bounds`, `division by zero`, `assertion failed`). Judged conformant. It is not required that `write_to` print the path with `/` separators; the compiler provides them (`\` rewritten to `/`).

### `--interp` behaviour change (judgement)
Measured with the HEAD compiler and the snapshot compiler on the same programs, `run --interp --profile freestanding`:
- `fs_panic_handler.ax` / `panic_boom.ax` (handler calls the `ExitProcess` FFI): HEAD prints `panic: index out of bounds` (rc 101). Now it is a compile error `AX_FFI_NOT_IN_ORACLE` (rc 1), because the handler is now reachable from the MIR of `@entry`.
- A handler that is `loop {}`: HEAD prints `panic: explicit panic` (rc 101). Now it is `AX_DRIVER_INTERP_STEP_LIMIT` (rc 4).

Both follow from the interpreter executing the same MIR. Is this correct? The T513 report records the old behaviour ("in `--interp`, a panic prints the message and exits 101 even when a user `@panic_handler` exists") as an implementation limitation, not as a spec requirement. SPEC-52 AXS-FRE-011 item 2 only fixes the no-handler case (UD2 / 101). ADR-0058 D3 says nothing about `--interp`. Having the oracle execute the handler is the more faithful semantics. No gate test depends on the old behaviour: every handler test is `modes: native`, and the T513 oracle's interp legs (item 6) run `@entry` paths without a panic. I therefore judge it acceptable, and not a FAIL, but it is a behaviour change for programs that were previously interpretable, and the implementer's report line `Spec deviations: None` and the task's "Out of scope: --interp exits 101" are both stale. It needs a spec note (see follow-up F1). Test header comments that still say "`--interp` does not run user handlers (T513)" (`panic_boom.ax` and siblings, `std/freestanding_core/panic_handler_fmt.ax`) are now inaccurate (nit).

### Spec / process checks
- Edits are in `compiler/mir/builder.ax` (in `paths:`), tests, one fixture and the oracle of `tests/link/freestanding` (in `paths:`). No shared file (axtest.py, CMake, `diag/codes.def`, `driver/pipeline.ax`, `backend/session.ax`) was edited by this task. No new diagnostics. No BOOTSTRAP-SHORTCUT. The change is Axiom, not C, so the R7 scope check does not apply.
- Mode check: all new run tests are `modes: native` (the default adds native-O1) with the reason stated in their headers (direct FFI is native-only, ADR-0002). This is an accepted reason from axiom-testing.
- Resource rules: `-j 2`, one run at a time. At the end no `axiomc2`/`axiomc_A` process of mine remains. The scratch dir was removed.

### Findings (none blocking)
- No FAIL findings.

### Follow-ups (architect)
- F1. SPEC-52 (AXS-FRE-011) and the T513/T514c notes should state the new `--interp` semantics: a user `@panic_handler` is now executed by the oracle. A handler that uses FFI makes the image uninterpretable (`AX_FFI_NOT_IN_ORACLE`), and a spinning handler hits the step limit. Decide whether a cheap interpreter-level fallback to "message + exit 101" is wanted when the handler is not interpretable (the interpreter would have to catch the call to the handler).
- F2. Panics raised below MIR (LIR SIMD checks `lb_emit_simd_assert`, drop/async glue asserts from `compiler/mir/drop.ax` and `async_lower.ax`) still reach the handler through the T513 thunk with an empty `file` and zero `line`/`col`. AXS-FRE-011 item 3 says "every panic site"; the implementer already lists this as a follow-up. Please file a task.
- F3. Stale comments in the test headers (see above) can be fixed by whoever next touches those files.
- F4. Process note from the implementer's report (`taskkill /F /IM axiomc_A.exe` by image name could kill a parallel task's seed build). Reminder to use PID-based kill.
- F5. `mb_pi_str_view` reads a `Str`'s data pointer through `address_of(s) as *const *const u8`, which relies on the `Str` layout (ptr first). It works (the same trick is used in the tests) and is not a defect, but it is brittle if the layout changes.

## Files changed
- tests/link/freestanding_panic_info/qa_div_zero.ax
- tests/link/freestanding_panic_info/qa_rem_zero.ax
- tests/link/freestanding_panic_info/qa_neg_overflow.ax
- tests/link/freestanding_panic_info/qa_shift_overflow.ax
- tests/link/freestanding_panic_info/qa_sub_mul_overflow.ax
- tests/link/freestanding_panic_info/qa_generic_closure.ax
- tests/link/freestanding_panic_info/qa_multibyte_col.ax
- tests/link/freestanding_panic_info/qa_assert_msg_in_nested.ax
- _workspaces/reports/T514c-qa.md

VERDICT: PASS round=0
