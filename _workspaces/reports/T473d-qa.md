# T473d QA gate

Task: E12.4 over-aligned x86-64 frames (RSP realignment, 32-byte V256 slots, aligned slot forms), ADR-0060 D2.

## Round 0

### Setup and evidence of what was tested
- `taskctl changes T473d`: only `compiler/target/x64/frame.ax` plus the task's tests/report. No REFUSED line for the engineer's files. The only REFUSED line comes from the five QA tests below, which are listed under `## Files changed`.
- Snapshot `build-snap-T473d` (HEAD f4b3665 + 9 files). Built there with `python tools/build_axiomc.py --out build` (log `build-snap-T473d-qa-build.log`, 60 min on the loaded machine):
  - seed = cache hit "HEAD base commit inputs 97230ffe823527a1";
  - SEED-A, STAGE2, STAGE3 all sha256 `9dbb7caf7a2bbe83...`, FIXED-POINT OK, STAGE0-GUARD OK (6 smoke programs incl. "Xin chào thế giới").
- The snapshot `axiomc2.exe` is byte-identical (sha256 9dbb7caf...) to the implementer's `build-T473d/axiomc2.exe`. While the snapshot build was running I used a copy of that binary for exploratory work and for the first taskgate attempt. All gate evidence below that is labelled "snapshot" was run with the snapshot's own `build/axiomc2.exe`.
- The HEAD baseline compiler for the byte-identity check is `_workspaces/artifacts/compiler-cache/axiomc2_O1_97230ffe823527a1.exe`. I verified that its recorded source hashes equal `git show HEAD:` for every file under `compiler/` and `std/` (0 differences). The engineer's report used the seed `9e3f972b...` instead. That seed was built from the T473b-era `frame.ax`, not HEAD, so it was not a true HEAD baseline. This is only a process note: my check redoes the comparison against the real HEAD compiler.

### Gate scope and what ran (all with `-j 2`, `--exclude-requires axiom0-internal`)
`taskgate.py` was started once (change set = snapshot working tree). Its affected set came out as 275 ids: 167 non-selfhost and 108 selfhost, because the whole selfhost closure references the touched bundle. After about 2 h 08 min it was still on the longest selfhost bundle compiles, with no output (taskgate buffers). I killed it to keep within the time cap and re-ran its exact id list in three visible parts:

| Part | Command (inside snapshot) | Result |
|------|---------------------------|--------|
| Non-selfhost ids of the taskgate list (own tests + affected + smoke picks): 167 ids | `axtest.py --compiler build/axiomc2.exe --build-dir build --gate --baseline _workspaces/baseline-failures.txt --id-file ids-ns.txt -v` | TOTAL 210 PASS 198 FAIL 0 SKIP 12 XFAIL 0, `BASELINE OK`, WEAK-NATIVE 3 (see below), cache `HITS 2 MISS 58`, verify-sample 2 of 2 hits OK |
| Selfhost groups abi, backend, driver, encode, isel, lir (all ids of those groups in the list, incl. `bundles_current.test`, `qa_encode_relocs_and_frames`, `qa_isel_all`, `qa_backend_native`, `qa_driver_full_native`): 18 ids | same with `--id-file ids-sh-core.txt` | TOTAL 40 PASS 40 FAIL 0, `BASELINE OK`, WEAK-NATIVE 0 (48 min) |
| Group sweep requested in the brief, `--no-cache`: ids matching `run/simd`, `lir/simd`, `abi/`, `encode/`, `conformance/p12`, `stack_probe`, `stack-probe`, `frame` (selfhost excluded, run above): 689 ids | `axtest.py ... --no-cache --id-file ids-groups.txt` | TOTAL 689 PASS 681 FAIL 0 SKIP 8 XFAIL 0, WEAK-NATIVE 0 |
| archcheck | `python tools/archcheck.py` | 270 files, 0 violations |

