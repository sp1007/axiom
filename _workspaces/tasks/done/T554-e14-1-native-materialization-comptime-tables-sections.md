---
id: T554
title: E14.1 — Native materialization of lifted comptime aggregates, static tables & .rdata/.data/.bss emission
phase: P14-comptime-2-0-reflection-genera
owner: axiom-backend
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T552, T553, T537]
priority: 174
status: done
attempts: 1
paths: [compiler/lir, compiler/target/x64, compiler/obj, tests/run/comptime_native]
spec: [spec/SPEC-60-comptime-2-0.md, tasks/0509, tasks/0514]
covers: [REQ-CORE-2304, REQ-CORE-2305, REQ-CORE-2306, REQ-CORE-2307, REQ-CORE-2308, REQ-CORE-2309, REQ-CORE-2310, REQ-CORE-2311, REQ-CORE-2312, REQ-CORE-2313, REQ-CORE-2314, REQ-CORE-2315, REQ-CORE-2316, REQ-CORE-2317, REQ-CORE-2318, REQ-CORE-2319, REQ-CORE-2320, REQ-CORE-2321, REQ-CORE-2322, REQ-CORE-2323, REQ-CORE-2324, REQ-CORE-2325, REQ-CORE-2326, REQ-CORE-2327, REQ-CORE-2328, REQ-CORE-2329, REQ-CORE-2330, REQ-CORE-2331, REQ-CORE-2332, REQ-CORE-2333, REQ-CORE-2334, REQ-CORE-2335, REQ-CORE-2336, REQ-CORE-2337, REQ-CORE-2338, REQ-CORE-2339, REQ-CORE-2340, REQ-CORE-2341, REQ-CORE-2342, REQ-CORE-2343, REQ-CORE-2344, REQ-CORE-2345]
started: 2026-12-17 21:30:07
unblocks: 1
finished: 2026-12-17 23:53:38
---
# T554 — E14.1 — Native materialization of lifted comptime aggregates, static tables & .rdata/.data/.bss emission

## Goal
Lower comptime-lifted aggregates, nested slices/views, and initialized `const`/`static` items into LIR data objects and COFF/PE `.rdata`, `.data`, and `.bss` sections without linking any comptime VM into runtime binaries.

## Scope
- Materialize comptime-computed structs, enums, arrays, and nested static slice views (`view<[T]>`, `Str`) into deterministic LIR global data objects with relocations for internal slice/view pointers in `compiler/lir` and `compiler/target/x64`.
- Emit read-only constants and immutable statics into `.rdata`, mutable initialized statics into `.data`, and zero-initialized statics into `.bss` in `compiler/obj`, preserving address identity for `static` items while permitting `const` deduplication (`AGLOBAL-109..145`).
- Verify that native executables produced from comptime-heavy programs contain zero comptime interpreter symbols or runtime VM overhead (`COMPTIME-24..25`).
- Rescoped by unblock-T554 (2026-12-17): `view<[T]>` / `view<T>` **fields inside** lifted `const`/`static` aggregates and `view(STATIC_ITEM)` in initializers are moved to T583 (needs `compiler/backend/session.ax`, `compiler/driver/pipeline.ax`, `compiler/interp_opt/session.ax`). Top-level `Str`, `Str` fields, `fn` slots and runtime views over static tables stay in T554.

## Acceptance
- [ ] Differential (`--interp` and native) tests in `tests/run/comptime_native` verify complex comptime-generated lookup tables, nested structs/enums/`Str`, `.rdata`/`.data`/`.bss` placement, and `static` address identity vs `const` value semantics (the 16 tests of round 0).
- [ ] Documented gap as an oracle-first test: `tests/run/comptime_native/view_field_in_const_aggregate.ax` (the report's repro with `view(CONST_ITEM)` fields of type `view<[u16]>` and `view<[Str]>`, in a `const` and a `static`; exact `// stdout:`) carrying `// native-after: T583`; it passes in `interp` now. No `view(STATIC_ITEM)` initializer test here (rejected in both modes until T583).
- [ ] Full test suite passes in the snapshot (`axiomc2.exe`) with `0 WEAK-NATIVE`.
- [ ] Report `_workspaces/reports/T554-report.md` with exact `## Files changed`.

## Out of scope
- Reflection and `@derive` (`E14.2`, `T556`–`T560`).
- Relocation of view fields in lifted aggregates and `view(STATIC_ITEM)` in initializers (T583).
- Not emitting unreferenced user `comptime fn` bodies (dead code, not a VM; SPEC-60 says "may"; not filed).
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).

## Notes
- Phase P14 (`P14-comptime-2-0-reflection-genera`). `bootstrap/axiom0` is frozen at tag `axiom0-frozen` (ROADMAP R3); all compiler and library changes live in `compiler/` and `std/`.
- Build and test inside the task snapshot (`python tools/build_axiomc.py --out build-snap-T554/build` and `python tools/axtest.py --compiler build-snap-T554/build/axiomc2.exe --exclude-requires axiom0-internal`).
- All Axiom source code and examples use canonical syntax (`axiom-syntax`): `=` for binding/assignment (no `:=`, no `var`), `.` for module/type paths (no `::`).

## Log
- 2026-11-03 02:20:00 created by T214 (P14 phase planning)
- 2026-11-22 depends += T537 (architect, triage-1122)
- 2026-12-17 21:09:05 started (attempt 1) 
- 2026-12-17 21:26:04 block: view<[T]>/view<[Str]> fields in const/static aggregates need relocation support in compiler/backend/session.ax, compiler/driver/pipeline.ax, compiler/interp_opt/session.ax (outside paths); rest done and green (comptime_native 16/16)
- 2026-12-17 architect (unblock-T554): rescoped — view fields / `view(STATIC)` split to T583; round-0 tests kept (uncommitted WIP in the main tree); add the `native-after: T583` gap test, then gate
- 2026-12-17 21:28:21 unblocked (cycle 1) 
- 2026-12-17 21:30:07 started (attempt 1) 
- 2026-12-17 23:53:38 accepted by QA -> done
