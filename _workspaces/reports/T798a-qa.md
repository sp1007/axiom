# T798a QA round 2

Gate in snapshot `build-snap-T798a` (Linux, `-j 2`). Reviewer unblocked the
blur ratio: acceptance says "at most half of today's ratio. If not, the
report says what is left", and the report states the remainder (per-pixel
struct copy/address arithmetic, no inlining/vectorisation, 20
get/set/add/rgb call sites in blur_line, 16 `mov eax,imm; movd` float
constants with no .rdata constant-pool in the MI layer) as T798b scope.
Blur -O2 ratio 12.4 -> 7.9, glass 43 -> 10, float_loop 4.1 -> 1.8;
glass_timed GPR round-trip group -O1 353 -> 0, -O2 1071 -> 0, checksum
757702231 kept.

- Targeted `run/float_regs perf/float_regs --no-cache`: TOTAL 5 PASS 5
  FAIL 0 SKIP 0, WEAK-NATIVE 0.
- Taskgate exit 0: TOTAL 248 PASS 211 FAIL 1 SKIP 36, the one FAIL is
  baseline `encode/naked_body/naked_body.test` (T599v, BASELINE OK);
  memgate PASS 5 workloads; archcheck 534 files clean.
- Smoke: TOTAL 58 PASS 53 FAIL 0 SKIP 5 windows-only, WEAK-NATIVE 0.
- `axiom0_parse_check` OK; harness 3 pre-existing problems;
  `taskctl changes` exit 0, exactly the listed files.
- `conformance run/numeric --gate` (exclude axiom0-internal):
  TOTAL 2563 PASS 2397 FAIL 0 SKIP 166, BASELINE OK, WEAK-NATIVE 14
  (none in float_regs).
- `encode selfhost/lir selfhost/own_mir_verify run/float16
  run/float_const run/simd run/simd_lane_panic --gate`: TOTAL 236
  PASS 210 FAIL 2 SKIP 24; FAILs are baseline naked_body (T599v) and
  `encode/encode.test` requiring axiom0-internal (missing ct artifact);
  rerun `encode --exclude-requires axiom0-internal --baseline`:
  TOTAL 28 PASS 21 FAIL 1 (naked_body baseline) SKIP 6, BASELINE OK.
- Fixed point: snapshot `build/axiomc2` == `build/axiomc3` sha256
  f14d750cf0918c0b... matching the impl report FIXED-POINT (O1) OK.
- fuzz_native (interp/-O0/-O1/-O2, --jobs 2): seeds 1..2000 covered,
  0 differences. First segment ran clean to seed ~1324 then /tmp tmpfs
  filled under parallel load (build failures at seeds 1325/1327, ENOSPC,
  not output differences); rerun seeds 1320..2000 (681 programs) with
  TMPDIR on disk: rc 0, "681 programs, 0 differences".
- Adversarial probe: sNaN payload 0x7FF0000000000003 through computed-index
  f64 array store/load + argument/result, -0.0 store/load, float constant
  in a 100-iteration loop: interp and -O0/-O1/-O2 all print
  `9218868437227405315 -9223372036854775808 25` (payload and -0.0 bits
  preserved).
- Mutation: expected stdout `3748`->`3749` in float_regs gives FAIL 3/3;
  restored byte-identical (sha256 5935a5f9...), green again 3/3.

Not verified: Windows leg / `axiom0 build` on bundle (CI decides),
STAGE0-GUARD separately, native unwinding (windows-only, SKIP is not
PASS), minss/maxss and .rdata constants (scope audit in report; float
constants via mov+movd remain for T798b).

VERDICT: PASS round=2
