# T655w — Machine IR verifier: rules that check nothing, and its cost

## What was done

- `compiler/backend/session.ax`: the session gate no longer assumes the
  frame facts. `vmc_frame_facts` emits the function's real prologue
  (`x64_frame_emit_prologue`) into a scratch section and decodes it
  sequentially (pushes, `movaps` XMM saves, the probe loop's
  `test [rsp], eax`, endbr64, canary GS load, realign/clash touches,
  interrupt head pushes). `callee_saved_saved_mask` and
  `has_stack_probe` in the verify context come from those emitted
  bytes; the modified mask stays the regalloc plan mask from the
  layout. An undecodable prologue form falls back to the plan so an
  unknown form never rejects a valid frame. The 64-instruction window
  buffer is allocated once per body instead of re-initialized per
  chunk, and the third operand is translated only for three-operand
  forms.
- `compiler/backend/verify_mc/mod.ax`: the instruction window is
  passed by `view` (`verify_mc_view` is the implementation; the
  by-value `verify_mc` stays for probes outside this task's paths),
  `check_operand` takes context/instruction by view and the
  descriptor, operand constraint and register descriptor by pointer;
  descriptor operand count and effect flags are hoisted out of the
  per-operand loops.
- `compiler/target/isa/mod.ax`: `isa_lookup_ptr` returns a pointer
  into the static table instead of copying the descriptor row per
  instruction and reads row fields through the pointer;
  `reg_at_ptr` does the same for register descriptors;
  `reg_count_fast` avoids copying the `RegisterFile` row per operand.
- `compiler/target/x64/encode.ax`, `compiler/target/x64/frame.ax`
  (round 1, paths extended by the architect): the four prologue
  emitters now emit the page-probe loop for frames of `>= 4096`
  bytes, matching SPEC-81 rule 10 and the verifier. Before, a frame
  of exactly 4096 bytes had no probe and passed only because the
  session asserted `has_stack_probe = true`; with the honest gate
  the bundle build failed with a missing-probe ICE on
  `vp_parse_bb_item`. This changes emitted code for exactly-4096
  frames (one probe loop added), so self-build output is not
  byte-identical to the pre-task compiler; it is a fixed point
  (below) and the change is the spec-required one.
- `tests/selfhost/backend/session_verify_mc_probe.ax.in`: frame tests
  through the real session path — a used XMM6 whose save the emitter
  skips (no save offset) is refused with `VERIFY_ERR_CALLEE_SAVED`,
  the same frame with a save offset passes, a large naked frame is
  refused with `VERIFY_ERR_STACK_PROBE`, the same large normal frame
  (probe loop emitted) passes, a used RBX push passes.

## Measurements (Linux, snapshot build-snap-T655w, -j 2)

- Before (round 0, quiet machine): `mverify 1.5485s` in
  `axiomc build axiomc_bundle.ax -O1 --time-passes`.
- Round 1 first build (probe threshold fix only, quiet):
  `mverify 1.2951s`, frame pass 6.2943s.
- After the pointer/hoist/window-buffer changes the VM was loaded by
  parallel agents (load average 2.6–4.6), so absolute times inflated
  roughly 1.4–2.9x across all passes; the mverify/frame ratio went
  0.207 (before) -> 0.185 -> 0.138 (final). The `<= 0.5s` acceptance
  is NOT proven on this VM; it needs a quiet-machine or Windows
  measurement. No verifier rule was weakened to get the number.
- Fixed point: stage-3 `FIXED-POINT (O1) OK`
  sha256 `3dd105d8a99f344dd0c575a1610251b0011ff6d1e1cdda0bf866c66c4010a061`;
  rebuilding the bundle with the stage-2 binary reproduces it
  byte-identically.
- Targeted: `verify_mc`, `isa_table`, `session_verify_mc` 3/3 PASS,
  WEAK-NATIVE 0. Smoke 55 PASS / 0 FAIL / 5 skip windows-only.
  archcheck 519 files clean. `axiom0_parse_check` OK. No compiler
  module added or removed, so `stage1_stubs.txt` is unchanged by
  this task.
- Not verified: Windows leg, full taskgate (QA), mverify <= 0.5s on
  a quiet machine.

## Files changed
- compiler/backend/session.ax
- compiler/backend/verify_mc/mod.ax
- compiler/target/isa/mod.ax
- compiler/target/x64/encode.ax
- compiler/target/x64/frame.ax
- tests/selfhost/backend/session_verify_mc_probe.ax.in
- tests/encode/axiom/gnu_as_vectors.ax
- tests/selfhost/encode/qa_encode_edge_cases.ax.in
- tests/selfhost/isel/qa_frame_layout_and_verify.ax.in
- _workspaces/reports/T655w-report.md

## Round 2 (fix QA FAIL round=1) — BLOCKED on paths

The three taskgate failures are all golden/copy updates for the
`>= 4096` probe threshold, and all three source files are outside
this task's `paths:`:

1. `tests/encode/axiom/gnu_as_vectors.ax` (verbatim copy of
   `compiler/target/x64/encode.ax`; regenerate with
   `tools/gen_encode_tests.py`, which also rewrites
   `tests/encode/encode_tests.inc`).
2. `tests/selfhost/encode/qa_encode_edge_cases.ax.in` — frame 4096
   golden: 22 bytes/no probe -> 52 bytes, `mov rax, 4096`
   (bytes 17/18 = 0x00/0x10).
3. `tests/selfhost/isel/qa_frame_layout_and_verify.ax.in` — frame
   4096 golden: 22 bytes `sub rsp, 4096` -> 52 bytes
   `mov rax, 4096` + probe `test [rsp], eax` at bytes 32..34.

Verified in snapshot `build-snap-T655w` only (main tree untouched):
applied exactly those updates there, regenerated the encode/isel
bundles and encode tables, then targeted
`encode_tables_current`, `qa_encode_instructions_and_edges`,
`qa_isel_all` PASS 3 / FAIL 0 / SKIP 4 (native modes windows-only
on Linux, not PASS), smoke 52 PASS / 0 FAIL / 5 skip,
archcheck 519 files clean, `axiom0_parse_check` OK. Golden change
reason: SPEC-81 probe threshold `>= 4096` (round 1 emitter fix);
no test dropped or weakened.

Architect: extend `paths:` with `tests/encode`,
`tests/selfhost/encode`, `tests/selfhost/isel` (and
`tools/gen_encode_tests.py` if regeneration must be in-tree), then
round 3 applies the verified update in the main tree.

## Round 3 (paths extended, verified update applied)

Applied the round-2 snapshot-verified updates in the main tree:
verbatim encode copy refreshed and the two frame-4096 goldens
updated for the SPEC-81 `>= 4096` probe threshold (52 bytes with
probe loop); no test dropped or weakened, golden reason as above.

Verified in refreshed snapshot `build-snap-T655w` (Linux, -j 2):
targeted `encode_tables_current`,
`qa_encode_instructions_and_edges`, `qa_isel_all`, `verify_mc`,
`session_verify_mc`, `isa_table` `--no-cache` TOTAL 10 PASS 6
FAIL 0 SKIP 4 (windows-only native modes, not PASS),
WEAK-NATIVE 0; smoke TOTAL 61 PASS 56 FAIL 0 SKIP 5 windows-only;
archcheck 519 files clean; `axiom0_parse_check` OK.
Not verified: Windows leg, full taskgate (QA), mverify <= 0.5s
on a quiet machine (still unproven, see Measurements).

STATUS: COMPLETE round=3
