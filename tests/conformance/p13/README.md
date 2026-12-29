# Phase P13 — Low-Level Systems, Unsafe, Freestanding, Security Conformance (`tests/conformance/p13`)

Phase gate: `T313` (`spec/ROADMAP.md` §3 P13, epics `E13.1`–`E13.7`). Phase review:
`_workspaces/reports/phase-P13-review.md`.

| Epic | Directory | Exit criterion (ROADMAP / T313) | Results (T313 gate, Linux host, `--no-cache`) |
|---|---|---|---|
| E13.1 Unsafe & UB model | `e13_1_unsafe_ffi_addr/` | Unsafe blocks/fns, raw pointers, provenance, FFI, `address_of`/`@addr` (REQ-OWNER-008) | 33 PASS, 12 SKIP (windows-only native legs) |
| E13.2 Raw memory, volatile, MMIO, layout | `e13_2_volatile_mmio_layout/` | Volatile/MMIO, packed/aligned repr, unions, padding zero-init | 24 PASS |
| E13.3 Runtime composition & freestanding | `e13_3_freestanding_runtime/` | Hosted vs freestanding, `@entry`, kernel profile boot without std | 17 PASS, 3 SKIP |
| E13.4 Safety profiles & capability security | `e13_4_security_profiles/` | Profiles, sandboxing, secure memory, constant-time, hardened shield | 26 PASS, 2 SKIP |
| E13.5 Panic & unwinding | `e13_5_panic_unwinding/` | panic=abort vs unwind per profile, cleanup across unwinding | 31 PASS, 43 SKIP (windows-only native unwind legs) |
| E13.6 Fixed-address declarations (`@at`) | `e13_6_fixed_addr/` | Freestanding image with `@at` vector table + UART block; native placement verified | 8 PASS, 2 SKIP |
| E13.7 Module-relative bindings | `e13_7_module_relative/` | Test DLL in host EXE via `@at(image("mod") + off)`; missing module → DllMain FALSE | 3 PASS (interp + structural PE; live LoadLibraryW leg on Windows CI) |
| **Total** | **`conformance/p13`** | **All P13 epic exit criteria** | **204 results: 142 PASS, 0 FAIL, 62 SKIP, 0 XFAIL, `WEAK-NATIVE 0`** |

Gate notes (T313, HEAD `3d5d7114`, Linux host, compiler `f9e61fe1…` fixed-point):
- `freestanding_fw.test` initially failed on Linux: its oracle built pinned
  sections for the host default target (`x86_64-linux` rejects `@at` pins).
  The oracle now pins `--target x86_64-windows` (pinned sections are a
  PE/COFF property), so it checks the same artifact on every host.
- Native-evidence mutation spot-proof on
  `e13_3_freestanding_runtime/kernel_profile_boot.ax` (`exit: 59` → `60` in
  snapshot only): `TOTAL 3 PASS 0 FAIL 3`, restored byte-identically.
- All 443 P13 requirements reported by
  `reqcov.py --phase P13-low-level-systems-unsafe-frees` map to done tasks
  (the only non-done row is `REQ-SEC-123`, owned by this gate itself);
  `reqcov.py --strict`: `gaps: 0`, `COVERAGE OK`.
- SKIP results are `tests/windows-only.list` classifications (native legs
  that need a Windows host), not xfail: no spec gap is hidden by them.
