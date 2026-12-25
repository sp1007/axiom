# T559a QA

## Round 0 (in progress; no verdict yet)

### State at 2026-12-25 ~09:35 (read this to resume)
- Compiler built in build-snap-T559a: `python -u tools/build_axiomc.py --out build --stage 3 --opt O1` rc=0,
  FIXED-POINT (O1) OK (stage2 == stage3, sha256 f1f765598199e1de...), STAGE0-GUARD OK (6 smoke programs). The binary
  equals the HEAD seed (inputs 0a2c14ecfc824b4d): the std change does not alter the compiler, although
  std/core/cmp.ax and hash.ax are in its input list. Log: scratchpad/T559a-qa/build.log.
- Re-run of the generated checks with that compiler (i128, u128, Str, f64, f16, char, Str operators; interp/O0/O1):
  all equal to the Python expectation.
- RUNNING: `python tools/taskgate.py --task T559a --compiler build/axiomc2.exe --build-dir build
  --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T559a-qa.json --extra ...`
  log C:/Users/sp/AppData/Local/Temp/claude/s/392722426017/scratchpad/T559a-qa/gate.log; 1206 ids, ETA 2h15m from
  ~09:20; 39 done, no failure so far.
- NOT YET DONE: the gate result, `python tools/memgate.py --corpus full` (with --build-log of the build above), verdict.

### Done so far (first pass with T799m's axiomc2.exe copy = HEAD + frame.ax only; std = snapshot)
- Independent expected values (Python, gen_hash_vectors.axh64 + IEEE) for every primitive through `T: Trait` and
  through `@derive`, pairwise over boundary values; interp, -O0, -O1: all equal (u8..u128, i8..i128, usize, isize,
  bool, char, (), Str, f16, f32, f64).
- `== != < <= > >=` on Str (121 pairs) and `==`/`!=` in generics on NaN, -0.0, tuples, i128: equal to expected.
- Mutations in the snapshot (Str byte order reversed; i128 hash high half): native and native-O1 tests FAIL; restored.
- Added tests/std/core_impls/qa_limits_generic.ax.
- own-trait / derive tests (31 files with own clone/eq/cmp/hash methods + 6 groups): 100 PASS; ui/derive 42, typeck/int128 5,
  mir/derive 2 PASS. archcheck: 0 violations.

### Findings (none blocking so far)
1. MINOR (consequence of the spec-required impls, pre-existing lookup rule): a program that loads std.core.cmp (also
   indirectly, e.g. `use std.core.float.FpCategory`) and has its own method `clone` on a primitive (user trait or
   inherent `impl i32`), or `cmp`/`eq` on Str/i128/u128/(), ran at HEAD and is now AX_TRAIT_AMBIGUOUS_METHOD.
   `eq`/`cmp` on i32 behaved so at HEAD already. A user `impl std.core.cmp.PartialEq for Str` is now AX_TRAIT_OVERLAP.
2. Follow-up, unrelated to this task (compiler, silent wrong value): `'\u{0}'`, `'\u{00}'` evaluate to 117 ('u')
   (interp and native); the Str literal `"\u{0}"` is right (one byte 0). Reproducer: `print_int('\u{0}' as i64)` prints 117; `'\0'` is right.

## Files changed
- tests/std/core_impls/qa_limits_generic.ax
