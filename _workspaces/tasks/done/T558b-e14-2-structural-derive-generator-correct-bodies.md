---
id: T558b
title: E14.2 — Structural `@derive` generator with correct bodies for enums, tuple structs and generics (replaces the text generator)
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558]
priority: 12
status: done
attempts: 1
paths: [compiler/syntax, compiler/hir/derive.ax, compiler/hir/lower.ax, compiler/hir/mod.ax, compiler/resolve, compiler/resolve_hir, compiler/types/check, compiler/mir/builder.ax, compiler/fmt/cst/mod.ax, tests/selfhost/bundle_common.py, tests/selfhost/backend/gen_backend_tests.py, tests/selfhost/driver/gen_driver_tests.py, tests/selfhost/drop/gen_drop_tests.py, tests/selfhost/hir/gen_hir_tests.py, tests/selfhost/interp_opt/gen_interp_opt_tests.py, tests/selfhost/lir/gen_lir_tests.py, tests/selfhost/mir/gen_mir_tests.py, tests/selfhost/opt/gen_opt_tests.py, tests/selfhost/own_mir_verify/gen_own_mir_verify_tests.py, tests/selfhost/resolve_hir/gen_resolve_hir_tests.py, tests/selfhost/typeck/gen_typeck_tests.py, tests/selfhost/typeck_traits/gen_typeck_traits_tests.py, tests/selfhost/verify/gen_verify_tests.py, tests/selfhost/parse/gen_parse_tests.py, tests/selfhost/parse/qa_parse_qa_edge.ax.in, tests/selfhost/parse/qa_parse_terminator_heavy.ax.in, tests/selfhost/resolve/gen_resolve_tests.py, tests/run/derive_bodies, tests/ui/derive/enum_payload_all_traits_err.ax, tests/ui/derive/table_yes_ok.ax, tests/ui/derive/table_copy_clone_err.ax, tests/ui/derive/table_partial_eq_err.ax, tests/ui/derive/table_ord_err.ax, tests/ui/derive/generic_instance_members_err.ax, tests/mir/derive_bodies, tests/parse, tests/conformance/p19/e19_2_formatter/e19_2_formatter_oracle.py, tests/fmt/if_comptime/if_comptime_oracle.py, tests/run/fmt_cli/fmt_cli_oracle.py, tests/run/fmt_engine/fmt_engine_oracle.py]
spec: [spec/SPEC-61-reflection-derive.md, spec/decisions/ADR-0066-derive-field-rule-conditional-copy-generation.md, spec/SPEC-04-core-extensibility.md, tasks/0343, tasks/0509]
covers: [REQ-CORE-648, REQ-CORE-653, REQ-CORE-654, REQ-CORE-655, REQ-CORE-656, REQ-CORE-657, REQ-CORE-658, REQ-CORE-659, REQ-CORE-2145, REQ-CORE-2146]
timeout_min: 300
started: 2026-12-22 19:23:42
finished: 2026-12-23 20:12:37
---
# T558b — E14.2 — Structural `@derive` generator with correct bodies for enums, tuple structs and generics (replaces the text generator)

## Goal
`@derive(PartialEq, Clone, Ord, Hash)` produces correct code. Today `expand_derives` (`compiler/syntax/parse.ax`) formats source
text and re-parses it, and enums and tuple structs get field-less bodies: derived `E.A == E.B` is `true`, a derived tuple struct
always compares equal, and derived `Clone` on an enum does not compile. This task takes over T558's former Scope bullet 1
("replace the hardcoded derive hooks"). Rule: SPEC-61 AXS-RFL-020 §1, ADR-0066 D3.

## Scope
- Remove `format_*_derive`, `parse_synthetic_item` and the derive text tables from `parse.ax`. Build the generated `impl` items as
  declaration nodes from the parsed definition, before name resolution, for `Copy`, `Clone`, `PartialEq`, `Eq`, `Ord`, `Hash`.
- Bodies for named structs, tuple structs, unit enums, enums with tuple and named payloads, and generic definitions (header
  `impl<T: Trait> Trait for W<T>`). Enum equality compares the variant first; enum order is declaration order, then payload
  left to right; `Hash` feeds the variant index, then the payload.
