# T522 report

## Summary
Implemented E13.5 (`SPEC-54`, `REQ-FFI-041`, `REQ-FFI-093`, `REQ-ABI-096`, `REQ-ABI-105`): `--panic abort|unwind` compilation strategy, `@no_panic` static verification, MIR unwind cleanup edge synthesis with FFI no-unwind abort barriers and double-panic guards, and oracle stack unwinding with `std.panic.catch_unwind` / `std.panic.resume_unwind`.

Key changes:
- **Diagnostic codes (`compiler/diag/code.ax`)**: Added `AX_DRIVER_INVALID_PANIC_STRATEGY` (332), `AX_PANIC_FORBIDDEN_IN_NO_PANIC` (333), `AX_TYPE_INVALID_NO_PANIC_ATTR` (334), and `AX_FFI_INVALID_UNWIND_CONTRACT` (335) with canonical names and default messages (`SPEC-54 AXS-PAN-050`).
- **Driver & manifest panic strategy (`compiler/driver/{mod,opts,pipeline}.ax`, `compiler/types/types.ax`)**: Added `--panic abort|unwind` CLI option and `axiom.toml` `[package]` / `[profile.*]` `panic = "abort" | "unwind"` parsing, defaulting to `abort`, rejecting invalid strategies with `AX_DRIVER_INVALID_PANIC_STRATEGY` (exit code 2), rejecting `--panic unwind` under `--profile freestanding` / `kernel` with `AX_DRIVER_PROFILE_FORBIDDEN_CAP` (`data.capability = "unwind"`), and threading `panic_strategy` into `TypeInterner` (`SPEC-54 AXS-PAN-002`).
- **HIR & typeck attribute / `@no_panic` / FFI unwind validation (`compiler/hir/{hir,lower}.ax`, `compiler/types/check/{items,profiles}.ax`)**:
  - Parsed and propagated `@no_panic`, `@ffi_panic_adapter(error_code = <const_int>)`, and invalid cross-FFI unwind attributes (`@unwind`, `@ffi_unwind`).
  - Validated `@no_panic` placement (`AX_TYPE_INVALID_NO_PANIC_ATTR`) and verified `@no_panic` bodies against explicit `panic`/`assert`/`unreachable`, unproven checked arithmetic/shifts/casts/indexing, non-`@no_panic` callees, and unannotated `extern "C"` callees (`AX_PANIC_FORBIDDEN_IN_NO_PANIC`, `SPEC-54 AXS-PAN-014`, `AXS-PAN-023`).
  - Validated cross-FFI unwind contracts and `@ffi_panic_adapter` targets/return types (`AX_FFI_INVALID_UNWIND_CONTRACT`, `SPEC-54 AXS-PAN-022`).
  - Registered `std.panic.catch_unwind` and `std.panic.resume_unwind` intrinsics (`SPEC-54 AXS-PAN-004`).
- **MIR unwind cleanup edges & drop elaboration (`compiler/mir/{mir,builder,drop}.ax`)**:
  - Extended `MirBb` with `cleanup_kind` (`MIR_CLEANUP_RESUME`, `MIR_CLEANUP_FFI_ABORT`, `MIR_CLEANUP_DOUBLE_PANIC_ABORT`) and `MirBody` with panic/FFI boundary metadata.
  - Under `--panic unwind`, synthesized reverse-declaration-order cleanup chains wired to `call_unwind`, `assert_unwind`, and non-cleanup `drop_unwind`, with `MIR_CLEANUP_DOUBLE_PANIC_ABORT` on cleanup-block drop unwind edges (so panicking during a normal-exit `Drop.drop` unwinds normally while panicking inside `Drop.drop` during active unwinding immediately aborts) and `MIR_CLEANUP_FFI_ABORT` on `extern "C"` boundaries without `@ffi_panic_adapter` (`SPEC-54 AXS-PAN-010`, `AXS-PAN-011`, `AXS-PAN-012`, `AXS-PAN-020`).
- **Oracle unwinding & stdlib (`compiler/interp/{value,interp}.ax`, `std/panic/mod.ax`)**:
  - Added `std.panic` (`PanicError`, `catch_unwind`, `resume_unwind`).
  - Implemented `--panic unwind` vs `--panic abort` execution in the MIR interpreter, reverse-order `Drop` unwinding across frames, `catch_unwind` recovery (`Result.Ok`/`Result.Err`), `resume_unwind`, `@ffi_panic_adapter` error-code conversion, `extern "C"` boundary abort (exit code 101), and double-panic abort (exit code 101, `"panic in a destructor during unwinding"`).
- **Tests (`tests/ui/panic/`, `tests/run/panic_oracle/`)**: Added 5 UI/CLI/manifest tests and 7 oracle run tests (`// native-after: T523`).

