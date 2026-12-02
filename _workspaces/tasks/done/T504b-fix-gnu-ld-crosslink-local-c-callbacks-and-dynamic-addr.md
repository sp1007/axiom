---
id: T504b
title: Fix — GNU-ld cross-link regressions from T504 (`__imp_` refs to program-defined C callbacks; dynamic `@addr` base+offset crash)
phase: P13-low-level-systems-unsafe-frees
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T504]
priority: 0
status: done
attempts: 1
paths: [tests/run/ffi/callback_qsort.ax, tests/run/ffi/callback_reentrant.ax, tests/run/ffi/opaque_handle.ax, tests/run/unsafe/addr_native/dynamic_base_offset.ax, tests/run/unsafe/addr_native/qa_overlay_loop.ax, tests/run/unsafe/addr_native/qa_text_overlay_intact.ax, tests/run/unsafe/oracle_ub/roundtrip_dynamic_base_offset.ax, tests/link/gnu_ld_t504]
locks: [compiler/driver/pipeline.ax, compiler/lir/builder.ax, compiler/obj/writer.ax, compiler/link/import.ax]
spec: [spec/SPEC-50-unsafe-ub-ffi.md, spec/SPEC-26-windows-artifact-kinds.md, spec/decisions/ADR-0034-oracle-independence.md, spec/decisions/ADR-0001-fixed-address-declarations.md]
covers: [REQ-OWNER-006, REQ-OWNER-008, REQ-FFI-034]
started: 2026-12-02 19:30:08
finished: 2026-12-02 21:50:36
---
# T504b — GNU-ld cross-link regressions introduced by T504

## Why
The P11 phase gate (T311, `_workspaces/reports/phase-P11-review.md` §4.2) found `link/dll/gnu_ld_run.test` failing on
main (`7/1246 GNU ld cross-linked tests failed`). All 7 programs were added by T504 (`b60c0f32`); T504's gate did not
run this oracle. The oracle (ADR-0034 §4 OI-07b, SPEC-26 AXS-WLIB-032) requires every native `tests/run` program's
`--emit=obj` output to link with GNU `ld` and behave exactly like the self-linked PE. A standard COFF object is part of
REQ-OWNER-006 (Windows x64 artifacts usable by other toolchains), so the self linker tolerating a bad object is a bug in
the object, not in the oracle. This regression blocks every Tier-2 full run and the P11/P13 phase gates, hence
priority 0.

Repro (in a snapshot with `build/axiomc2.exe`): `python tests/link/dll/gnu_ld_run_oracle.py build/axiomc2.exe <tmp> .`

### B1 — `__imp_<fn>` reference to a C-ABI function the program defines (3 cases)
`tests/run/ffi/callback_qsort.ax` (`undefined reference to __imp_cmp_i32`), `callback_reentrant.ax` (`__imp_cmp_abs`),
`opaque_handle.ax` (`__imp_twice`). Each defines an `extern "C" fn` in the program (in a file that also has an
`@link(...) extern "C" { ... }` import block) and uses it as a value (fn pointer passed to C, or `fn_addr`). The
emitted `.obj` names it as a DLL import (`<dll>$<fn>`, then rewritten by `pipe_lower_dll_imports_for_obj` in
`compiler/driver/pipeline.ax` into a `jmp [rip + __imp_<fn>]` stub). Expected: a defined `extern "C" fn` is never a DLL
import — every reference (call or value) is a direct `REL32`/`ADDR64` to the defined symbol. Find where the import
classification is made (LIR builder fn-value lowering added by T504, or `pipe_is_dll_import_sym`, which matches by name
against `@link` blocks) and classify by the item's definition, not by its name. A genuinely imported function with the
same name as a local one must stay an import (see also T541's name-collision rule; do not edit T541's tests).

