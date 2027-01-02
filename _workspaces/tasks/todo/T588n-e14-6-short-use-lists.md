---
id: T588n
title: E14.6 — The `use` list at the top of a file is short
phase: P14-comptime-2-0-reflection-genera
owner: axiom-frontend
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T588f, T821]
priority: 25
status: todo
attempts: 0
paths: [compiler, std, examples, tools, tests/selfhost/bundle_common.py, tests/run/use_groups, tests/ui/use_groups]
locks: [spec/SPEC-02-grammar.md, spec/SPEC-101-canonical-formatter.md]
spec: [spec/SPEC-02-grammar.md, spec/SPEC-101-canonical-formatter.md]
covers: [REQ-OWNER-014]
---
# T588n — E14.6 — The `use` list at the top of a file is short

## Goal
On `main` `28f0b413` the 393 source files under `compiler`, `std` and `examples` have 25917 `use` lines, one name each (4 % of all lines). `compiler/lir/builder.ax` opens with 567 of them. The grouped form `use a.b.{C, D}` is in SPEC-02 and `axiomc` accepts it, also over several lines, but no file uses it: axiom0 cannot read it. Grouped and wrapped at 100 columns the same names take 7982 lines. About 1719 imported names look unused (a text search; to be confirmed by the compiler).

## Scope
1. **Bridge for axiom0.** Whatever feeds sources to axiom0 (bundles, `tools/axiom0_parse_check.py`, bootstrap) expands groups to one name per line first. axiom0 itself does not change. `tools/axtest_cache.py` (`USE_LAST_RE`) and `tools/axtest_affected.py` read groups too: a dependency that they miss would reuse a stale test result, so add a self-test.
2. **The formatter does it.** `axiomc fmt` merges `use` lines of one module into a group, sorts and wraps them, and removes names that are not used (not `pub use`). Nobody groups by hand.
3. **The compiler helps.** An unused import is a warning with a fix; an unresolved name that exists in one place gets the `use` to add as a fix (today only some have a help line).
4. `use std.{io.print, io.println}` (SPEC-02 `sub.F`) is refused with `AX_NAME_UNRESOLVED_IMPORT`: fix it.
5. Run the formatter over the `use` lines of all sources in one commit that changes nothing else. Do it when no other task has open work, because it touches nearly every file.

Not wanted: `use a.b.*`. SPEC-02 excludes it with reason (a new name in a library could change the meaning of a program). The prelude (T588f) and methods (REQ-OWNER-017) remove the need for most imports in programs.

## Acceptance
- [ ] The sources have at most 9482 `use` lines and no unused import; the object bytes of the compiler built before and after step 5 are the same.
- [ ] `tests/run/use_groups`, `tests/ui/use_groups`: groups, renames, `sub.F`, several lines, a name listed twice, `pub use` groups.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, `tools/axiom0_parse_check.py`, `tools/archcheck.py` and `tools/reachcheck.py` give the same results as before (they read `use` lines); all of `run/`, `ui/`, `selfhost/`; report `_workspaces/reports/T588n-report.md` with exact `## Files changed`.

## Log
- 2027-01-02 created at the request of the owner
