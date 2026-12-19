---
id: T584
title: Fix — native `--panic unwind` image imports a nonexistent `Box.dll` when a `Box<T: Drop>` lives in a struct field or an `Option` (exe fails to start, 0xC0000135)
phase: P13-low-level-systems-unsafe-frees
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: sonnet
depends: [T577]
priority: 33
status: done
attempts: 1
paths: [compiler/mir/drop.ax, compiler/lir, tests/run/catch_unwind_box, compiler/mir/builder.ax]
locks: [compiler/target/x64/isel.ax]
spec: [spec/SPEC-54-panic-unwinding.md, spec/SPEC-12-drop.md, spec/decisions/ADR-0058-returned-views-alloc-dispatch-panic-info.md, _workspaces/reports/T577-report.md, _workspaces/reports/T577-qa.md, _workspaces/reports/T514k-report.md]
covers: [REQ-RES-170, REQ-FFI-127]
started: 2026-12-19 15:12:40
finished: 2026-12-19 16:43:03
---
# T584 — Native unwind cleanup of a `Box<T: Drop>` nested in an aggregate must not import `Box.dll`

## Goal
Under `--panic unwind`, a program whose function owns a `Box<T>` (T has a `Drop` impl) inside a struct field or inside an
`Option` builds a native image that starts, runs the unwind cleanup and drops the box contents once, in reverse
declaration order (SPEC-54 AXS-PAN-010, SPEC-12 AXS-DROP-002..005). Today the PE import table of such an image names a
DLL called `Box.dll` (objdump: `DLL Name: Box.dll`), so the loader refuses to start it (`STATUS_DLL_NOT_FOUND`,
0xC0000135; exit 127 under GNU ld). It is the residue of T514k (bare `Box` drop glue imported as `Box.dll!drop`) on the
unwind cleanup path of an aggregate: the cleanup block drops the aggregate's field with a call whose callee is the
unresolved path `Box.drop` instead of the monomorphized `drop_in_place<Box<Tok>>` glue. Without `--panic unwind` the
same program is fine, and the interpreter (after T577) is fine in both modes. Found by T577 (report Deviations, QA
Follow-up 1).

Minimal repro (`axiomc build x.ax --panic unwind`; today the exe cannot start; expected stdout `drop\n`, exit 0):

```
use std.alloc.box.Box
use std.alloc.box.box_new
struct Tok { id: i32 }
impl Drop for Tok { fn drop(self: mut_view<Tok>) { print("drop\n"); } }
struct Holder { b: Box<Tok>, tag: i32 }
fn main() -> i32 { let h = Holder { b: box_new(Tok { id: 1 }), tag: 1 }; h.tag - 1 }
```

## Scope
- Find the root cause (start with `compiler/mir/drop.ax` cleanup-block elaboration for aggregate fields and the
  LIR lowering of the cleanup-path drop call in `compiler/lir`; `--emit=mir` on the repro with and without
  `--panic unwind` shows which callee the cleanup block uses). Fix it so the cleanup path uses the same
  monomorphized drop glue as the normal path. If the defect is in `compiler/mir/builder.ax` or
  `compiler/target/x64/isel.ax` (listed as `locks`), move that file into `paths` in this task file in the first commit of
  the work, as the board's snapshot copies only files under `paths`.
- Regression check at the object level: a test (`.test` + python oracle, as T514k did in
  `tests/run/box_typed/box_no_box_dll_import*`) asserts that the PE import table of the repro built with
  `--panic unwind` at -O0 and -O1 contains no DLL other than the known system ones.
- New tests in `tests/run/catch_unwind_box/` (interp, native, native-O1; exact `// stdout:` and `// exit:`;
  `// flags: --panic unwind`; no `xfail` / `native-after`):
  - `box_nested_struct_option_unwind.ax` (required name): the program of `box_nested_struct_option.ax` (a `Holder`
    with a `Box<Tok>` field and a local `Option<Box<Tok>>`) with a division by zero after both boxes are built; the
    callee is reached through `catch_unwind`. Expected stdout: `built\ndrop tok 2\ndrop tok 1\ncaught\n`, exit 0 (the
    interpreter prints exactly this after T577; confirm against the interpreter first).
  - the repro above as `box_in_struct_field_exit_zero.ax` (stdout `drop\n`, exit 0, no panic: the image must start).
  - a `Box` inside a tuple, inside an array `[2]Box<Tok>` and inside an enum payload, each under a panic with the
    drop order printed; a `Vec<Box<Tok>>` local under a panic (elements dropped in index order).
  - a moved-out field (`let b = h.b;` then panic): dropped once, not twice.

## Acceptance
- [ ] The repro prints `drop\n` and exits 0 in native O0 and O1 with `--panic unwind`; every new test passes in
  interp / native / native-O1 with exact stdout, WEAK-NATIVE 0; mutation proof in the QA file (one expected drop line
  changed -> interp and native FAIL).
- [ ] The import-table oracle test passes at -O0 and -O1; `tests/run/box_typed`, `tests/run/catch_unwind_box`,
  `tests/run/catch_unwind_host_intrinsic`, `tests/conformance/p13/e13_5_panic_unwinding`, `tests/run/drop*` pass.
- [ ] Gate per axiom-qa.md "Per-task gate scope"; failing ids ⊆ baseline; `tools/build_axiomc.py` reaches
  `FIXED-POINT (O1) OK`.
- [ ] Report `_workspaces/reports/T584-report.md` with the root cause and an exact `## Files changed`.

## Out of scope
- The interpreter (correct after T577), the scheduler unwinding, `std/alloc/box.ax` semantics, `docs/`,
  `bootstrap/axiom0/`.

## Notes
- File overlap: `compiler/mir/drop.ax` and `compiler/lir` are also in the `paths` of T514p, and `drop.ax` is a `lock`
  of T536a; the scheduler serializes them, no dependency is needed.
- T536 does not depend on this task (its proof of 199/199 including native legs has no nested-Box-under-unwind case).
- All Axiom source uses canonical syntax (`axiom-syntax`).
- Gate T313 depends on this task (SPEC-54 AXS-PAN-010 drop-on-unwind conformance).

## Log
- 2026-12-18 created by architect (T577 follow-up: report Deviations + QA Follow-up 1)
- 2026-12-18 03:54:55 started (attempt 1) 
- 2026-12-18 axiom-semantics: moved `compiler/mir/builder.ax` from `locks` to `paths` (the fix is in the mono drop-instance scan, `mb_scan_or_rewrite_calls`)
- 2026-12-19 15:10:47 requeue: restart (not charged: attempt refunded)
- 2026-12-19 15:12:40 started (attempt 1) T584-impl
- 2026-12-19 16:43:03 accepted by QA -> done
