# T477 report

## Summary
Implemented runtime x86-64 CPU feature detection (`CPUID`/`XGETBV`) in `std.arch` and deterministic MIR interpreter feature simulation (`--interp-cpu-features`) per `SPEC-44 §3` (`AXS-CPU-020`..`023`, `REQ-SIMD-095`, `REQ-SIMD-257`):

1. **`std/arch/x86_64.ax` (`AXS-CPU-020`)**:
   - Added `@repr(C) @derive(Copy) pub struct CpuidResult { eax, ebx, ecx, edx: u32 }`.
   - Added `@inline(never) pub fn cpuid_count(leaf: u32, subleaf: u32) -> CpuidResult` and `@inline(never) pub fn xgetbv(xcr: u32) -> u64`. (`@inline(never)` ensures `-O1` preserves the call site for native x64 isel lowering and oracle interception without requiring edits to the compiler's `typeck` `@intrinsic` allowlist outside T477's locks.)
2. **Native x86-64 codegen (`compiler/target/x64/encode.ax`, `compiler/target/x64/isel.ax`)**:
   - Added `x64_cpuid` (`0F A2`), `x64_xgetbv` (`0F 01 D0`), and `xgetbv` mnemonic encoding in `x64_encode_inline_asm_line`.
   - Lowered `cpuid_count` and `xgetbv` calls inline at `LIR_INST_CALL` in both raw (`-O0`) and optimized (`-O1`) isel: `cpuid_count` saves `sret` (`RCX`) in `R10` and callee-saved `RBX` in `R9`, loads `EAX = leaf` (`EDX`) and `ECX = subleaf` (`R8D`), executes `CPUID` (`0F A2`), writes `(EAX, EBX, ECX, EDX)` to `[R10 + 0..12]`, restores `RBX`, and returns `RAX = R10`; `xgetbv` executes `XGETBV` (`0F 01 D0`) on `ECX` and combines `(RDX << 32) | RAX`.
3. **Runtime feature detection library (`std/arch/detect.ax`, `AXS-CPU-021`..`022`)**:
   - Implemented `probe_x86_features()` querying CPUID leaves `0`, `1`, `7`, `0x80000000`, `0x80000001` and verifying OS `OSXSAVE` + `XGETBV(0)` (`XCR0 & 0x6 == 0x6` for AVX/AVX2/FMA; `XCR0 & 0xE6 == 0xE6` for AVX-512).
   - Cached the computed bitmask in a lock-free `static mut FEATURES_CACHE: Atomic<u64>` (bit 63 init sentinel, `Acquire`/`Release`).
   - Exposed `detected_feature_mask() -> u64`, `is_x86_feature_detected(feature: Str) -> bool`, and fast helpers `has_sse`, `has_sse2`, `has_sse3`, `has_ssse3`, `has_sse41`, `has_sse42`, `has_popcnt`, `has_lzcnt`, `has_bmi1`, `has_bmi2`, `has_avx`, `has_avx2`, `has_fma`, `has_avx512f`.
4. **Deterministic `--interp` simulation & CLI option (`compiler/driver/opts.ax`, `compiler/interp_opt/session.ax`, `compiler/interp/{value,mod,interp}.ax`, `AXS-CPU-023`)**:
   - Added `--interp-cpu-features=<list>` (and `--interp-cpu-feature`) parsing in `compiler/driver/opts.ax` and reading/validation in `compiler/interp_opt/session.ax` via `std.core.host.args_count`/`arg` (stopping at `--`) and `x64_parse_cli_target_features` (emitting `AX_TARGET_UNKNOWN_FEATURE` on invalid tokens).
   - Added `InterpCtx.cpu_features` defaulting to `INTERP_DEFAULT_CPU_FEATURES = 0x1FFF` (`sse,sse2,sse3,ssse3,sse4.1,sse4.2,popcnt,lzcnt,bmi1,bmi2,avx,avx2,fma`).
   - Synthesized exact deterministic `CPUID` leaves and `XGETBV(0)` (`0x03`, `0x07`, `0xE7`) from `ctx.cpu_features` without executing host `CPUID`.
   - Enforced the `AXS-CPU-023` rule 3 trap: entering a `@target_feature` function whose required features are missing from `ctx.cpu_features` traps deterministically with `AX_UNSAFE_INTERP_UB` (exit code `125`).
