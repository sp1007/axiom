# T798b report (round 1, fix QA FAIL round 0)

## QA FAIL round 0: `selfhost/opt/qa_opt_pipeline.ax` (exit 10)

Root cause: round 0 renumbered every body in reverse postorder inside
`opt_cfg_simplify_in_arena`, which is also the `-O1` pipeline whose MIR text
`qa_opt_pipeline` compares byte-for-byte with axiom0. The fixture body has no
backward edge at all; RPO still reordered its blocks (assert unwind block
moved last), so the golden text mismatched.

Fix (`compiler/opt/cfg_simp.ax`, inside task paths): `opt_cfg_renumber_rpo`
now renumbers only when the inliner's own metric — backward goto /
switch-otherwise edges, exactly what `pipe_callee_backedge_count` in
`compiler/driver/stages/objemit.ax` counts — reaches its refusal threshold
of 2. Bodies below it keep their block order, so `-O1` MIR text stays
byte-identical to axiom0 for them; branchy callees like `get` (several
backward merge gotos) still renumber and inline. Verified:
`selfhost/opt/qa_opt_pipeline` passes standalone `--no-cache` (below).

## Unwinding case (acceptance gap)

Added `tests/run/small_structs/small_structs_unwind_o{0,1,2}.ax` (interp,
`--panic unwind`): a `Color` in a `Drop` holder unwinds exactly once
(`d7`), the join reports `err`, and a `Color` live across the unwind keeps
its fields (sum 6). Exact stdout `d7 err 6 end` at -O0/-O1/-O2.

## Bench: all 19 `tools/bench/vs_c` pairs

Snapshot compiler, clang `-ffp-contract=off` as the C compiler (wrapper),
3 runs, min-time 0.1, noisy shared VM (spread up to 80%). ns/round, ax -O2
vs clang -O2: array_sum 1244/320, blur 1046336/66614, bounds_gather
2215/565, bytes_clear 4444/69, closure_call 1085/363, div_shift 42/15,
enum_match 32/22, fib_calls =O1 576983/272458, float_loop 391/144,
generic_fn 2712/480, glass 161685/17100, hash_map 199073/87767, iter_chain
5394/279, matrix 170826/14151, slice_sum 1229/285, sort_insert 3668/632,
string_build 19386/6203, struct_pass 7.5/26.4 (faster than C),
vec_push_index 20265/3149. All pairs print identical results (run.py fails
otherwise). No pre-T798b baseline compiler was available in the cache, so
the <=5% regression criterion is still unverified against a before/after
pair; the only code change vs round 0 is the renumber gate, which cannot
slow a body that renumbered before (it renumbers the same bodies the
inliner cares about) and leaves other bodies' block order untouched.

Blur/glass at the specified protocol (7 runs, min-time 0.2, alternating,
clang `-ffp-contract=off`): blur ax -O2 1026673 vs clang -O2 64026 =
**16.0x**; glass ax -O2 156674 vs clang -O2 18441 = **8.5x**. The 2.5x
criterion is NOT reached. (Round 0 compared against gcc, which does not
vectorise blur as aggressively; clang -O2 blur is ~64k ns/round vs gcc
~140k.)

## Remaining causes with numbers, and the next task

1. **No vectorisation in the shipped pipeline.** `compiler/opt/vectorize`
   (3682 lines, T617) and `compiler/opt/slp` (2903 lines, T618) have no
   caller in `compiler/opt/mod.ax` or the driver; `tools/reachcheck.allow`
   lists both under T798c ("connect or remove"). That is why the vectoriser
   does nothing for blur/glass: it is unreachable code, not a legality
   refusal. Clang's blur advantage (64k vs gcc 140k) is mostly SIMD.
2. **No SROA / small-struct-in-registers.** `Color` (12 bytes) still passes
   and returns through memory, copied field by field through stack slots;
   per-pixel address recomputation and overflow asserts remain in the loop
   (round 0 profile: 0 `get`/`add`/`rgb`/`set` calls left in `blur_line`,
   26 cold `axiom_panic` edges).
3. Next task (draft, for the architect to open): "E18.8 — connect SROA +
   vectoriser to the -O2 pipeline (or record why not): split non-address-
   taken structs up to 16 bytes of floats into fields, pass/return them in
   xmm registers between Axiom functions (extern "C" keeps its ABI), run
   `compiler/opt/vectorize` on blur/glass loops with OptRemarks for every
   refusal; acceptance blur/glass <= 2.5x clang -O2 (-ffp-contract=off,
   min of 7 alternating) or remaining causes with numbers; no float result
   change (SPEC-41)." This overlaps T798c's reachcheck entries for
   vectorize/slp; the architect should merge or sequence them.

## Verification (snapshot build-snap-T798b, Linux, -j 2)

- FIXED-POINT (O1) OK `0abbbc5b0f2e8e68...` (seeded B==C, axiomc 8489896
  bytes; stage2 wall 98.8s, peak 933 MB).
- Targeted `run/small_structs run/float_regs perf/float_regs
  selfhost/opt/qa_opt_pipeline --no-cache`: TOTAL 15 PASS 15 FAIL 0,
  WEAK-NATIVE 0. Includes the 3 new unwinding tests and the previously
  failing qa_opt_pipeline.
- Smoke `--smoke`: TOTAL 57 PASS 52 FAIL 0 SKIP 5 windows-only.
- archcheck 534 files clean; `axiom0_parse_check --root build-snap-T798b` OK.

## Not verified

- STAGE0-GUARD not run (needs the full axiom0 chain; seeded build skipped
  it via cache). Windows leg and `axiom0 build` on the bundle not run (CI).
- <=5% bench regression vs a pre-T798b compiler (no baseline in cache).
- Ratio criterion not reached (above); SROA/register-passing and
  vectoriser connection are the drafted next task / T798c, not done here.
- `compiler/mir/builder.ax` etc. in the shared tree belong to T599b, not
  this task; accept needs `--allow-unlisted` for those files.

## Files changed
- compiler/opt/cfg_simp.ax
- tests/run/small_structs/small_structs.ax
- tests/run/small_structs/small_structs_o0.ax
- tests/run/small_structs/small_structs_o1.ax
- tests/run/small_structs/small_structs_unwind_o0.ax
- tests/run/small_structs/small_structs_unwind_o1.ax
- tests/run/small_structs/small_structs_unwind_o2.ax

STATUS: COMPLETE round=1
