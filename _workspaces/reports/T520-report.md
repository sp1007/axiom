# T520 report

## Summary
Delivered the E13.4 safety profiles, capability security, secure memory, and constant-time conformance suite under `tests/conformance/p13/e13_4_security_profiles/` (`SPEC-53`, covering `REQ-CAP-137`, `REQ-CAP-123`, `REQ-CAP-131`, and `REQ-CAP-010`, certifying `T517`, `T518`, `T519`, and `T535`).

### Conformance Coverage
1. **Executable positive tests (6 files, 18 runs across `interp`, `native`, `native-O1`, `0 WEAK-NATIVE`)**:
   - `sandbox_capability_exec_run.ax` (`--safety-profile sandbox`, `@forbid_unsafe`, `exit: 73`): end-to-end capability-only execution with zero ambient OS/stdio calls, exercising `Secret<[8]u8>`, `@constant_time` `ct_eq_bytes`/`ct_select_u64`/`ct_swap_if_u64`/`ct_copy_if_bytes`/`declassify`, `spectre_index`, `IoVec`/`IoVecMut` scatter/gather non-overlap, and `MappedRegion`.
   - `safe_profile_capabilities_run.ax` (`--safety-profile safe`, `@forbid_unsafe`): verifies `RootCaps` minting, `SandboxCaps` bundling, monotonic attenuation, and confinement denials across all 5 resource authority tokens (`FsCap`, `NetCap`, `EnvCap`, `ProcessCap`, `ClockCap`).
   - `buffer_pool_page_pin_run.ax` (`REQ-CAP-137`, `REQ-CAP-010`): verifies database `BufferPool` + RAII `PagePin` guard lifetimes, `page_view()`/`page_mut_view()`, eviction refusal (`EvictError.PagePinned`) while single or multiple `PagePin`s are live, deterministic unpinning on `Drop`, and successful eviction + slot reuse once all pins drop.
   - `secret_zeroize_and_ct_run.ax` (`REQ-OPT-353`, `AXS-SEC-020..024`): verifies non-elidable `Secret<[16]u8>` zeroize-on-drop (observed via `ManuallyDrop` + `drop_in_place` + `black_box`, surviving `-O1`), `SecretBytes`, `"<secret>"` redaction, `@constant_time` `ct_eq_bytes` (match, first/last byte diff, length diff), `ct_select_u8/u16/u32/u64/usize`, `ct_swap_if_*`, `ct_copy_if_bytes`, `declassify`, and `spectre_index`.
   - `ioguard_mapped_timer_run.ax` (`REQ-CAP-135`, `REQ-CAP-136`, `REQ-CAP-138`, `REQ-CAP-139`): verifies `IoVec`/`IoVecMut` pairwise non-overlap (including adjacent & empty segment edge cases), `MappedRegion` RW vs RO enforcement + bounds checks, and `TimerScope` deterministic firing, explicit cancel, and automatic cancellation on `Drop`.
   - `hardened_security_profile_run.ax` (`--safety-profile safe --hardened`, `@forbid_unsafe`, T535 integration): verifies KCFI indirect calls, `@constant_time` `ct_select_u64`/`ct_eq_bytes`, `spectre_index`, and `Secret<T>` redaction/zeroize-on-drop under combined safety profile + binary hardening.
