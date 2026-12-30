# T599e report — method lookup tiers (ADR-0069)

## Summary
- `find_method_in_scope` (compiler/traits/solver.ax) now decides by tier when more than one
  candidate exists: (1) inherent, (2) traits visible at the call, (3) all other traits.
  Pass 0 is the old single-tier count, so a unique candidate keeps its cost and meaning;
  only a count above one re-walks with tiers. The two deciding-tier trait items are returned
  for the ambiguity message.
- Visibility is reconstructed from HIR items: trait declared in the call's module, brought in
  by a `use` there (alias, grouped and re-export chains chased), prelude traits
  (std.core.prelude/marker, std.sync.atomic, synthetic Fn*), traits named in a bound/`where`
  of the enclosing fn/impl/trait, and supertraits of visible traits. The anchor module is
  `current_impl` first (a default method is checked as the trait member, D4), else
  `current_fn`; closures keep both.
- D2: `receiver_matches_impl_self` compares type arguments recursively
  (`ty_parts_compatible`); unknown parts (param/var/int-var/assoc/error) match provisionally,
  concrete differing parts do not at any nesting depth. `W<i32>` no longer matches
  `impl Go for W<R>`.
- D2/D6 diagnostics (compiler/types/check/calls.ax): ambiguity help names both traits and
  writes the qualified call (`write \`Foo.foo(s)\` or \`Bar.foo(s)\` to choose between
  \`Foo\` and \`Bar\``); an unknown `clone`/`eq`/`cmp`/`hash`/`default`/`next` whose std
  trait is not loaded gets `add \`use std.core.cmp.Clone\`` (etc.).
- The qualified call `Trait.m(receiver, ...)` did not exist; it is now rewritten in place
  to a method call on the first argument with the trait impl method pre-bound, so the
  written replacement compiles.
- Callers of `find_method_in_scope` pass the two new out-params (coercion, derive_ops,
  exprs, patterns, calls).

## Tests changed and why
- New tests/run/method_lookup: visible_clone (task example, indirect std Clone),
  visible_clone_use_order (D3), generic_receiver_args (D2), inherent_first (tier 1 +
  qualified calls), inherent_eq (ordinary call inherent, operator still PartialEq),
  tiers_run project (alias+re-export, bound, supertrait of bound, generic fn and default
  method from another module, closure, only-trait-not-imported tier 3, same-name traits).
- New tests/ui/method_lookup: two_visible_traits, two_invisible_traits (same-name traits,
  both tier 3), unknown_receiver_part, ambiguous_help (.test, message text),
  clone_without_std (.test, D6 help).
- Deleted tests/ui/derive_trait_method/ambiguous_call_err.ax and
  ambiguous_std_call_err.ax: both said "until T599e"; the ordinary call now uses the
  inherent method, covered by inherent_eq/inherent_first run tests.
- tests/perf/typeck_scaling/impl_ambiguous_{blanket,specific}_first_ui.ax: `q.id()` on
  Pair<u8> is no longer ambiguous — only Gen matches with its type arguments (D2); the
  other three diagnostics are unchanged.

## Verification (snapshot build-snap-T599e, Linux, -j2)
- Stage-3 build: FIXED-POINT (O1) OK a2ee759f… (axiomc2 == axiomc3).
- Targeted axtest ui/method_lookup run/method_lookup ui/derive_trait_method
  run/derive_trait_method ui/trait: TOTAL 76 PASS 76 FAIL 0, WEAK-NATIVE 0.
- Broader axtest ui/trait run/trait ui/assoc_signature typeck
  perf/typeck_scaling/impl_ perf/typeck_scaling/same_name: TOTAL 200 PASS 192 FAIL 0
  SKIP 8.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 (windows-only).
- archcheck: 512 files, 0 violations. axiom0_parse_check: AXIOM0-PARSE OK.
- harness_check: 1 pre-existing environment problem (core.hooksPath=/dev/null in VM).
- Not run at impl stage: full taskgate, full tests/perf/typeck_scaling growth guard,
  MIR-dump comparison over tests/run, self-build typeck CPU delta — for QA gate.
  Windows legs are CI's to prove; skipped-on-Linux is not PASS.

## Files changed
- compiler/traits/solver.ax
- compiler/types/check/calls.ax
- compiler/types/check/coercion.ax
- compiler/types/check/derive_ops.ax
- compiler/types/check/exprs.ax
- compiler/types/check/patterns.ax
- tests/perf/typeck_scaling/impl_ambiguous_blanket_first_ui.ax
- tests/perf/typeck_scaling/impl_ambiguous_specific_first_ui.ax
- tests/run/method_lookup/generic_receiver_args.ax
- tests/run/method_lookup/inherent_eq.ax
- tests/run/method_lookup/inherent_first.ax
- tests/run/method_lookup/tiers_run/axiom.toml
- tests/run/method_lookup/tiers_run/src/a.ax
- tests/run/method_lookup/tiers_run/src/b.ax
- tests/run/method_lookup/tiers_run/src/c.ax
- tests/run/method_lookup/tiers_run/src/main.ax
- tests/run/method_lookup/visible_clone.ax
- tests/run/method_lookup/visible_clone_use_order.ax
- tests/ui/derive_trait_method/ambiguous_call_err.ax
- tests/ui/derive_trait_method/ambiguous_std_call_err.ax
- tests/ui/method_lookup/ambiguous_help.ax
- tests/ui/method_lookup/ambiguous_help.test
- tests/ui/method_lookup/clone_without_std.ax
- tests/ui/method_lookup/clone_without_std.test
- tests/ui/method_lookup/two_invisible_traits/axiom.toml
- tests/ui/method_lookup/two_invisible_traits/src/a.ax
- tests/ui/method_lookup/two_invisible_traits/src/b.ax
- tests/ui/method_lookup/two_invisible_traits/src/main.ax
- tests/ui/method_lookup/two_visible_traits.ax
- tests/ui/method_lookup/unknown_receiver_part.ax
- _workspaces/reports/T599e-report.md
- _workspaces/tasks/doing/T599e-e14-6-method-lookup-tiers.md

STATUS: COMPLETE round=0
