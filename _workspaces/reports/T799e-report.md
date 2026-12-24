# T799e report — quadratic `static mut` lookup in the unsafe check

Done: all acceptance items are covered (results below).

## Change (`compiler/types/check/unsafe_check.ax`)
Applied `_workspaces/parked/T799/fix1-v2.patch` (profiling agent of T799) and reviewed it line by line.
- `sec_collect_mut_statics`: `static mut`, not `@tls`, top-level items only, declaration order, collected once;
  `sec_find_mut_static_by_path` keeps the same match rule (symbol, else name when the path has no symbol).
- `sec_os_find_node`: a `PtrU32Map` (item address: even key; `symbol << 1 | 1`: odd key). The first node of a key wins
  for both kinds, as the two linear searches did. One change to the patch: the address key is inserted only when
  absent (the patch let the last node win; no item is known to appear twice).
- `g_ptr` is `address_of(*os_graph)` (address of the whole value). The other casts that take a field address are of
  `HirFile`, `Thir`, `StrInterner`, `DiagSink`; none of those structs is changed. `SecBodyWalkCtx` is unchanged.
- Memory: the map is heap memory, freed at the single exit of `typeck_check_safety_profile`; with no function node it
  stays at capacity 0. The list cells live in the diagnostic arena.
- Diagnostics: the walk itself is unchanged, so their order is unchanged.

## Tests
- `tests/ui/static_mut_lookup/` (positions, sandbox, comptime, shadowed, cross_module). Expected output recorded with
  the compiler before the change (`scratchpad/T799/base.exe`); 5/5 PASS with it and with the patched compiler:
  `python tools/axtest.py --compiler <exe> --std-root std --filter ui/static_mut_lookup --no-cache`.
  The `@tls` case is written `@thread_local` (the attribute the HIR recognises).
- `tests/perf/typeck_growth/`: typeck(4N)/typeck(N) <= 12 on a generated program with many items and many path
  expressions. Measured: patched 6.66 (0.150 s / 0.996 s), before 33.12 (0.558 s / 18.485 s, FAIL).
  The program has no `static` item on purpose, see below.
- From T799: `check` with the patched compiler gives the same output as the unpatched one on 1598 test files (named in
  its report).

## Found, not fixed here (outside the task's paths)
`conc_find_static_item` (`compiler/own/unsafe.ax`) walks all items too, as soon as the program has any `static` item,
and the concurrency check runs twice (from the typeck stage and from the own stage). On a generated program with 12,000
structs, 300 functions and one `static mut` it took 9.0 s of 20.7 s CPU in the compiler before this change
(`sec_find_mut_static_by_path`: 8.8 s). The compiler's own sources are affected only if they declare a `static`.

## Commands and results
- `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T799e` -> HEAD d6e5cbd + 12 files.
- In `build-snap-T799e`: `python tools/build_axiomc.py --out build --time-passes` (under the shared build lock) ->
  `FIXED-POINT (O1) OK` (B == C, sha256 f397addef8d2598c386e0238af8ac34e75c4ad6354f699bd3b324cd05f4dcf5a),
  `STAGE0-GUARD OK`, `BUILD-AXIOMC OK`. Stage 1 was compiled by the frozen axiom0 (its usual reduced bundle, functions a build never executes stubbed).
- `-O1` byte identity: seed A in that build is the HEAD compiler (compiler-cache `axiomc2_O1_1cf6e591c9a0ba0e.exe`,
  "cache hit (HEAD base commit inputs)", sha256 f1c2eea0414016d9) compiling the new bundle; B and C are compilers with
  the change compiling the same bundle (`cmp`: bundles identical). All three outputs have sha256 f397addef8d2598c...
  Wall time of that step: old compiler 667 s, new compiler (stage 3) 161 s.
- `python tools/taskgate.py --task T799e --compiler build/axiomc2.exe --build-dir build --exclude-requires
  axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T799e.json` -> exit 0: 317 ids,
  `TOTAL 516 PASS 511 FAIL 0 SKIP 5 XFAIL 0`, BASELINE OK, archcheck clean, smoke-check OK, memgate PASS (M2;
  b2_json_fmt_O1 arenas +1.9 %, within the 2 % ratchet), wall 1089 s. WEAK-NATIVE: 0 in the task's own tests.

- `-O0` byte identity: `python scratchpad/T799e/cmp0.py` (scratchpad
  `C:/Users/sp/AppData/Local/Temp/claude/s/392722426017/scratchpad/T799e/`, output `cmp.log`): new compiler and HEAD
  compiler on the new bundle -> identical, 28471808 bytes, sha256 2a5e523eed5f4808eb03308a0c7d30361573224654ce60a12e48f577c79b8d64.
  `typeck` in the same runs (beside other agents' builds): before 611.1 s wall / 583.3 s CPU estimate, after 32.6 s /
  29.7 s (19.6 times less CPU). Whole build: CPU 727.2 -> 148.3 s.

CPU time of `typeck` on the compiler bundle (T799, alternating runs): 577.5 s before, 27.0 s after (more than four
times less). Whole self-build: 702 -> 161 s CPU (T799).

## Files changed
- compiler/types/check/unsafe_check.ax
- tests/perf/typeck_growth/typeck_growth.py
- tests/perf/typeck_growth/typeck_growth.test
- tests/ui/static_mut_lookup/comptime.ax
- tests/ui/static_mut_lookup/cross_module/axiom.toml
- tests/ui/static_mut_lookup/cross_module/src/a.ax
- tests/ui/static_mut_lookup/cross_module/src/b.ax
- tests/ui/static_mut_lookup/cross_module/src/main.ax
- tests/ui/static_mut_lookup/positions.ax
- tests/ui/static_mut_lookup/sandbox.ax
- tests/ui/static_mut_lookup/shadowed.ax

STATUS: COMPLETE round=0
