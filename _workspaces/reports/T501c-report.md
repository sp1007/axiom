# T501c report — recursive `@addr`/`@at` defined-layout check (ADR-0053 D1) and SPEC-50 text (D1, D2)

## Summary
- `compiler/types/typeck.ax`: `tc_type_has_defined_layout` now recurses (QA finding T501a-N2). A node qualifies when its own
  shape is allowed (scalar, pointer, fn pointer, array, any `@repr(..)` struct/enum, default struct/tuple with at most one
  non-zero-sized field, fieldless default enum) AND every struct field, tuple element, enum-variant payload of a `@repr` enum
  and array element has a defined layout. `@repr(C)` types are no longer accepted without looking inside. Pointers are not
  looked through.
- The recursion records the descent path in a small arena buffer (`TcLayoutPath`). `AX_UNSAFE_INVALID_AT_LAYOUT` keeps its
  code and its span (the attribute); the message gets a suffix naming the field path, e.g.
  `... (Outer.p: Pair)`, `(Outer2.o.p: Pair)`, `(CWrap.p: Pair)`, `(tuple.0: Pair)`, `(array[].p: Pair)`,
  `(CTagged.Has.0: Pair)`. The same text is attached as `data.field_path`. New helper `tc_report_invalid_at_layout`.
- `spec/SPEC-50-unsafe-ub-ffi.md`: AXS-UNS-024 rule 3 states the recursive rule; AXS-UNS-025 gets item 3 (ADR-0053 D2: the
  read-only shadow storage is implementation-defined, never observable through `static_addr`/`addr_of`/`address_of`, and
  addresses differing only in bit 44 may share storage natively).
- No change to the shadow mechanism (out of scope). No new diagnostic code, so no `diag/codes` edit.

## Notes
- Parser quirk hit while writing the Axiom code: `p.len < p.cap` after a field name is read as a generic argument list
  (`AX_PARSE_EXPECTED_TOKEN: Expected '>'`); the code copies fields into locals first. Not changed here.
- Fallout: none. `addr_align_layout`, `addr_native`, `oracle_ub*` and the whole `ui/unsafe`, `run/unsafe`, `mir/unsafe`,
  `typeck` groups pass unchanged.

## Tests (new, `tests/ui/unsafe/addr_layout_recursive/`)
- `addr_layout_recursive_negative.ax` (ui): 9 `AX_UNSAFE_INVALID_AT_LAYOUT` sites — `Outer { p: Pair }`, a two-level wrapper,
  `@repr(C)` struct holding a default multi-field struct, `@repr(C)` struct holding a wrapper, `(Pair,)`, `[2]Outer`, a
  `@repr(C)` enum with a `Pair` payload, and block-scope `let` / `static`.
- `addr_layout_recursive_positive.ax` (run, `modes: interp native`, `stdout: 7 11 21 33 1 12\n`): `struct Reg { v: u32 }`,
  wrapper of `Reg`, `@repr(C)` inside `@repr(C)`, `[4]Reg`, a `@repr(C)` struct holding a pointer to a default multi-field struct.
  The negative cases are accepted by HEAD (the check did not recurse), so they fail there.

## Results (snapshot `build-snap-T501c`, `axiomc2.exe` from `python tools/build_axiomc.py --out build`; fixed point built, stage-0 ok)
- `axtest --no-cache -j 2 ui/unsafe run/unsafe mir/unsafe typeck`: `TOTAL 342 PASS 341 FAIL 0 XFAIL 1` (the XFAIL is pre-existing), `WEAK-NATIVE 0`.
- `axtest --no-cache -j 2 selfhost/types selfhost/typeck selfhost/typeck_traits`: `TOTAL 15 PASS 15 FAIL 0`.
- `axtest --no-cache -j 2 conformance/p13`: `TOTAL 45 PASS 45 FAIL 0`.
- `tools/archcheck.py`: 0 violations.
- The 4 new test runs (negative, positive x interp/native/native-O1) PASS.

