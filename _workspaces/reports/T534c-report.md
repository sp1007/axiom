# T534c — E13.1 — A `@naked` body keeps its control flow

## Summary
`@naked pub unsafe fn spin() -> never { loop {} }` no longer compiles to zero bytes. It emits
exactly one self-jump (`e9 fb ff ff ff`) at `-O0` and `-O1`, COFF and ELF, and execution cannot
fall into the next function. Every other divergent or empty-epilogue naked body is either emitted
with its control flow or refused with `AX_TYPE_INVALID_NAKED_FN` and a message that says what to
write instead. No instruction is dropped silently.

## What changed
- `compiler/target/x64/frame.ax`
  - `x64_naked_mi_is_emitted`: the whitelist of machine instructions a naked body may emit —
    inline asm, `jmp`/`jcc`, `call`, assert, `ret`, fences, `pause`, compiler barrier, `endbr64`.
    Everything else is frame bookkeeping for a compiler temporary and would address
    `[rbp-...]` through the caller's RBP; the driver validation below guarantees no source
    meaning lives in such an instruction.
  - `x64_naked_reachable_bbs`: only reachable basic blocks are emitted, so the unreachable
    return block after `loop {}` carries no trailing `ret`, while a body that can fall off its
    end reaches its return block and emits the `ret`. A naked jump to the next block is a
    fallthrough, so `loop {}` is one self-jump, not a jump to a jump.
  - A naked `call` reserves the 32-byte shadow space and restores 16-byte alignment
    (`sub rsp, 40` / `add rsp, 40`) around the call, in both the MC and object encoders;
    argument registers are the author's (zero-argument calls only).
  - A naked `ret` is emitted as a bare `c3` (empty `()` body, bare `return;`, fall off the end
    after a `break`); there is no epilogue to tear down.
- `compiler/driver/stages/objemit.ax`
  - The naked early-return is gone; `pipe_validate_naked_bodies` walks every `@naked` item
    before emission and refuses, with `AX_TYPE_INVALID_NAKED_FN` plus the replacement to write,
    any body whose meaning would need a frame: `while true {}` (write `loop {}`), `if`/`else`
    around `asm`, a call with arguments, `panic`/`unreachable`, `asm` operands, an `asm`-only
    `-> never` body, a `-> never` call as a statement, an empty `-> never` body, a
    returned/break value, an assignment, a tail value, `let`/`for`.
  - Tail propagation respects `has_semi`: a statement call `g();` is not the function tail, so
    `call_never_stmt_in_never` is classified correctly.
- `tests/encode/naked_body/` (new): `naked_body_oracle.py` checks, with GNU `objdump` as the
  independent reader, the exact emitted bytes of every emittable naked body at `-O0`/`-O1`,
  COFF (`--target x86_64-windows`) and ELF (`--target x86_64-linux`); divergent
  `extern "interrupt"` bodies are non-empty, keep their jump and end in `iretq`; every
  unemittable body is refused with the diagnostic above; a naked loop that leaves through `asm`
  runs natively at `-O0`/`-O1` with exact stdout/exit code (the interpreter refuses `asm`);
  naked bodies without `asm` agree between interpreter and native `-O0`/`-O1`, with a counter
  proving the call really ran. The oracle fails at HEAD (`nb_loop`).
- `_workspaces/baseline-failures.txt`: the two `regression:naked-loop-zero-bytes` lines
  (`link/freestanding/freestanding_image.test`,
  `conformance/p13/e13_3_freestanding_runtime/freestanding_pe_audit.test`) are removed.

## Evidence (Linux x86-64, this machine)
- Build: `build_locked.py --need-gb 0.5 -- python3 tools/build_axiomc.py --stage 3 --out
  build-T534c` with `AXIOM_AVAILABLE_RAM_MB=1200` — seed→A 80.25s, stage2 78.02s, stage3
  79.32s, peaks ≈877 MB, `FIXED-POINT (O1) OK`
  sha256 `3f86d7b2e00bfe5b6faab8b779f3bca3b22d332a950f0620a91b112178a9610e` (7,941,368 bytes).
- `encode/naked_body/naked_body.test`: PASS (exact bytes, COFF+ELF, `-O0`/`-O1`, refusals,
  native/interp agreement).
- The two baseline tests are `windows-only` on Linux (their oracles parse and execute PE), so
  they SKIP here; cross-check on Linux: building
  `tests/link/freestanding/fixtures/fs_hw.ax` with `--target x86_64-windows --emit=obj` gives
  `halt_forever: e9 fb ff ff ff  jmp halt_forever` — no push/rbp/rsp/ret, exactly what
  `freestanding_image_oracle.py` asserts. The Windows execution legs are unchanged
  (`_start` returns 0); final proof is the Windows CI job after push.
- Targeted: `axtest.py --exclude-requires axiom0-internal encode/ link/freestanding/` —
  TOTAL 38 PASS 29 FAIL 0 SKIP 9 (`encode/encode.test` is `requires: axiom0-internal`, excluded
  by the gate the same way). Smoke: TOTAL 60 PASS 55 FAIL 0 SKIP 5. `archcheck.py`: 296 files,
  0 violations. `harness_check.py`: HARNESS OK.

## Follow-ups (outside `paths`, not fixed here)
- `pub fn f() -> never { unsafe { g(); } }` with `g() -> never` still fails with
  `AX_VERIFY_UNINIT_USE: return place _0 is uninitialized` (reproduced on this build). The
  statement form of a divergent call in an ordinary `-> never` body needs a verifier/MIR fix
  outside this task's paths.
- The task's side finding (`@entry` tail `unsafe { spin() }` with `spin() -> never` giving
  `AX_VERIFY_CALL_SIGNATURE`) no longer reproduces on this build: it compiles and `spin` is the
  self-jump above.

## Files changed
- compiler/target/x64/frame.ax
- compiler/driver/stages/objemit.ax
- tests/encode/naked_body/naked_body.test
- tests/encode/naked_body/naked_body_oracle.py
- tests/encode/naked_body/bodies.ax.in
- tests/encode/naked_body/run_leave.ax.in
- tests/encode/naked_body/run_agree.ax.in
- _workspaces/baseline-failures.txt
- _workspaces/reports/T534c-report.md

STATUS: COMPLETE round=0