5. **Tests (`tests/std/arch_detect/`)**:
   - `detect_basic.ax`: both `--interp` and native (`-O0`/`-O1`), checking live `CPUID`/`XGETBV`, baseline features, unknown names, atomic cache consistency, `has_*` vs `is_x86_feature_detected` agreement, implication/XCR0 gates, and `RBX` preservation (computed exit `42`).
   - `detect_guarded_dispatch.ax`: end-to-end dominating runtime guard calling `@target_feature("avx2,fma")` function with fallback (computed exit `57`).
   - `interp_cpu_features.test` / `interp_cpu_features_oracle.py`: verifies default `x86_64-v3`, `sse2`, `sse2,sse4.1,avx,avx2,fma`, `avx512f` profiles, `AX_UNSAFE_INTERP_UB` trap (exit `125`), `AX_TARGET_UNKNOWN_FEATURE` on invalid feature, and native `--emit=mc` bytes (`0f a2`, `0f 01 d0`).

## Files changed
- std/arch/x86_64.ax
- std/arch/detect.ax
- compiler/target/x64/encode.ax
- compiler/target/x64/isel.ax
- compiler/driver/opts.ax
- compiler/interp/value.ax
- compiler/interp/mod.ax
- compiler/interp/interp.ax
- compiler/interp_opt/session.ax
- tests/encode/axiom/gnu_as_vectors.ax
- tests/std/arch_detect/detect_basic.ax
- tests/std/arch_detect/detect_guarded_dispatch.ax
- tests/std/arch_detect/interp_cpu_features_oracle.py
- tests/std/arch_detect/interp_cpu_features.test

## Tests
All built and run inside `build-snap-T477/`:
- `python tools/build_axiomc.py --out build --stage 3`: `FIXED-POINT (O1) OK` (`sha256=e1c880a559ba470b31b5b98d542008da8c60a58b7bc765ba0adff14e304a5a60`, `STAGE0-GUARD OK`).
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter std/arch_detect --no-cache -v`: `TOTAL 7 PASS 7 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter run/simd/arch_x86_64 --no-cache -v`: `TOTAL 15 PASS 15 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter bundles_current --no-cache -v`: `TOTAL 34 PASS 34 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter selfhost/interp_opt -v`: `TOTAL 7 PASS 7 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --filter selfhost/backend -v`: `TOTAL 6 PASS 6 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `python tools/axtest.py --compiler build/axiomc2.exe --exclude-requires axiom0-internal --smoke`: `TOTAL 54 PASS 54 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `python tools/archcheck.py`: `272 files scanned, 0 violations`.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

## Spec deviations
none

## Follow-ups
none

## Round 1
- Regenerated `tests/encode/axiom/gnu_as_vectors.ax` via `python tools/gen_encode_tests.py` after architect unblock (`720db5b5` added `tests/encode/axiom/gnu_as_vectors.ax` to `locks:`); confirmed via `git diff --stat tests/encode/` that only `tests/encode/axiom/gnu_as_vectors.ax` changed (+13 lines; `tests/encode/encode_tests.inc` unchanged).
- Added `tests/encode/axiom/gnu_as_vectors.ax` to `## Files changed` above.
- Refreshed snapshot (`python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T477`: `HEAD 720db5b + 19 changed, 0 deleted file(s) of T477`, 47 generators / 163 bundles regenerated).
- Verified inside `build-snap-T477/` (reusing existing `build/axiomc2.exe` built from identical compiler sources):
  - `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --filter encode/encode_tables_current.test -v`: `TOTAL 1 PASS 1 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
  - `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --filter encode/axiom/gnu_as_vectors.ax -v`: `TOTAL 3 PASS 3 FAIL 0 SKIP 0 XFAIL 0` (`interp`, `native`, `native-O1`; `WEAK-NATIVE 0`).
  - `python tools/axtest.py --compiler build/axiomc2.exe --no-cache --filter std/arch_detect -v`: `TOTAL 11 PASS 11 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
  - `python tools/archcheck.py`: `272 files scanned, 0 violations`.
- Verified from repo root:
  - `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T477`: 19 staged files, 0 `REFUSED`.
  - `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK`.

STATUS: COMPLETE round=1