## Round 1 (QA round 0: F1 fail-open depth bound, F2 unmemoised recursion, N1 spec wording)
- **F1 fixed (fail closed).** The `depth > 32 => true` bound is gone. Termination no longer depends on it (see memo below);
  a stack-safety bound `TC_LP_MAX_DEPTH = 1024` remains and exhausting it REJECTS the type (`tc_lp_fail`, the diagnostic is
  still `AX_UNSAFE_INVALID_AT_LAYOUT`). `qa_t501c_deep_wrapper_negative.ax` (40 wrappers) now passes; manual probes with 30,
  60, 200 and 1100 single-field wrappers around `Pair` are all rejected (the path in the message is cut at 255 bytes).
- **F2 fixed (memoisation).** `TcLayoutPath` carries a per-check open-addressing set (`TC_LP_MEMO_CAP = 4096` u32 slots, arena
  allocated, 75 percent load cap) of resolved type ids of arrays, tuples, structs and enums already entered. A type is added
  before its members are walked and a repeated type returns `true` at once. A failure aborts the whole check, so caching only
  "defined" verdicts is enough (the first failing path is produced once, on the first visit). Each distinct type is visited
  once: linear in the type graph. If the table fills up, new types are simply not cached (still correct, bounded by the depth bound).
  - Timing (snapshot `axiomc2.exe`, `check`), shared-subtype `@repr(C)` chain `L_i { a: L_{i-1}, b: L_{i-1} }`, block-scope
    `@addr(base + 8) static` (the layout check runs, no constant-address work): depth 22/30/60/100 = 0.19/0.20/0.19/0.19 s.
    Rejected wrapper chain with a constant `@addr`: depth 30/60/200 = 0.18/0.15/0.47 s.
  - Not caused by this check: an item-scope constant `@addr(0x4000_0000) static X: L<n>` (and even a plain `static mut X: L22;`
    with no `@addr`) is still exponential in the chain depth (n=20 2 s, n=22 6-8 s) in code outside this task (static
    size/align or initialiser handling); a type declared but not used as a static takes 0.09 s. Recorded for the architect.
- **Spec wording.** SPEC-50 AXS-UNS-024 rule 3: the message suffix and `data.field_path` are now marked *informative
  (implementation detail, not part of the conformance contract)*; the rule says nesting depth is never an acceptance reason
  (a bound is exhausted fail-closed). Removed the unsupported claim "(the oracle keeps them apart)" from AXS-UNS-025 item 3.
  QA's `qa_t501c_field_path_message.test` still pins the reference compiler's message and passes.
- Snapshot refreshed; `cmp` equal for `compiler/types/typeck.ax`, `spec/SPEC-50-unsafe-ub-ffi.md` and all 7 files of
  `tests/ui/unsafe/addr_layout_recursive/` (my 2 + QA's 5). Compiler rebuilt (`build_axiomc.py --out build`, fixed point, stage-0 guard OK).
- Results (`axiomc2.exe`, `--no-cache -j 2`): `addr_layout_recursive` + `ui/unsafe` + `run/unsafe` + `mir/unsafe` + `typeck` +
  `selfhost/types` + `conformance/p13`: `TOTAL 399 PASS 398 FAIL 0 XFAIL 1` (the pre-existing XFAIL), `WEAK-NATIVE 0`; run tests
  pass in interp, native and native-O1.
- `selfhost/types`, `selfhost/typeck`, `selfhost/typeck_traits`: `TOTAL 15 PASS 15 FAIL 0`.
- `taskgate --task T501c -j 2 --no-cache` (snapshot, `axiomc2.exe`): `TASKGATE T501c exit=0`, `TOTAL 194 PASS 193 FAIL 0 SKIP 1`,
  `Failing ids: none`, `BASELINE OK`, archcheck 0 violations, smoke OK, `WEAK-NATIVE 0` in the task's own tests.

## Files changed
- compiler/types/typeck.ax
- spec/SPEC-50-unsafe-ub-ffi.md
- tests/ui/unsafe/addr_layout_recursive/addr_layout_recursive_negative.ax
- tests/ui/unsafe/addr_layout_recursive/addr_layout_recursive_positive.ax

STATUS: COMPLETE round=1
