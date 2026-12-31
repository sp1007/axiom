# T559d QA

## Round 0

Snapshot `build-snap-T559d` on branch `muse`, HEAD `f8bd9288`, Linux, `python3`, `-j 2`.
Report last line `STATUS: COMPLETE round=0`. `taskctl.py changes T559d` exit 0 before
the QA test below was added.

### Gate evidence

- Fixed point: `build/axiomc2`, `build/axiomc3`, `build/axiomc2_O1` and
  `build/axiomc3_O1` all sha256
  `f7a450d892ad4b25b67fa3ba1aca59eb7fdedf0a78518e2ea18733d769a20618`
  (impl's stage-3 build; QA verified byte equality, did not rebuild).
  `STAGE0-GUARD` is a Windows full-chain check, not run on Linux.
- `python3 tools/axiom0_parse_check.py --root build-snap-T559d`: `AXIOM0-PARSE OK`.
- `python3 tools/archcheck.py`: 518 files scanned, 0 violations.
- Taskgate (`tools/taskgate.py --task T559d --compiler build/axiomc2 --build-dir build
  --exclude-requires axiom0-internal -j 2`): exit 1, axtest
  `TOTAL 233 PASS 223 FAIL 3 SKIP 7`, WEAK-NATIVE 0, archcheck clean, memgate PASS
  (5 workloads, milestone M2). The only failing id is the QA adversarial test below
  (3 modes); no other new failure outside `_workspaces/baseline-failures.txt`.
- Smoke (`axtest.py -j 2 --smoke --exclude-requires axiom0-internal`):
  `TOTAL 59 PASS 54 FAIL 0 SKIP 5` (windows-only skips are not PASS).
- Harness: 1 problem, the pre-existing environment `core.hooksPath=/dev/null`
  (plus the optional guard-hook warning); unrelated to this change set.
- Targeted `axtest.py -j 2 derive_imports`: `TOTAL 33 PASS 30 FAIL 3 SKIP 0`,
  WEAK-NATIVE 0 — the 30 impl legs pass, the 3 FAIL are the QA test.
- Mutation: `enum_default.ax` expected stdout `k=B` mutated to `k=Z` in the snapshot
  only: FAIL 3/3 modes; restored byte-identical (sha256 verified), PASS 3/3.

### Adversarial test added

`tests/run/derive_imports/qa_enum_variant_first.ax`: an enum deriving
`Debug, Hash, Ord, Default` with only the traits imported and user types named
`BufWriter`/`Hasher`/`Ordering` in scope (passes: inherent `E.make()`, derived `Ord`
against the std `Ordering`, user `BufWriter` untouched — verified by running the same
program with the variant call replaced), plus a payload variant `L.make(i32)` next to an
inherent `fn make() -> L`, called as `L.make(3)`.

### Findings

1. **Variant-first dispatch fails for a payload variant (scope).** Task scope:
   "`K.f()` with an enum `K`: a variant `f` first, then an associated function".
   `L.make(3)` in the QA test is rejected `AX_TYPE_ARG_COUNT` in all 3 modes —
   type checking dispatches to the associated function `make()` before the variant
   `make(i32)`. The impl report discloses this (`compiler/types/check/calls.ax`
   outside `paths:`); it needs the architect to open that path. The unit-variant
   acceptance case (`L.default()` vs `L.default`) works.
2. **`big2100` crash is a regression of this change set, not pre-existing.**
   Of the 5 failures the impl report calls pre-existing:
   - `run/derive_bodies/member_kinds.ax` [native, native-O1] `AX_ICE_INTERNAL`
     mverify `lanes` register class: reproduced identically with the HEAD compiler
     (compiler-cache `axiomc2_O1_080abeff0f12cc7c`, whose inputs manifest matches
     HEAD `f8bd9288` sources 372/372). Pre-existing, not in baseline — for the
     architect.
   - `run/enum_many_variants/big2100.ax` [interp, native, native-O1] status -11:
     the HEAD compiler passes all 3 modes (interp peak RSS ~114 MB); the snapshot
     compiler crashes in all 3, and direct `--interp` dies with -11 at ~11 MB RSS,
     so it is not the low-RAM environment. The only compiler change is
     `compiler/resolve/resolver.ax`. This must be fixed or shown otherwise before
     accept.

### Not checked

Windows native legs (7 taskgate skips, 5 smoke skips) and `STAGE0-GUARD` — Linux VM;
skips are not PASS. QA did not rebuild stage 3 (verified hashes of impl's build).

## Files changed
- tests/run/derive_imports/qa_enum_variant_first.ax
- _workspaces/reports/T559d-qa.md

VERDICT: FAIL round=0

## Round 1

Snapshot `build-snap-T559d`, branch `muse`, Linux, `python3`, `-j 2`.
Report `STATUS: COMPLETE round=1`.

- Fixed point: axiomc2/axiomc3/O1 variants all sha256
  `9dc258457c91f7ae20bcf73987ae9ddca1fa13591bd20f7e84310e50dc78228f`.
  `STAGE0-GUARD` not run on Linux (Windows full-chain).
- `axiom0_parse_check`: AXIOM0-PARSE OK. archcheck 518 files, 0 violations.
- Taskgate exit 0: TOTAL 668 PASS 573 FAIL 0 SKIP 95, BASELINE OK,
  memgate PASS, WEAK-NATIVE 0 in task's own tests (18 pre-existing elsewhere).
- Targeted `derive_imports enum_many_variants`: TOTAL 48 PASS 48 FAIL 0
  SKIP 0 WEAK-NATIVE 0 — includes `big2100` all 3 modes (round-0 crash fixed)
  and `qa_enum_variant_first` (payload variant-first, `d=7 m=3 ord=L user=9`).
- Mutation: expected `m=3`→`m=9` in snapshot: FAIL 3/3; restored
  byte-identical (sha256 verified), PASS 3/3.
- Not checked: Windows native legs (95 taskgate skips are not PASS),
  `STAGE0-GUARD`. `taskctl changes` overlap with concurrent T599f on
  `compiler/types/check/calls.ax` noted in impl report.

VERDICT: PASS round=1