## Files changed
- compiler/diag/code.ax
- compiler/driver/mod.ax
- compiler/driver/opts.ax
- compiler/driver/pipeline.ax
- compiler/hir/hir.ax
- compiler/hir/lower.ax
- compiler/interp/interp.ax
- compiler/interp/value.ax
- compiler/mir/builder.ax
- compiler/mir/drop.ax
- compiler/mir/mir.ax
- compiler/types/check/items.ax
- compiler/types/check/profiles.ax
- compiler/types/types.ax
- std/panic/mod.ax
- tests/run/panic_oracle/catch_unwind_ok_and_err.ax
- tests/run/panic_oracle/double_panic_abort.ax
- tests/run/panic_oracle/drop_normal_exit_panic_caught.ax
- tests/run/panic_oracle/drop_reverse_order_multi_frame.ax
- tests/run/panic_oracle/ffi_boundary_abort.ax
- tests/run/panic_oracle/ffi_panic_adapter.ax
- tests/run/panic_oracle/panic_abort_no_drop.ax
- tests/ui/panic/ffi_invalid_unwind_contract.ax
- tests/ui/panic/freestanding_unwind_forbidden.ax
- tests/ui/panic/no_panic_dom_bounds_sound.ax
- tests/ui/panic/no_panic_forbidden_ops.ax
- tests/ui/panic/no_panic_invalid_attr.ax
- tests/ui/panic/panic_cli_and_manifest.test
- tests/ui/panic/panic_cli_and_manifest_oracle.py

## Tests
All built and verified in clean snapshot `build-snap-T522`:
- `python tools/build_axiomc.py --stage 3 --out build`: `FIXED-POINT (O1) OK` (`sha256(axiomc2_O1) == sha256(axiomc3_O1) == 655d99e262c8459ae420cc168b284983584e82887eb71400b5c044cdca408bf8`, `STAGE0-GUARD OK`).
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter ui/panic --filter run/panic_oracle`: `TOTAL 26 PASS 12 FAIL 0 SKIP 14 XFAIL 0` (14 skips are native/diff modes gated by `// native-after: T523`).
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter diag_code_names --filter selfhost/mir --filter selfhost/verify --filter selfhost/interp_opt`: `TOTAL 23 PASS 23 FAIL 0 SKIP 0 XFAIL 0`.
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --smoke`: `TOTAL 57 PASS 57 FAIL 0 SKIP 0 XFAIL 0`.
- `python tools/archcheck.py`: `278 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T522`: exit 0 (28 source/test files + report).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Spec deviations
none

## Follow-ups
none

## Round 1
Fixed QA Round 0 Finding 1 (`compiler/types/check/profiles.ax`, `SPEC-54 AXS-PAN-014` rule 2.2):
- Replaced the single `guarded_idx_sym: u32` check with `PanBoundsGuard { idx_sym, has_const, const_upper, container_sym }`.
- `pan_extract_bounds_guard` now requires an unsigned index variable on the LHS of `<` and validates the RHS:
  - Constant non-negative integer `N`: elides `checked_bounds` on `base[idx]` only when `base` is a fixed-size array `[M]T` with `N <= M`.
  - `container.len()` or `len(container)` on a path symbol: elides `checked_bounds` on `base[idx]` only when `base` is the exact same `container` symbol.
  - Arbitrary variables or expressions on the RHS no longer establish a bounds guard.
- In `pan_check_no_panic_block`, mutating `idx_sym` or `container_sym` (assignment, `mut_view`, non-`len` method call, or nested control-flow block) invalidates the active guard for subsequent statements in the block.
- Added regression test `tests/ui/panic/no_panic_dom_bounds_sound.ax` covering valid dominating bounds (`idx < 4usize`, `idx < len(arr)`), cross-container rejection (`idx < len(a)` indexing `b[idx]`), and post-mutation rejection (`idx = idx.wrapping_add(1usize)` before `arr[idx]`).

Round 1 verification in `build-snap-T522`:
- `python tools/build_axiomc.py --stage 3 --out build`: `FIXED-POINT (O1) OK` (`sha256(axiomc2_O1) == sha256(axiomc3_O1) == 7c143201e71bfd192927800ada8e7c58d39e86d17d7df05825c28fb5a2f13698`, `STAGE0-GUARD OK`).
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter ui/panic --filter run/panic_oracle`: `TOTAL 31 PASS 15 FAIL 0 SKIP 16 XFAIL 0` (incl. QA's `no_panic_bogus_bound.ax`, `move_and_overflow_unwind.ax`, and new `no_panic_dom_bounds_sound.ax`; 16 skips gated by `// native-after: T523`).
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --smoke`: `TOTAL 57 PASS 57 FAIL 0 SKIP 0 XFAIL 0`.
- `python tools/archcheck.py`: `278 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T522`: exit 0 (0 REFUSED).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

STATUS: COMPLETE round=1