- Every member class accepted by AXS-RFL-021 §3 must compile and behave correctly in the body, including arrays, tuples, raw
  pointers and type aliases of them. std has no array impls, so the per-member operation must not depend on one. If this
  needs the resolved type, build the header and method signature before resolution and complete the member operations during
  type checking (`compiler/types/check`).
- Keep provenance (`hir_attach_derive_provenance`) and the derive checks of T558 working. Keep the handler table easy to extend:
  T559 and T729 add traits to it.
- Consumers that skip synthesized items (`compiler/fmt/cst`, AST dumps, docs) keep doing so.

## Acceptance
- [ ] `tests/run/derive_bodies` (interp, native, native-O1; exact stdout and exit code): for unit enums, payload enums (tuple and
  named), tuple structs, named structs and generic versions of each: equal and unequal values for `PartialEq` (different
  variant, same variant with different payload, difference only in the last member), all three `Ord` results, `Clone` of a
  non-Copy payload with independent drop, equal hashes for equal values and different hashes for different variants.
- [ ] The same matrix covers array, tuple, `i128`, `f64` (`PartialEq` only), raw pointer and aliased members.
- [ ] Expected results are written by hand in the tests, not taken from compiler output. Mutation proof in the QA report:
  returning `true` for enum equality, and skipping the last member, both fail.
- [ ] The extra `AX_TYPE_RETURN` annotation is removed from `tests/ui/derive/enum_payload_all_traits_err.ax` and the test passes.
- [ ] `grep -n "parse_synthetic_item\|DERIVE_IMPL_" compiler/syntax/parse.ax` is empty.
- [ ] `tests/mir/derive_bodies`: verified-MIR golden of one derived enum `eq`.
- [ ] Requirement evidence table in the report for each `covers:` id, naming the test or the code that shows it. For REQ-CORE-653..659
  (comptime limits, sandbox, panic, cleanup) cite the T552/T553 tests: the generator runs no comptime code. For
  REQ-CORE-643..650 show that a derived impl depends only on its definition (incremental rebuild after editing a field;
  byte-identical output for `--jobs 1` and `--jobs 4`). A requirement without evidence is reported as open, not claimed.
- [ ] `FIXED-POINT (O1) OK`; full task gate passes; report `_workspaces/reports/T558b-report.md` with exact `## Files changed`.

## Out of scope
- `Debug`, `Default`, `Serialize`, `Deserialize` and `std.reflect` (T559); std impls for primitives (T559a); conditional `Copy` (T558a).
- Editing `docs/` or `bootstrap/axiom0/` (frozen at `axiom0-frozen`).

## Notes
- axiom0 keeps the old bodies: `compiler/` and `std/` must not derive `PartialEq`, `Ord`, `Hash` or `Clone` on an enum or tuple
  struct. Tests that compare axiomc dumps with axiom0 on derived enums need a documented parity exception (as T548 did), not
  a weaker expectation of the new behaviour.
- A new module (for example `compiler/syntax/derive.ax`) must be registered in `tests/selfhost/bundle_common.py` and in every
  generator that bundles `compiler.syntax.parse`; they are all in `paths:`.
- If the task turns out larger than one sitting, finish `Clone`/`PartialEq` first and report the rest for a split.

## Log
- 2026-12-22 created by architect (unblock-T558 cycle 2)
- 2026-12-22 13:35:59 started (attempt 1) T558b-impl
- 2026-12-22 14:09:21 paths += 3 tests/ui/derive/table_*.ax (stale 'does not compile yet (T558b)' annotations); orchestrator
- 2026-12-22 14:26:24 paths += compiler/mir/builder.ax: tuple-struct construction A(5, 1) is not supported by axiomc, needed for derived Clone; orchestrator
- 2026-12-22 14:36:47 requeue: owner stop for account switch; continue from WIP (not charged: attempt refunded)
- 2026-12-22 14:36:56 started (attempt 1) T558b-impl
- 2026-12-22 19:23:42 requeue: restart (not charged: attempt refunded)
- 2026-12-22 19:23:42 started (attempt 1) T558b-impl
- 2026-12-23 architect (arch-followups-1223): covers −= REQ-CORE-643..647, 649, 650, moved to T558d; the full-build evidence of `derive_rebuild.test` stays part of this task
- 2026-12-23 20:12:37 accepted by QA -> done
