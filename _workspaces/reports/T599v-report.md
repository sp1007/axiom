# T599v — E14.6 — The code after a call of a `-> never` function is a trap

## What was done

- New MI opcode `X64_MI_UD2 = 76` (plus `AX_` alias and opcode name) in
  `compiler/target/x64/encode.ax`, re-exported from `compiler/target/x64/mod.ax` and
  `compiler/target/x64/isel.ax`.
- `compiler/target/x64/isel.ax`: a reachable LIR block ending in `LIR_TERM_UNREACHABLE` now ends in
  `X64_MI_UD2` at both the raw (-O0) and optimising (-O1/-O2) isel paths. New
  `isel_reachable_bbs` computes the blocks control flow can enter (entry, terminator successors,
  unwind landing pads); a block no jump, call continuation or unwinder reaches (the return block
  after a `loop {}`, the code after a `-> never` call that the continuation jumps over) is left out
  entirely at both paths (`bb_skip` in the optimising path).
- `compiler/lir/builder.ax`: a call whose continuation is an empty `unreachable` block (a
  `-> never` callee) finishes its own block with the `unreachable` terminator instead of storing
  the result and jumping: the trap follows the call directly, with no result store, no jump and no
  epilogue before it.
- `compiler/target/x64/frame.ax`: `X64_MI_UD2` encodes as `ud2` (0F 0B) with no epilogue teardown;
  it is in the `@naked` emitted set, a naked block ending in it does not fall through to the next
  block (`x64_naked_reachable_bbs`), and the register/flags tables treat it as defining/using no
  register and killing flags and liveness, like `ret`.
- `tests/encode/naked_body/naked_body_oracle.py`: the two `nb_call_never_tail` /
  `nb_call_never_stmt` expectations now end in `ud2` instead of `ret`, because after a `-> never`
  call the continuation is `unreachable` and must trap rather than return. A body that is only
  `loop {}` is unchanged.
- New `tests/run/never_call/`: `abs` from the C library is declared `-> never` and returns; the
  oracle builds and runs it at -O0/-O1/-O2 (Linux links libc dynamically with `--pie -lc`, since a
  static Linux image cannot link `msvcrt`), requires death by illegal instruction (SIGILL /
  STATUS_ILLEGAL_INSTRUCTION) with no marker from the following function, and objdump-checks the
  COFF and ELF objects at -O0/-O1/-O2: `caller` contains `ud2` and no `ret`.

## Other targets

- WebAssembly already emits the `unreachable` instruction for this terminator
  (`compiler/target/wasm32/isel/mod.ax`, `WASM_OP_UNREACHABLE`), which traps.
- AArch64 has the `brk` encoder (`a64_enc_brk`) and RISC-V would use `ebreak`/`unimp`, but neither
  backend's isel lowers LIR terminators to machine code yet (they are plan/encoder level), so there
  is no fallthrough to fix there today; when their isel lands, a reachable `unreachable` block must
  end in that trap the same way. The LIR-level change (call block ends in `unreachable`) already
  gives them the right terminator.

## Verification (Linux, snapshot `build-snap-T599v`, `python3`, `-j 2`)

Round 0 ran with the session change in the snapshot only; round 1 below supersedes it.

- `python3 tools/build_axiomc.py --stage 3`: `FIXED-POINT (O1) OK`, sha256
  `e1b1cbcb5652f48a65558d298dabf5cd57e931d9a8f6b66b3a64ec92951dad26`, `axiomc` size 8,498,360
  bytes (baseline at HEAD `9d11eb6`: 8,494,176 bytes, +4,184).
- Targeted `encode/naked_body run/never_call --no-cache`: TOTAL 2 PASS 2 FAIL 0, WEAK-NATIVE 0.
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5 (windows-only).
- `encode/`: TOTAL 28 PASS 21 FAIL 2 SKIP 5. One FAIL is the verbatim-copy check
  `encode/encode_tables_current.test` (see Blocked); the other, `encode/encode.test`, cannot
  execute `build/tests/ct_encode_cdriver_encode` in this snapshot (missing C driver binary, not
  related to this change; not in `baseline-failures.txt`).
- `tools/archcheck.py`: 534 files, 0 violations.
- `python3 tools/axiom0_parse_check.py --root build-snap-T599v`: `AXIOM0-PARSE OK`.
- Not verified: Windows leg (CI decides; the naked oracle checks COFF bytes for both targets and
  the never_call oracle objdump-checks COFF, but running the Windows binary needs Windows),
  `STAGE0-GUARD`, groups `run/panic`, `run/generators`, `conformance/` (QA gate), and
  `axiom0 build` on the bundle.

## Round 1 (paths extended)

Architect extended `paths:` with `compiler/backend/session.ax`, `tests/encode/axiom` and
`_workspaces/baseline-failures.txt`. Applied in the main tree:

- `compiler/backend/session.ax`: adapter now translates `X64_MI_UD2` to the existing
  `OP_X64_UD2` ISA descriptor (two `use` lines + one branch next to `X64_MI_ENDBR64`); without
  it mverify rejected the new opcode (`AX_ICE_INTERNAL`, code 202).
- `tests/encode/axiom/gnu_as_vectors.ax`: regenerated with `python3 tools/gen_encode_tests.py`
  (embeds `compiler/target/x64/encode.ax` verbatim).
- `_workspaces/baseline-failures.txt`: the `encode/naked_body/naked_body.test`
  (`regression:never-trap   T599v`) line removed, as the test passes.

Verification round 1 (Linux, snapshot `build-snap-T599v` refreshed from the main tree,
`python3`, `-j 2`):

- `python3 tools/build_axiomc.py --stage 3`: `FIXED-POINT (O1) OK`, sha256
  `e1b1cbcb5652f48a65558d298dabf5cd57e931d9a8f6b66b3a64ec92951dad26`, `axiomc` 8,498,360 bytes
  (baseline at HEAD `9d11eb6`: 8,494,176 bytes, +4,184).
- Targeted `encode/naked_body run/never_call encode/encode_tables_current --no-cache`:
  TOTAL 3 PASS 3 FAIL 0, WEAK-NATIVE 0.
- Smoke: TOTAL 60 PASS 55 FAIL 0 SKIP 5 (windows-only).
- `tools/archcheck.py`: 534 files, 0 violations.
- `python3 tools/axiom0_parse_check.py --root build-snap-T599v`: `AXIOM0-PARSE OK`.
- Not verified: Windows leg (CI decides), `STAGE0-GUARD`, groups `encode/`, `run/panic`,
  `run/generators`, `conformance/` in full, and `axiom0 build` on the bundle (QA gate / CI).

## Files changed

- _workspaces/baseline-failures.txt
- compiler/backend/session.ax
- compiler/lir/builder.ax
- compiler/target/x64/encode.ax
- compiler/target/x64/frame.ax
- compiler/target/x64/isel.ax
- compiler/target/x64/mod.ax
- tests/encode/axiom/gnu_as_vectors.ax
- tests/encode/naked_body/naked_body_oracle.py
- tests/run/never_call/never_call.ax.in
- tests/run/never_call/never_call.test
- tests/run/never_call/never_call_oracle.py

STATUS: COMPLETE round=1
