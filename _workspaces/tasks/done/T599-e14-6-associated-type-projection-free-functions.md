---
id: T599
title: E14.6 — A value of an associated type has its own type (memory corruption and double drop in safe generic code)
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T558a]
priority: 10
status: done
attempts: 1
paths: [compiler/types, compiler/traits, compiler/mir, compiler/own, compiler/own_mir_verify, compiler/interp, tests/run/assoc_projection, tests/ui/assoc_projection, tests/run/copy_generic, tests/ui/copy_generic]
spec: [spec/SPEC-04-core-extensibility.md, spec/SPEC-10-ownership.md, spec/SPEC-02-grammar.md, spec/decisions/ADR-0067-move-out-of-views.md]
covers: [REQ-CORE-2177]
timeout_min: 300
started: 2026-12-27 12:04:26
finished: 2026-12-28 04:13:46
---
# T599 — E14.6 — A value of an associated type has its own type (memory corruption and double drop in safe generic code)

## Goal
In a generic body the compiler gives a value of type `Self.Item` the type of an unrelated type parameter. Size, moves and drops then follow the wrong type. This corrupts memory in safe code, without `Copy`
and without `unsafe`. Reproduced at HEAD (programs in `_workspaces/parked/T558a-round2/probes`, reports `T558a-qa.md` round 2 and `unblock-T558a.md`):

| Program | Result at HEAD |
|---|---|
| `let i = s.get(); s.put(i)` in `f<T: Src>`, `Item` of 48 bytes, `T` of 4 bytes (`head_big_item_wrong_contents`); a correct program | `build`: wrong contents; `run`: `AX_VERIFY_CALL_SIGNATURE` |
| the same with `pull<T: Src>(s: T) -> T { s.get() }` and `give<T: Src>(s: T, i: T) { s.put(i) }` | accepted (it is a type error); crash 0xC0000005 |
| `let i = pull(view(s)); give(view(s), i); give(view(s), i)` with `Item = R` | drops one `R` twice |
| `let t = W { v: 3 }; let i = t.again(); t.put2(i); t.put2(i)` in `main`, `again` a default method (`head_item_concrete_double_drop`) | drops twice; no generic function needed |
| `let w = W { v: s.get() }; let a = w; s.put(a.v); s.put(w.v)`, also through closures (`head_item_wrapped_double_drop`) | drops twice |
| `let i = s.again(); s.put(i)` with a concrete `s` inside `f<T>` (`head_item_type_mismatch`); a correct program | `AX_TYPE_MISMATCH` |

## Cause
- `Self.Item` of a trait without generic parameters is interned as parameter 0 (`ap_idx = 0`, twice in `compiler/types/check/items.ax`), and the interner compares parameters by index only. Generic traits
  use `TC_ASSOC_PARAM_BASE + n` and replace it at the call (`tc_replace_trait_assoc_params`); that path is the model.
- At a method call the substitution then replaces parameter 0 by the first type argument of the receiver, or leaves it, where it reads as the caller's first parameter (`compiler/types/check/calls.ax`,
  "in the signature of a trait member, `Self` is the receiver's type").
- `poll` relies on the mix-up: it passes the `Output` type as argument 0 (`fut_gslice`, same place). Expect more such places; search for them first and list them in the report.

## Scope
- An associated type is a type of its own, identified by its base type, trait and name. It is never equal to a type parameter. Known base (`S`, `W<i32>`, an impl's own `Self`): replaced at once by the type of the impl.
  Base still a parameter: it stays a projection and is replaced at instantiation, before layout, drop glue and MIR of the instance.
- This holds in typeck, solver, substitution and monomorphization, MIR builder and verifier, interpreter, ownership check. Closures, default bodies, supertraits, generic traits, `where`, `Future.Output` and `Iterator.Item`
  included.
- `T.Item` is `Copy` only when a bound says so (`T.Item: Copy`, or a binding `Src<Item = i32>`). `T: Copy` says nothing about it.
- **Remove the last limits of T558a:** the rule "a bare parameter is not `Copy`" (`type_is_copy`, `tc_is_copy_here`, the `Copy` bound in the solver) and the `assoc` exception in `copy_req_env_scope`. Then `T: Copy` makes `T`, `[2]T` and `(T, i32)`
  `Copy`, and `W { v: s.get() }` moves.
- A program that gives a value of type `T.Item` where `T` is expected (`pull`, `give`) is `AX_TYPE_MISMATCH`; the message names `T.Item` and, for a signature, the replacement `-> T.Item`. If T599c is not done yet, its spelling may still be
  unresolved in free functions: say in the report which std or test programs that affects.
- The user needs no new annotation (REQ-OWNER-014).

## Acceptance
- [ ] `tests/run/assoc_projection` (interp, native, native-O1; exact stdout): every correct program of the table; an `Item` larger, smaller and of other alignment than `T`; an `Item` with `Drop` dropped once; `Option` and tuple of an item;
  two parameters with different items; closure, default method, supertrait, generic trait; `Iterator` and `Future` of std.
- [ ] `tests/ui/assoc_projection`: every wrong program of the table, each with its exact code and place; `eat(i); eat(i)` with and without a `Copy` bound on the item.
- [ ] `grep -rn "xfail: T599" tests` is empty and those tests pass, `tests/run/copy_generic/bare_param_copy.ax` included. The two limits of ADR-0067 D6 are gone, each with a test.
- [ ] `check`, `run` and `build` agree on all probes of T558a (`T558a-qa.md` rounds 1 and 2, F9, F11, F12).
- [ ] No place in `compiler/types` or `compiler/traits` still gives an associated type the index of a parameter (named in the report).
- [ ] `FIXED-POINT (O1) OK`; `memgate` PASS; the task gate passes; report `_workspaces/reports/T599-report.md` with exact `## Files changed`.

## Out of scope
- Writing `S.Item` in the signature of a free function, and the diagnostics of its lookup (T599c). `std/`, `compiler/driver/pipeline.ax`: if one must change, ask the orchestrator for a path extension.
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2026-12-22 created by architect (unblock-T558a, ADR-0067)
- 2026-12-24 architect (unblock-T558a cycle 2): memory-safety task: priority 165 -> 10, opus / opus, depends T592 -> T558a (T592 fixes operator results and does not touch this path; it now follows this task). The signature part moved to T599c
- 2026-12-27 12:04:27 started (attempt 1) T599-impl
- 2026-12-28 04:13:46 accepted by QA -> done
