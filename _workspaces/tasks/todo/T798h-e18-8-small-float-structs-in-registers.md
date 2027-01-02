---
id: T798h
title: E18.8 — A small struct of floats lives in registers, not in memory
phase: P18-compiler-architecture-2-0
owner: axiom-backend
reviewer: axiom-qa
model: opus
gate_model: opus
depends: [T798b, T798c]
priority: 17
status: todo
attempts: 0
paths: [compiler/opt, compiler/lir, compiler/target/x64, compiler/abi, compiler/driver/stages, tests/run/small_structs, tools/bench/vs_c]
locks: [tools/reachcheck.allow, compiler/driver/opts.ax, compiler/driver/pipeline.ax, tests/opt2/opt2_sroa_inline_probe.ax.in, tests/conformance/p15/e15_4_inline_specialize_devirt/e15_4_inline_specialize_devirt_probe.ax.in, tests/selfhost/driver/gen_driver_tests.py, tests/selfhost/bundle_common.py, tests/selfhost/backend/gen_backend_tests.py, tests/selfhost/interp_opt/gen_interp_opt_tests.py, tests/selfhost/opt/gen_opt_tests.py, tests/conformance/p15/e15_4_inline_specialize_devirt/e15_4_inline_specialize_devirt_oracle.py, tests/conformance/p15/e15_6_lto_pgo_gc/e15_6_lto_pgo_gc_oracle.py, tests/opt/inline_target_features/opt_inline_tf_oracle.py, tests/opt2/opt2_sroa_inline_oracle.py, tests/run/opt_ipa_devirt/opt_ipa_devirt_oracle.py, tests/run/opt_lto/opt_lto_oracle.py, tests/run/opt_pgo_gc/opt_pgo_gc_oracle.py]
spec: [spec/decisions/ADR-0072-o2-optimizer-pipeline-and-p15-connection.md, spec/SPEC-73-inlining-specialization-devirt.md, spec/SPEC-77-regalloc-machine-opt.md, _workspaces/reports/ui-speed/README.md]
covers: [REQ-OPT-292]
started: 2027-01-02 17:12:46
unblocks: 2
---
# T798h — E18.8 — A small struct of floats lives in registers, not in memory

## Goal
T798b made the inliner take functions with several branches; the second half of its scope is open. `Color` (three `f32`) is still copied field by field through stack slots, passed and returned through memory, and the address of a pixel is computed again for each field.
Measured on Windows at `-O2`: blur 9.0 times and glass 9.5 times gcc `-O2` (`tools/bench/vs_c`), blur 320 ms and glass6 84 ms in `glass_timed.ax` (and on Linux vs clang `-O2 -ffp-contract=off`: blur 16.0x, glass 8.5x).

Under **ADR-0072** (Wave 1a), this task is also the first Phase 15 pass connection: it connects `compiler/opt/sroa/mod.ax` into `axiomc build -O2` (decoupled from optional `escape`/`memopt` imports so self-build memory stays within the `900 MB` `T799w` cap).

## Scope
- Connect `compiler/opt/sroa/mod.ax` into the `-O2` MIR pipeline (`ADR-0072` D1–D4), decoupling its optional `*const EscapeInfo` dependency on `compiler/opt/escape` until Wave 5 (`T798o`) so it does not pull in `escape`/`memopt`/`alias`; retire duplicate `o2_fuse_agg_copy` / `o2_fold_ref_deref` helpers in `compiler/opt/mod.ax` where superseded by `sroa`; remove `compiler/opt/sroa/mod.ax` from `tools/reachcheck.allow`.
- Prove `sroa` runs and transforms code in a real `axiomc build -O2` invocation via a remark or counter (`--opt-remarks` / `--emit=opt-stats`).
- Pass and return structs of up to 16 bytes of floats in xmm registers between Axiom functions; `extern "C"` and function pointers that cross it keep their ABI.
- Float constants in a loop come from `.rdata` or a register that lives through the loop (today `mov eax, imm; movd`).
- One computation of the element address for all fields of an element. Connecting the vectoriser is `T798n` (`ADR-0072`).

## Acceptance
- [ ] Real `axiomc build -O2` remark/counter proves `sroa` executed and split aggregates on `tests/run/small_structs` and `glass_timed.ax`; `python tools/reachcheck.py` exits 0 with `compiler/opt/sroa/mod.ax` removed from `tools/reachcheck.allow`.
- [ ] Blur and glass at `-O2` at most half of today's time, numbers before and after for all pairs, none slower by more than 5 %. If not reached, the report names what is left, with numbers.
- [ ] `tests/run/small_structs`: 1 to 5 floats, mixed with integers, nested, as `mut_view`, across unwinding, recursion, function pointers and closures, in interp, `-O0`, `-O1`, `-O2`.
- [ ] `fuzz_native.py` with 2,000 programs (`--interp` vs `-O0`/`-O1`/`-O2`), no difference. The check sum of `glass_timed.ax` stays 757702231.
- [ ] `FIXED-POINT (O1) OK`, self-build peak memory within `T799w` (`<= 900 MB`) and `T799v` scaling (`<= 5.00`), `axiomc` binary size reported; groups `encode/`, `abi/`, `ffi/`, `opt/`, `opt2/`, `selfhost/opt`, `selfhost/interp_opt`, `selfhost/lir`; report `_workspaces/reports/T798h-report.md` with exact `## Files changed`.

## Out of scope
- `docs/`, `bootstrap/axiom0/`.

## Log
- 2027-01-02 created by the review of T798a, T798b and T599b
- 2027-01-02 updated by T798c (ADR-0072 Wave 1a): owns `compiler/opt/sroa/mod.ax` connection & reachcheck removal
- 2027-01-02 16:20:36 started (attempt 1) T798h-impl
- 2027-01-02 16:36:53 requeue: 429 quota exhausted (resets ~2h05m) (infrastructure failure: attempt refunded)
- 2027-01-02 16:39:39 started (attempt 1) T798h-impl
- 2027-01-02 16:44:31 block: needs paths/locks for tests/opt2/opt2_sroa_inline_probe.ax.in, tests/conformance/p15/e15_4_inline_specialize_devirt/e15_4_inline_specialize_devirt_probe.ax.in, compiler/driver/opts.ax, compiler/driver/pipeline.ax
- 2027-01-02 16:45:36 unblocked (cycle 1) added locks for compiler/driver/opts.ax, compiler/driver/pipeline.ax, and two sroa probe tests
- 2027-01-02 16:47:31 started (attempt 1) T798h-impl
- 2027-01-02 17:09:43 block: needs locks for selfhost bundle generators listing compiler.opt submodules (sroa)
- 2027-01-02 17:11:48 unblocked (cycle 2) --note added locks for 5 selfhost bundle generators and 7 opt oracle scripts listing compiler.opt.sroa
- 2027-01-02 17:12:46 started (attempt 1) T798h-impl
- 2027-01-02 20:06:28 requeue: 429 quota exhausted (resets ~3h36m) (infrastructure failure: attempt refunded)
- 2027-01-02 partly done: opt, abi, isel written, no stage-3 build and no speed numbers yet. The work is in `_workspaces/parked/local-0102/T798h.patch` (base `944750f6`) with its report: start with `git apply` of it, then read it critically and go on