2. **Compile-fail negative UI tests (8 files)**:
   - `ui_forbid_unsafe_and_policy_conflict.ax`: rejects all unsafe construct classes under `@forbid_unsafe` (`AX_SEC_UNSAFE_FORBIDDEN`) and rejects `@allow_unsafe` escalation (`AX_SEC_CONFLICTING_SAFETY_POLICY`).
   - `ui_sandbox_ambient_authority.ax` (`REQ-CAP-131`): rejects direct and transitive ambient OS calls (`File.open`, `file_open`, `print`, `args_count`, `Instant.now`, `exit`) with `AX_SEC_AMBIENT_AUTHORITY_FORBIDDEN` and `unsafe` blocks with `AX_SEC_UNSAFE_FORBIDDEN` under `--safety-profile sandbox`.
   - `ui_comptime_runtime_authority_isolation.ax` (`REQ-CAP-131`): rejects ambient OS calls in `const`/`comptime fn`/`comptime {}`, rejects `const`/`static` holding runtime capability tokens (`RootCaps`), and rejects `comptime fn`/`comptime {}` taking or capturing `view<FsCap>` (`AX_SEC_AMBIENT_AUTHORITY_FORBIDDEN`).
   - `ui_capability_forgery_and_private_caps.ax` (`REQ-CAP-010`, `REQ-CAP-123`): rejects casting/coercing `usize` or raw pointers into `view<T>`, `mut_view<T>`, `Str`, `FsCap`, or `NetCap` (outside and inside `unsafe`) with `AX_SEC_CAPABILITY_FORGERY`, and rejects struct-literal forgery of `FsCap`/`ClockCap` with `AX_NAME_PRIVATE`.
   - `ui_page_pin_outlives_owner.ax` (`REQ-CAP-137`, `REQ-CAP-010`): rejects moving/dropping a `PagePin` while a `view<PagePin>` or field `view<PageData>` is live, and moving `MappedRegion` while a `view<MappedRegion>` is live (`AX_CAP_OUTLIVES_OWNER`).
   - `ui_secret_no_copy.ax` & `ui_secret_bytes_no_copy.ax` (`AXS-SEC-020`): reject implicit copy / use-after-move on `Secret<u64>` and `SecretBytes` (`AX_MOVE_USE_AFTER_MOVE`).
   - `ui_constant_time_timing_leaks.ax` (`AXS-SEC-022..023`): rejects `@constant_time async fn` (`AX_SEC_INVALID_CONSTANT_TIME_ATTR`) and rejects secret-dependent branch, secret array indexing, secret pointer offset, variable-latency `/` and `%`, and non-`@constant_time` calls on secrets (`AX_SEC_TIMING_LEAK`).

## Files changed
- tests/conformance/p13/e13_4_security_profiles/buffer_pool_page_pin_run.ax
- tests/conformance/p13/e13_4_security_profiles/hardened_security_profile_run.ax
- tests/conformance/p13/e13_4_security_profiles/ioguard_mapped_timer_run.ax
- tests/conformance/p13/e13_4_security_profiles/safe_profile_capabilities_run.ax
- tests/conformance/p13/e13_4_security_profiles/sandbox_capability_exec_run.ax
- tests/conformance/p13/e13_4_security_profiles/secret_zeroize_and_ct_run.ax
- tests/conformance/p13/e13_4_security_profiles/ui_capability_forgery_and_private_caps.ax
- tests/conformance/p13/e13_4_security_profiles/ui_comptime_runtime_authority_isolation.ax
- tests/conformance/p13/e13_4_security_profiles/ui_constant_time_timing_leaks.ax
- tests/conformance/p13/e13_4_security_profiles/ui_forbid_unsafe_and_policy_conflict.ax
- tests/conformance/p13/e13_4_security_profiles/ui_page_pin_outlives_owner.ax
- tests/conformance/p13/e13_4_security_profiles/ui_sandbox_ambient_authority.ax
- tests/conformance/p13/e13_4_security_profiles/ui_secret_bytes_no_copy.ax
- tests/conformance/p13/e13_4_security_profiles/ui_secret_no_copy.ax

## Tests
All builds and tests ran inside isolated snapshot `build-snap-T520/` (`HEAD 33fd641`):
- `python tools/build_axiomc.py --out build-snap-T520/build --root build-snap-T520 --stage 2`: `BUILD-AXIOMC OK`, `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 14cc4cb3649cf759e74d33475f12f547d06c87da5e64db9d384b32d47d09574c`, `STAGE0-GUARD OK`.
- `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --no-cache -j 2 --verbose --filter conformance/p13/e13_4_security_profiles`: `TOTAL 26 PASS 26 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
- Native-evidence mutation spot-proof in `build-snap-T520/`: mutating `sandbox_capability_exec_run.ax` expectation `// exit: 73` -> `// exit: 74` produced `TOTAL 3 PASS 0 FAIL 3` (`interp`, `native`, `native-O1` all exited 73 vs expected 74); restoring passed `3/3`.
- `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --smoke`: `TOTAL 58 PASS 58 FAIL 0 SKIP 0 XFAIL 0`.
- `python tools/archcheck.py`: `277 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/reqcov.py --strict`: `COVERAGE OK` (`gaps: 0`).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T520`: verified clean (0 `REFUSED`).

## Spec deviations
none

## Follow-ups
none

STATUS: COMPLETE round=0
