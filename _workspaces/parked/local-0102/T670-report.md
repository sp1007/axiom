# T670 report — aarch64-android TargetDesc, 16 KiB Bionic ELF64 PIE/.so linker & std.sys.android

## Summary
Implemented the `aarch64-android` target descriptor specialization, NDK-free 16 KiB page-aligned Bionic ELF64 PIE/`.so` linker specialization, and `std.sys.android` platform layer per `spec/SPEC-85-android-aarch64-jni.md` (`AXS-ANDR-001..016`):

- `compiler/target/aarch64/android/mod.ax`:
  - `AndroidTargetDesc` reusing `ARCH_AARCH64` and `CALL_CONV_AAPCS64` from `compiler.target.desc` (`TARGET_AARCH64_ANDROID`), tracking `api_level` (default `29`, valid range `21..99`), `max_page_size = 16384`, `adrp_page_size = 4096`, `red_zone_bytes = 0`, `ET_DYN` mandatory for both PIE executables and `.so` libraries.
  - Triple parser (`android_parse_target`) handling canonical `aarch64-android`, aliases `aarch64-linux-android` and `aarch64-linux-android<N>`, conflict detection (`ANDR_ERR_API_CONFLICT`), and range validation (`ANDR_ERR_INVALID_API`).
  - 128-bit `TargetFingerprint` (`Mask128` lo/hi `u64`, free of `i128`/`u128` for frozen `axiom0` compatibility) hashing `api_level` and feature bits.
  - Strict `X18`/`W18` ShadowCallStack reservation (`android_reg_is_x18`, `android_reg_is_allocatable`, `android_verify_mc_reg`, `android_verify_mc_word`), `extern "C"` ABI enforcement (rejecting `extern "android"` / `extern "JNI"`), and CPU vs GPU `@addr_space` isolation (`android_validate_addr_space`).
- `compiler/link/elf_android/mod.ax`:
  - `android_emit_elf_image` emitting deterministic `ET_DYN` / `EM_AARCH64` ELF64 PIE executables (`PT_PHDR`, `PT_INTERP = "/system/bin/linker64\0"`, `DF_1_PIE | DF_1_NOW`) and shared libraries (`DT_SONAME`, no `PT_INTERP`, `e_entry = 0`, `DF_1_NOW`) with 3 disjoint W^X `PT_LOAD` segments aligned to `0x4000` (16 KiB), `PT_GNU_RELRO` + `DT_BIND_NOW` + `DF_BIND_NOW` + `DF_1_NOW`, and non-executable `PT_GNU_STACK` (`PF_R | PF_W`).
  - Exact 152-byte `.note.android.ident` writer (`NT_ANDROID_TYPE_IDENT = 1`, `"Android\0"`, `api_level`, `"r27c"`, `"axiomc-hermetic"`) and parser accepting both 24-byte (`descsz=4`) and 152-byte (`descsz=132`) input notes while rejecting `input_api > target_api`.
  - Built-in NDK-free Bionic stub catalog (`libc.so`, `libm.so`, `libdl.so`, `liblog.so`, 66 symbols) with `api_min` checking (`ANDR_LINK_ERR_API_TOO_LOW`), private Android platform library rejection (`libart.so`, `libbinder.so`, `libcutils.so`, etc. unless `allow_private` is true), textrel rejection (`ANDR_LINK_ERR_TEXTREL`), Bionic TLS mode selection (PIE IE, `.so` API >= 29 `TLSDESC`, `.so` API < 29 `pthread_key_create`, rejecting `__tls_get_addr`).
  - Post-encoding `verify_android_elf_image` validator.
- `std/sys/android/mod.ax`:
  - Bionic `libc.so`, `libdl.so`, and `liblog.so` `extern "C"` declarations and `__ax_host_*` wrapper functions, including `__errno()`, `openat` (`AT_FDCWD = -100`, ARM64 `O_*` flags), `clock_gettime`, `arc4random_buf`, `dlopen`/`dlsym`/`dlclose`/`dlerror`, `__android_log_write` (tag `"axiom"`), and `X18`-free 168-byte `AndroidFiberContext`.
- Tests:
  - `tests/obj/android/android_target_elf.test` (+ oracle & probe): exercises target descriptor, triple parsing, fingerprint, `X18` reservation, ABI/`@addr_space` checks, PIE & `.so` emission/verification/corruption checks, note writer/parser, Bionic stub catalog, private lib policy, textrel, and TLS mode under `--interp`, `-O0 --verify-each`, and `-O1 --verify-each` byte-identical.
  - `tests/selfhost/link/android_elf_link.test` (+ oracle & probe): dumps emitted PIE (API 29) and `libaxiom_test.so` (API 35) bytes and independently parses/verifies all ELF64 headers, `PT_LOAD` 16 KiB alignment, W^X, `PT_INTERP`, `.note.android.ident`, `PT_GNU_RELRO`, `PT_GNU_STACK`, and `.dynamic` tags using Python `struct`, confirming byte-identical determinism across `--interp` and `-O1 --verify-each`.

## Verification (Windows, snapshot `build-snap-T670`)
- Stage-3 build (`build_locked.py -- python tools/build_axiomc.py --stage 3`):
  `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 5ea27b170f6274051822cddaff6212ef92dd3b356a076e67663e04ef0d9199dc` (`STAGE0-GUARD OK`).
- Targeted `axtest.py --no-cache android`:
  `TOTAL 2 PASS 2 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- Smoke `axtest.py --no-cache --smoke`:
  `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
- `tools/archcheck.py`: `539 files scanned, 0 violations`.
- `tools/axiom0_parse_check.py --root build-snap-T670`: `AXIOM0-PARSE OK`.
- `tools/reachcheck.py`: 0 unresolved imports, 0 duplicate modules; reports only the 2 new unreached modules outside `tools/reachcheck.allow` (`compiler/link/elf_android/mod.ax`, `compiler/target/aarch64/android/mod.ax`) — `tools/reachcheck.allow` and `compiler/obj_link_driver/main.ax` are outside `T670` `paths:`.
- `harness_check.py`: 2 pre-existing unrelated problems (`T559y`, `T559z`: no Acceptance section); 0 problems on `T670`.

## Not verified / limits
- End-to-end `axiomc build --target aarch64-android` driver wiring (`compiler/driver`, `compiler/obj_link_driver`) and `tools/reachcheck.allow` entries are outside `T670` `paths:` (tracked for `T699l`).
- `std/sys/android/mod.ax` is checked by `archcheck` and `axiom0_parse_check`, not executed against Bionic/Android (no Android emulator/QEMU/NDK on this host).
- Full `taskgate.py` is left to QA (`AGENTS.md`).

## Files changed
- compiler/target/aarch64/android/mod.ax
- compiler/link/elf_android/mod.ax
- std/sys/android/mod.ax
- tests/obj/android/android_target_elf.test
- tests/obj/android/android_target_elf_oracle.py
- tests/obj/android/android_target_elf_probe.ax.in
- tests/selfhost/link/android_elf_link.test
- tests/selfhost/link/android_elf_link_oracle.py
- tests/selfhost/link/android_elf_link_probe.ax.in
- _workspaces/reports/T670-report.md

STATUS: COMPLETE round=0