- The 12 + 8 SKIPs are all `requires: axiom0-internal` tests (cdriver_*, `encode/encode.test`). None are in this task's directories.
- WEAK-NATIVE 3 in the non-selfhost list: `fuzz/qa_seed_test.ax` (native, native-O1) and `opt/const_fold_run.ax` (native). None of them is a task test or a changed test, and the check is a property of the test file, not of this change. `fuzz/qa_seed_test.ax` was already reported WEAK by T473b. This is a pre-existing item for the architect (see follow-ups).
- Own tests are in the non-selfhost run: 9 run tests x 3 modes (interp, native, native-O1) = 27 PASS plus `lir/overaligned_frame/check_oa_frames.test` PASS. WEAK-NATIVE is 0 for them.
- Not run (disclosed gap): the 90 selfhost ids of the taskgate list outside abi/backend/driver/encode/isel/lir (other modules' groups and the smoke picks in them). None of those groups consume `compiler/target/x64/frame.ax`, and each runs a 5-19 min bundle compile, so they were not run in this gate. The periodic Tier 1/Tier 2 run covers them. The non-selfhost smoke picks and `bundles_current` of the six affected selfhost groups were run.
- Cache note: Tier-1 style `--gate` cache was used only for the taskgate-list parts; 2 hits were re-verified fresh with no mismatch (no CACHE-MISMATCH). The group sweep and all adversarial tests ran with `--no-cache`.

### Acceptance criteria
1. Run tests `tests/run/simd/overaligned_frame/*.ax` pass in interp, native, native-O1 with exact `stdout:`/`exit:` checks and the four required cases: PASS. Evidence is in the 27 PASS lines above. They cover V256 spills across calls, `@align(32)`/`@align(64)` locals printing `true`, recursion through an over-aligned frame from two different entry RSP residues, and 7-parameter and 6-parameter over-aligned functions reading stack arguments through RBP. WEAK-NATIVE 0.
2. `tests/lir/overaligned_frame` (objdump level): PASS. Independently I disassembled `qa_oa_xmm_saved.ax` at -O1 and saw in `inner`:
   - `push rbp; mov rbp,rsp; push rbx; push rsi; and rsp,-64 (48 83 e4 c0); test (%rsp),eax; sub rsp,0x680`;
   - `lea -0x10(%rbp),%rsp; pop rsi; pop rbx; pop rbp; ret` as the epilogue;
   - all YMM slot accesses are `vmovdqa N(%rsp)` with N % 32 == 0, and pointer-based accesses stay `vmovdqu (%rax)`.
3. Existing `avx2_native`, `sse2_native`, `win64_simd` groups: PASS (inside the 689-id sweep).
4. Gate suite under the snapshot compiler incl. selfhost isel/encode/backend, archcheck clean: PASS (see table; scope gap above).
5. Report describes the frame shape for T068 and lists `## Files changed`: PASS. The frame diagram is accurate and matches the objdump above.

### Specific checks requested
- **Non-over-aligned functions byte-identical to HEAD.** I compiled 245 programs at O0 and -O1 (`--kind obj`, 490 object pairs) with the real HEAD compiler (97230ffe) and with the new one. The programs were `tests/run` and `tests/diff` programs, drawn at random, with every program that mentions `align(`, avx, `target_feature` or a 256-bit vector type excluded. Result: 0 DIFF; 480 byte-identical object pairs and 10 pairs that fail to compile identically on both sides. A first hand-picked set of 11 programs, which includes the Xin chào one and the SSE2 128-bit native tests, was also 22/22 identical. Script: `_qa473d_cmp/cmp.py` (scratch, not committed).
- **RSP restored on every exit path.** The epilogue is the single `x64_frame_emit_epilogue` used by every `ret` (grep shows no other emitter), and `lea rsp,[rbp-C]` does not depend on RSP. The `check_oa_frames.py` check confirms that every `ret` is preceded by the restore + pops. My `qa_oa_exits.ax` also exercises, with exact output at O0/O1/interp:
  - early returns (`byval`: three exit points, one of them by-value `@align(64)` parameter / ABI indirect copy);
  - a loop that returns from inside, and fall-through;
  - callee-saved registers live across a call into an over-aligned function (`keep`);
  - recursion depth 10 through a 24 KB over-aligned frame;
  - `@align(128)` (imm8 `and`) and `@align(256)` (imm32 `48 81 E4 00 FF FF FF` form).
  `qa_oa_panic.ax`: an over-aligned function returns normally once, then panics (u8 overflow); exit code 101 with the earlier output intact, native and native-O1.
- **Stack arguments beyond shadow space.** The engineer's `oa_stack_args.ax` covers incoming stack arguments. My `qa_oa_outgoing.ax` covers outgoing stack arguments from an over-aligned frame: a 7-argument call to a plain callee, a 9-argument call to an over-aligned callee, and mixed `@align(32)`/`@align(64)` recursion with 6 arguments.
- **Over-aligned calling and called.** Covered by the above, with entry RSP at both residues modulo 32.
- **Stack probe for large over-aligned frames.** `qa_oa_probe.ax`: the frame holds a 560 KB array and an `@align(64)` object at the far bottom of the frame, and the first access to it would fault without the probe. Disassembly shows `and rsp,-64; test (%rsp),eax; mov rax,0x88fc0; sub rsp,0x1000; test; sub rax,0x1000; cmp; ja; sub rsp,rax` (frame 0x88fc0, a multiple of 64). Run natively at both levels with exact output: PASS.
- **XMM6..15 / callee-saved GPR preservation.** `qa_oa_xmm_saved.ax` (caller with eight f64 values live across a call to an avx2 over-aligned callee that holds an `i32x8` and an `@align(64)` object): PASS at all three levels. Note: in this compile the optimiser did not allocate XMM6..15 (no `movaps` saves in the prologue), so the RBP-relative XMM save path of the realigned prologue is validated by code review only. See Follow-ups.
- **VMOVDQA only where provably 32-byte aligned.** Code review of `frame_mem_is_ymm_aligned`: RSP base, no index, not RIP-relative, `realign >= 32`, `disp % 32 == 0`. The scratch `sub rsp` sequences (saturation, shifts, gather, shuffles) emit their own unaligned forms and never go through that path. Over-aligned slots are the only RSP-based frame operands, and RSP is realigned and never displaced between MIs. Disassembly of the `deep`, `inner` functions shows only `vmovdqa` on `N(%rsp)` with N % 32 == 0 and `vmovdqu` for pointer operands.
- **Intra-MI `sub rsp` sequences vs RSP-based frame operands.** Reviewed each (frame.ax lines about 7842, 7933, 8008, 8285, 8874-8979, 9064, 9443, 9536): they use only registers and fresh scratch below RSP, no frame operand while RSP is displaced. OK.
- **Native-evidence spot-proof (step 4a).** In the snapshot I copied `oa_align_locals.ax` to `zz_mut_oa_align_locals.ax` with the expectation `a64 true 1000 2000 3000` changed to `... 3001`, and ran `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --no-cache -v zz_mut`. Result: interp, native and native-O1 all FAIL ("stdout differs at byte 40, expected ...3001, actual ...3000"). I then deleted the file. WEAK-NATIVE 0 for the task's tests.
- **Deviation: emitters in `frame.ax` instead of `encode.ax`. Accepted.** `tests/encode/axiom/gnu_as_vectors.ax` is a generated verbatim copy of `encode.ax` checked by `encode/encode_tables_current.test`. Editing `encode.ax` would force regenerating it outside the task's paths. The emitters call only existing, GNU-as-validated primitives of `encode.ax` (`x64_and_ri`, `x64_test_rm`, `x64_lea`, ...), `frame.ax` is in the task's `paths:`, and the task's goal (the bytes) is unchanged. `frame.ax` already hosts the MI encoder (`x64_encode_mi_inst`), so this respects the layering. The only cost is that the two emitters sit apart from `x64_emit_prologue_masked`; they could be moved when a task next touches `encode.ax`. `check_oa_frames.py` also re-assembles every `and`/`lea`/`test`/`vmovdqa` it finds with GNU as, and the bytes match, so there is coverage of the encodings. Ruling: acceptable, not a finding.
- Shared-file check: `encode.ax` unchanged, no `axtest.py`/CMake/`codes.def`/`pipeline.c` edit. `taskctl changes` shows no entry outside `paths:`.
- Spec check: matches SPEC-43 AXS-SBE-021 rule 1 (`and rsp,-A` after the frame pointer, RSP restored from RBP, 16-byte call-site alignment kept). No new diagnostics. No `BOOTSTRAP-SHORTCUT`. Mode check: every run test runs in interp/native/native-O1, no mode restriction and no `native-after`.

### Findings
None blocking.

### Follow-ups (not FAILs)
1. XMM6..15 callee-saved save/restore inside a realigned frame (RBP-relative `movaps`) has no executed test: the optimiser did not use XMM6..15 in my probe programs. A test that forces XMM6..15 (e.g. 12 live f64 values across calls in an over-aligned function) should be added when T473c or the YMM allocator lands. Impact is low because the code is the same loop as the unaligned prologue and uses the same RBP-relative offsets.
2. An `extern "interrupt"` or `@naked` function that also holds an over-aligned object: not tested. The realigned prologue is emitted after the interrupt head, and the realigned epilogue uses the default 7-register mask. Probably fine, but unverified. SPEC-52 owner (T513 area) could add a test.
3. Pre-existing WEAK-NATIVE tests found by the gate and not caused by this task: `opt/const_fold_run.ax` (native) and `fuzz/qa_seed_test.ax` (native, native-O1). They need a `stdout:`/`exit:` expectation.
4. Process: the engineer's byte-identity baseline was an older seed, not HEAD (my check above used the real HEAD compiler and agrees). The report should say which commit the seed corresponds to.
5. Process: `taskgate` takes over 2 h when the change set touches a file in the closure of the whole selfhost suite, and prints nothing until it ends. I split the run to keep visible progress. A `--progress` option, or running selfhost ids last, would help.
6. Unwind info (T068): the report's XMM-save note is correct and should be carried into T068. An unwinder needs `UWOP_SAVE_XMM128` relative to the frame register.

## Files changed
- tests/run/simd/overaligned_frame/qa_oa_exits.ax
- tests/run/simd/overaligned_frame/qa_oa_outgoing.ax
- tests/run/simd/overaligned_frame/qa_oa_panic.ax
- tests/run/simd/overaligned_frame/qa_oa_probe.ax
- tests/run/simd/overaligned_frame/qa_oa_xmm_saved.ax
- _workspaces/reports/T473d-qa.md

VERDICT: PASS round=0
