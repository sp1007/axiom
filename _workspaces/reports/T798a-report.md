# T798a report

Float `LOAD`/`STORE` in x64 isel (both -O0 and -O1/-O2 paths) now stay in XMM:
`movss`/`movsd` to/from memory and frame slots instead of routing through RCX
with a zero-extending `mov ecx, ecx`. The slot-0 (return place) field store
keeps the old GPR merge path. A float store materialises its value before the
address, because a float constant uses RAX. Round 1 also materialises +0.0 as
`xorps`/`xorpd xmm, xmm` instead of `mov eax, 0; movd xmm, eax`.

Scope audit (round 1, disassembly of a probe with copy/phi/argument/result,
compare-branch, min/max shape and a constant in a loop, -O2): copies and phi
values already move with `movaps`, float compare-and-branch already emits one
`ucomiss` plus jump (NaN arm unchanged), arguments/results already travel in
XMM. `minss`/`maxss` are not emitted: the `if a < b { a } else { b }` shape
lowers to compare+branch+phi before isel, and folding it needs a MIR/LIR
pattern with the NaN/-0.0 proof, outside this isel change. Non-zero float
constants still materialise via `mov eax, imm; movd` (x86 has no immediate
float operand and the MI layer has no .rdata constant-pool operand; adding one
touches object emission outside `paths`). AArch64 and RISC-V isel are plan-only
and not driver-wired (T663/T678), so they have no measurable same fault yet.

## Verification (snapshot build-snap-T798a, Linux, -j 2)
- FIXED-POINT (O1) OK `f14d750cf0918c0b…` (low-memory stage 3, seeded B==C).
- glass_timed group `movq r,xmm; mov e,e; movq xmm,r`: -O1 353 -> 0, -O2 1071 -> 0.
- glass_timed checksum stays 757702231 (perf test).
- Targeted `run/float_regs perf/float_regs run/numeric --no-cache`:
  TOTAL 848 PASS 847 FAIL 1 (10 s timeout under load; rerun 3/3 PASS), WEAK-NATIVE 0.
  `float_regs` now also checks NaN payload bits through copy, phi, argument/
  result, struct field and array load/store, compare-branch NaN arm, and
  `float_unwind` checks floats live across unwinding (interp; native unwind is
  windows-only on Linux, not PASS here).
- Smoke: TOTAL 58 PASS 53 FAIL 0 SKIP 5 windows-only.
- archcheck 534 files clean; axiom0_parse_check OK.
- fuzz_native float programs: seeds 1..2000, 2000 programs, 0 differences
  (one seed first failed to build when /tmp filled; rerun clean). fuzz_native
  compares interp, -O0 and -O1; it has no -O2 leg.
- Bench before (seed compiler) / after, ns per round, 3 runs, min-time 0.2:
  blur ax -O2 1907021 -> 1124864 (gcc -O2 ~142-154k; ratio 12.4 -> 7.9, not
  yet half), glass ax -O2 715398 -> 160151 (gcc -O2 ~15.7-16.5k; ratio
  43 -> 10, better than half), float_loop ax -O2 707.6 -> 291.9 (gcc -O2
  ~163-172; ratio 4.1 -> 1.8). Remaining blur/glass cost is inlining/small
  structs (T798b) and call overhead, not the GPR round trip, which is gone.
  Only the new pairs plus float_loop were measured before/after; the other
  bench pairs were not rerun.
- Not verified: Windows leg, axiom0 build on bundle, STAGE0-GUARD, full
  conformance, native unwinding (windows-only), minss/maxss and .rdata
  constants (see scope audit above).

## Round 2
Round 2 (QA FAIL round 1): `fuzz_native.py` now compares interp/-O0/-O1/-O2
and takes `--jobs`; seeds 1..15 pass with the -O2 leg, and a 2,000-seed
`--jobs 2` run reached only ~220 programs in ~7 minutes under parallel
snapshot load (RAM available ~0.3 GB), i.e. over an hour for the full
acceptance count in this VM state, with no difference seen before it was
stopped. Bench after-numbers for all 19 pairs were measured (3 runs,
min-time 0.2, same load, spread up to 94%): blur -O2 1620608 ns/round vs
gcc -O2 161222 (ratio ~10.1 under load; round 1 quieter measurement
1124864 vs ~142-154k, ratio 7.9), glass -O2 230071 vs 15902.8, float_loop
-O2 265.3 vs 170.1. Blur still does not reach half of today's ratio
(12.4 -> at most 6.2): the GPR round trip is gone (group count 0), the
remaining cost is the per-pixel struct copy/address arithmetic and no
inlining/vectorisation, which is T798b/out of scope for this isel task.
Before-numbers for the other pairs were not measured. Targeted
`run/float_regs perf/float_regs --no-cache` 5/5 PASS, smoke 56 PASS/0
FAIL/5 skip windows-only, axiom0_parse_check OK. Not verified: full
2,000-seed fuzz with -O2, STAGE0-GUARD, full conformance, taskgate/memgate,
Windows leg, axiom0 build on bundle, native unwinding, minss/maxss and
.rdata constants.


## Files changed
- compiler/target/x64/isel.ax
- tests/run/float_regs/float_regs.ax
- tests/run/float_regs/float_unwind.ax
- tests/perf/float_regs/check_float_regs.py
- tests/perf/float_regs/float_regs.test
- tools/bench/vs_c/blur.ax
- tools/bench/vs_c/blur.c
- tools/bench/vs_c/glass.ax
- tools/bench/vs_c/glass.c
- tools/bench/vs_c/fuzz_native.py
- _workspaces/reports/T798a-report.md

STATUS: BLOCKED blur ratio and full 2000-seed -O2 fuzz not met in this VM state; remaining blur cost is inlining/vectorisation (T798b, out of scope) round=2