### B2 — dynamic `@addr(base + off)` programs crash under GNU ld (4 cases)
`tests/run/unsafe/addr_native/dynamic_base_offset.ax`, `qa_overlay_loop.ax`, `qa_text_overlay_intact.ax`,
`tests/run/unsafe/oracle_ub/roundtrip_dynamic_base_offset.ax`: `gnu.exe rc=0xC0000005`, `self.exe rc=0`. These place a
block-scope static at `fn_addr(foo) + 0x100` (inside the image's code region). Root-cause first, then fix by the rule:
- If the `.obj` depends on something only the self linker provides (section order/size/permissions, a symbol or
  relocation the self linker resolves specially, the runtime map/protect step reading self-linker-only data), fix the
  object / runtime path so any standard linker produces a working image (SPEC-50 AXS-UNS-024 rule 2: the dynamic
  placement maps/protects the page at bind time — it must not assume the self linker's layout).
- If instead the crash is because, under ld's layout, `foo + 0x100`/`+0x200` overlaps another live object or code
  that the program then executes (the program has layout-dependent UB per SPEC-50), the tests are wrong, not the
  compiler: rewrite them to keep their intent (REQ-OWNER-008 dynamic base+offset, round-trip identities, overlay checks)
  with a base guaranteed to be outside every live object on any linker (e.g. an offset from a dedicated, sufficiently
  large page-aligned static or mapped region), keeping exact `// stdout:` lines and the same modes. State in the
  report which case applied, with the evidence (ld map / addresses).
Do not special-case test names or constants. T504a (non-literal `@addr` on `fn`, self-linked path) is a different
defect and stays separate; coordinate only through the shared locks.

## Scope
1. Reproduce both defects in your snapshot with the oracle command above.
2. Regression tests in `tests/link/gnu_ld_t504/` (an oracle-style `.test` + small script, or reuse
   `tests/link/dll/gnu_ld_run_oracle.py` restricted to the 7 programs via its own wrapper — do not edit
   `gnu_ld_run_oracle.py` or weaken its checks): each of the 7 programs links with GNU ld and matches the self-linked
   PE (exit code, stdout, stderr). Add one B1 case where a program both imports a C function and defines an
   `extern "C" fn` used as a value, and one where the defined callback is only referenced by value (no direct call).
3. Fix in the owning code (`compiler/lir/builder.ax`, `compiler/driver/pipeline.ax`, `compiler/obj/writer.ax`,
   `compiler/link/import.ax` as needed). If the fix needs `compiler/types`, `compiler/mir` or `compiler/hir` (locked by
   the running T464), report BLOCKED with the exact change instead of editing them.

## Acceptance
- [ ] `python tests/link/dll/gnu_ld_run_oracle.py build/axiomc2.exe <tmp> .` → 0 failures (all 1246 programs), and
      `link/dll/gnu_ld_run.test` PASS.
- [ ] New `tests/link/gnu_ld_t504` tests PASS; the B1 ones fail on HEAD (show it).
- [ ] The 7 programs PASS in all their declared modes (`interp`, `native`, `native-O1` where declared) with exact
      `stdout:`, `WEAK-NATIVE 0`; `tests/run/ffi/**`, `tests/run/unsafe/**`, `tests/link/**`, `tests/conformance/p13/**`
      green (`tests/conformance/p13/e13_1_unsafe_ffi_addr` excepted only for the cases T504a/T501a own, per their tasks).
- [ ] Normal gate (selfhost groups of the touched compiler modules included); `archcheck.py` 0 violations. Report
      `_workspaces/reports/T504b-report.md` with an exact `## Files changed`.

## Out of scope
- Non-literal `@addr` on `fn` (T504a); extern/method name collisions (T541); `docs/`; `bootstrap/axiom0/` (frozen);
  editing `tests/link/dll/gnu_ld_run_oracle.py` or `_workspaces/baseline-failures.txt` to hide the failure.

## Notes
- Phase P13 (the module and feature owner, T504); T311 (P11 gate) depends on it because the gate's full run fails.
- Selfhost bundles are regenerated by the harness; do not edit or list them.

## Log
- 2026-12-02 created by architect (unblock-T311, findings B1/B2 of the P11 gate full run)
- 2026-12-02 19:30:08 started (attempt 1) T504b-impl
- 2026-12-02 21:50:36 accepted by QA -> done
