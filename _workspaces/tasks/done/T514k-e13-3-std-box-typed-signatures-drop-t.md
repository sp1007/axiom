---
id: T514k
title: E13.3 fix — `std.alloc.box` uses bare `Box` in signatures; `box_new<T>` with a Drop `T` never runs `T`'s Drop, and `box_new<T>(..)` with an explicit type argument gives AX_TYPE_MISMATCH
phase: P13-low-level-systems-unsafe-frees
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: sonnet
depends: [T514b]
priority: 162
status: done
attempts: 1
paths: [std/alloc/box.ax, tests/run/box_typed, tests/run/global_allocator, tests/std/global_alloc_dispatch]
locks: [tests/std/alloc/qa_box.ax, tests/std/alloc/qa_vec_box.ax]
spec: [spec/SPEC-12-drop.md, spec/SPEC-52-freestanding-runtime-composition.md, spec/decisions/ADR-0058-returned-views-alloc-dispatch-panic-info.md, 0125, tasks/0415]
covers: [REQ-FFI-005, REQ-RES-170]
started: 2026-12-11 08:57:58
finished: 2026-12-13 17:05:36
---
# T514k — Typed `Box<T>` in `std.alloc.box`

## Goal
`box_new(v)` and `box_new<T>(v)` return a `Box<T>`. When it is dropped, the boxed value's Drop runs exactly once,
before the allocation is freed. This holds in `--interp` and native, hosted and with a registered global
allocator (T514b). Today `std/alloc/box.ax` declares `pub fn box_new<T>(val: T) -> Box`, a bare generic `Box`
with an unresolved type argument. As a result no drop glue for `T` is attached: the interpreter skips `T`'s Drop,
and the native image imports an unresolved `Box.dll!drop`. An explicit `box_new<T>(..)` call fails with
`AX_TYPE_MISMATCH`. This follow-up comes from the T514b report (§Probe). No existing task covers it; T163 fixed
only the typeck side of unresolved struct arguments.

## Scope
- `std/alloc/box.ax`: write every signature with the type argument: `box_new<T>(val: T) -> Box<T>`,
  `box_into_raw<T>(b: mut_view<Box<T>>)`, `box_from_raw<T>(p: *mut T) -> Box<T>`, `box_as_ptr` / `box_as_mut_ptr`,
  and `impl<T> Drop for Box<T> { fn drop(self: mut_view<Box<T>>) }`. Behaviour is unchanged otherwise.
- Update the std callers that relied on the bare form, if any (grep `std/` and `compiler/`; at the time of
  writing there are none outside `box.ax`).
- If typeck still rejects `box_new<T>(..)` after the signature fix, stop with `BLOCKED` and attach a minimal repro.
  That bug would belong to `compiler/types`, which is outside this task.

## Acceptance
- [ ] `tests/run/box_typed/*.ax` pass under `--interp`, native and native `-O1` with checked stdout and exit code
  (`WEAK-NATIVE 0`):
  - `box_new(Noisy { id: 7 })` dropped at scope end prints `drop 7` exactly once, before a counting allocator
    reports the free (order checked);
  - the explicit form `box_new<Noisy>(..)` compiles and behaves the same;
  - `box_into_raw` followed by `box_from_raw` drops exactly once;
  - a `Box<Box<Noisy>>` drops inner then outer;
  - a moved-from box does not drop.
- [ ] The native image imports nothing named `Box.dll` (objdump/inspect check in the test).
- [ ] `tests/std/alloc/qa_box.ax`, `tests/std/alloc/qa_vec_box.ax`, `tests/run/global_allocator`,
  `tests/run/drop_in_place_glue` and `tests/conformance/p15/e15_2_alias_escape` still pass. Change the locked
  `qa_box.ax` / `qa_vec_box.ax` only if they relied on the bare `Box`, and explain why in the report.
- [ ] The per-task gate suite passes in `build-snap-T514k` under `axiomc2.exe`, including
  `tests/selfhost/bundles_current.test`; `archcheck.py` is clean.
- [ ] Report `_workspaces/reports/T514k-report.md` with exact `## Files changed`.

## Out of scope
- `Box<dyn Trait>` (T568), `ForeignBox`, and allocator-parameterised boxes (E21.9).
- Escape-analysis recognition of `box_new` in `compiler/opt/escape` (it already assumes `-> Box<T>`).

## Notes
- The tests may define a local `Noisy` type with `impl Drop`. Use a counting `GlobalAlloc` as
  `tests/run/global_allocator/box_drop_before_dealloc.ax` does.
- Canonical syntax: `=` only, `.` paths; generic arguments use `<T>` (`axiom-syntax`).

## Log
- 2026-12-09 created by architect (T514b report §Probe follow-up)

## Note from T514b QA (2026-12-09)
- Also switch the T514b tests in `tests/run/global_allocator/` (and `tests/std/global_alloc_dispatch/`) from hand-built `Box<T>` to `box_new`, and add a Drop-through-`box_new` regression test; the native image of a bare-`Box` `box_new` currently fails to load (`Box.dll` missing).
- 2026-12-11 08:57:58 started (attempt 1) T514k-impl
- 2026-12-13 17:05:36 accepted by QA -> done
