# T519 report

## Summary
Implemented `std/security` (`SPEC-53`, E13.4, covering `REQ-CAP-135`, `REQ-CAP-136`, `REQ-CAP-138`, `REQ-CAP-139`, and `REQ-OPT-353`) providing zeroize-on-drop `Secret<T>` and `SecretBytes`, the `Zeroize` trait and optimization-proof barriers, `@constant_time`-verified constant-time primitives, unforgeable OS resource authority capability tokens with monotonic attenuation, and zero-copy I/O / mapping / timer lifetime guards.

### Key Design Choices
1. **Secure Memory & Zeroize-on-Drop (`std/security/secret.ax`, `AXS-SEC-020..021`, `REQ-OPT-353`)**:
   - Defined compiler-intercepted barriers matching T518's MIR/LIR lowering hooks: `zeroize_memory(ptr, count)`, `black_box<T>(val)`, `declassify<T>(val)`, and `spectre_index(idx, bound)`.
   - Implemented `pub trait Zeroize` with impls for all integer primitives (`u8..usize`, `i8..isize`), `bool`, fixed key arrays (`[16]u8`, `[32]u8`, `[64]u8`), `String`, `Secret<T>`, and `SecretBytes`, plus `zeroize_slice` and `zeroize_value`.
   - Implemented `@secret pub struct Secret<T>` (move-only, never `Copy`, `impl<T> Drop` scrubs `self.inner` via `zeroize_memory`, explicit `clone_secret`, `expose_secret`/`expose_secret_mut`, `zeroize_now`, and redacted `"<secret>"` formatting via `display`, `debug`, `fmt_display`, `fmt_debug`, `fmt_buf`) and heap-backed `SecretBytes` (scrubs full capacity before `heap_free` in `Drop`).
   - Kept struct fields module-private and routed field access from `impl` methods through module-private helper functions (matching `std/text/string.ax` / `std/time/time.ax`) so external struct-literal forgery is rejected with `AX_NAME_PRIVATE` while working around a current compiler limitation where `impl` methods do not populate `HirItem.module_path` for `check_field_vis`.
2. **Constant-Time Primitives (`std/security/ct.ax`, `AXS-SEC-024`)**:
   - Implemented `@constant_time` `ct_select_u8`, `ct_select_u16`, `ct_select_u32`, `ct_select_u64`, `ct_select_usize` (intercepted by MIR builder to `LIR_INST_CT_SELECT` / `CMOVNE`, with overflow-free signed-negation bitwise-mask fallback bodies), `ct_eq_u8..usize`, `ct_eq_bytes` (full XOR accumulation without early exit), `ct_swap_if_u8/u32/u64/usize`, `ct_copy_if_bytes`, and `ct_swap_if_bytes`.
3. **Unforgeable Resource Authority Capabilities (`std/security/cap.ax`, `AXS-SEC-010`, `AXS-SEC-012`)**:
   - Implemented `SecurityError`, permission masks (`FS_PERM_*`, `NET_PERM_*`), `FsCap`, `NetCap`, `EnvCap`, `ProcessCap`, `ClockCap`, `SandboxCaps`, and `RootCaps` with private fields.
   - `FsCap.attenuate_subpath` / `resolve_path` enforce directory confinement by rejecting `..`, leading `/` or `\`, drive prefixes (`C:`), colons, empty paths, and NUL bytes (`SecurityError.PathTraversalDenied`) and monotonically mask permissions (`self.perm & perm_mask`).
   - `NetCap.attenuate_endpoint` / `check_connect` / `check_bind`, `EnvCap.attenuate_prefix` / `get`, `ProcessCap.attenuate_program` / `check_program`, and `ClockCap.attenuate` / `monotonic_ns` enforce monotonic attenuation and host-intrinsic delegation.
4. **Zero-Copy I/O, MappedRegion & TimerScope Guards (`std/security/ioguard.ax`, `AXS-SEC-013`, `REQ-CAP-135/136/138/139`)**:
   - Implemented `IoSlice`, `IoSliceMut`, `IoVec` (`gather_into`), and `IoVecMut` (`try_push`, `validate_disjoint`, `scatter_from`) enforcing pairwise non-overlap across mutable segments (`SecurityError.OverlappingIoSegments`).
   - Implemented `MappedRegion` (owned anonymous / read-only byte mapping with deterministic zeroize + free in `Drop`, read-only write rejection with `SecurityError.PermissionDenied`, and bounds validation).
   - Implemented `TimerScope` (structured RAII scope whose `Drop` and `cancel_all` deterministically cancel and drain all pending timers, invoking `on_cancel` cleanup callbacks so callbacks never outlive captured resources).

## Files changed
- std/security/cap.ax
- std/security/ct.ax
- std/security/ioguard.ax
- std/security/mod.ax
- std/security/secret.ax
- tests/std/security/cap_private_fields_neg.ax
- tests/std/security/capabilities_run.ax
- tests/std/security/capabilities_run.stdout
- tests/std/security/ct_primitives_run.ax
- tests/std/security/ct_primitives_run.stdout
- tests/std/security/ct_secret_branch_neg.ax
- tests/std/security/ioguard_run.ax
- tests/std/security/ioguard_run.stdout
- tests/std/security/sandbox_std_security_ok.ax
- tests/std/security/secret_no_copy_neg.ax
- tests/std/security/secret_zeroize_run.ax
- tests/std/security/secret_zeroize_run.stdout

## Tests
All builds and tests ran inside isolated snapshot `build-snap-T519/` (`HEAD f9b8661`):
- `python tools/build_axiomc.py --out build-snap-T519/build --root build-snap-T519 --stage 2`: `BUILD-AXIOMC OK` (`FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, `axiomc2.exe` sha256=`bf5d0e791af8bd1d57ca2b70eec37a7627b5e2b8844cf22d01962d1fd03148f9`).
- `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --no-cache -j 2 --verbose --filter std/security`: `TOTAL 16 PASS 16 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
- `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --filter constant_time`: `TOTAL 13 PASS 13 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
- `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --smoke`: `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`.
- `python tools/archcheck.py`: `277 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T519`: verified clean (0 `REFUSED`).

## Spec deviations
none

## Follow-ups
- Compiler `check_field_vis` (`compiler/types/check/exprs.ax:635`): methods inside `impl` blocks currently do not inherit the enclosing module's `module_path` on `HirItem`, causing `AX_NAME_PRIVATE` when an `impl` method accesses a private field of a struct in the same module. `std/security` cleanly delegates field access to module-private free functions so fields remain private/unforgeable; fixing `HirItem.module_path` propagation for `impl` methods in `compiler/hir/` would allow direct private-field access inside `impl` blocks.

STATUS: COMPLETE round=0
