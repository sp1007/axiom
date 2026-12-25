# T799l - Local variables live in registers at -O1

See State below.

## Files changed
- _workspaces/reports/T799l-report.md
- compiler/target/x64/frame.ax
- compiler/target/x64/isel.ax
- tests/run/tls_clobber/opcode_semantics.ax.in
- tests/run/tls_clobber/opcode_semantics.py
- tests/run/tls_clobber/opcode_semantics.test
- tests/run/tls_clobber/opcode_table.py
- tests/mc/isel_peephole/isel_peephole_mi.mi
- tools/bench/vs_c/fuzz_native.py
- tests/run/slot_to_register/address_taken.ax
- tests/run/slot_to_register/async_frame.ax
- tests/run/slot_to_register/callbacks.ax
- tests/run/slot_to_register/catch_unwind.ax
- tests/run/slot_to_register/drop_flags.ax
- tests/run/slot_to_register/fixed_registers.ax
- tests/run/slot_to_register/fn_after_catch.ax
- tests/run/slot_to_register/inline_asm.ax
- tests/run/slot_to_register/live_across_calls.ax
- tests/run/slot_to_register/narrow_widths.ax
- tests/run/slot_to_register/panic_exit.ax
- tests/run/slot_to_register/simd_neighbours.ax
- tests/run/slot_to_register/uninit_paths.ax
- tests/run/slot_to_register/wide_and_float.ax

## Done
- **Opcode table** (frame.ax): one read table (`mi_inst_phys_read_mask`) for allocator and peephole; the inlined second copy in the allocator is gone; 1/2-byte MOV, SETCC and 1/2-byte ATOMIC_RMW_LOOP read the old register (SETCC only when the next instruction does not mask it to 8 bits; the selector always masks); `x64_mi_flags_effect` corrected and the only EFLAGS record.
- **Semantic test** `tests/run/tls_clobber/opcode_semantics.*`: 8037 forms, 85 opcodes, OK with a cached (HEAD) compiler. It found missing reads: RAX of FPREM (`fnstsw ax` keeps the upper bits), XMM1 of VEC_REDUCE and VEC_BITMASK above 16 lanes; fixed in the table. ASSERT, COMPILER_BARRIER and INLINE_ASM cannot be encoded alone and are not covered.
  Planted faults: `_workspaces/artifacts/T799l/plant_table.py`, log `plant_table.log`: every planted table fault found, 0 missed.
- **Promotion** ported to isel.ax (review: `addr_cnt == loads + stores` plus the escape flags; slot 0 stays in memory; `LirBody.vregs` is extended through the view because frame lowering gets the same body). frame.ax: an unused slot of any size gets no frame space in `is_opt` bodies. `--panic unwind` has `is_opt` false, so nothing is promoted there. No debug info names a slot (no user of slot offsets outside frame lowering found).
- **tests/run/slot_to_register**: 14 programs. stdout pinned where interpreter, -O0 and -O1 of the HEAD compiler `axiomc2_O1_6f77cd209796949a.exe` agree (all 14 did). NOT yet run with the new compiler. Generator `artifacts/T799l/mk_tests.py`, pinning `pin.py <axiomc> <std>`.
- **fuzz_native.py** extended (TLS, calls, divisions, shifts, block copies, atomics, i128/f16/float remainder, vectors in every fifth seed, integer minus). 38 programs with the HEAD compiler, 0 differences (18 of them before vectors were limited to every fifth seed). About 5 s per program on the busy machine.

## State 18:56 (quota pause)
- axiom0 crash: one expression in `mi_setcc_upper_bits_dropped`; rewritten with typed locals. Stub-list hit #02045 (`x64_mi_flags_effect`): the scans now call the private `mi_flags_effect`.
- Build: FIXED-POINT (O1) OK, STAGE0-GUARD OK (`build_final1.log`). memgate full PASS (`memgate_full.txt`). Size 13206016 -> 10976256 bytes.
- Task gate with the final sources: exit 0, TOTAL 273 PASS 261 FAIL 0 SKIP 12 (`gate.txt`).
- Linux x86-64 (WSL, -O1): 11 of 14 slot_to_register programs build and match the pinned stdout; callbacks (`@link`), catch_unwind (`--panic unwind`), fixed_registers (thread_local) are refused by that target.
- Fuzz seeds 1001..2100, older generator: 0 differences. Generator changed after that: thread-local and atomic values are now printed (stored values were not observed before: planted fault TLS_ADDR/RCX gave wrong code unnoticed), and values that live across one instruction only. Final run: seeds 20001..22100, `fuzz3.log`.
- Planted faults, one mask bit at a time, two register preference orders: `faults.py`, `faults2.log`, `faults3.log`, `faults4_oldgen.log`, `faults5.log` (final generator, running).
- Complete non-selfhost run: running, `ns.err`, `ns.log` (4649 ids).
- Self-build CPU: `timing2.log` min head/new 115.2/117.3 s, median 150.0/129.7 s; machine too busy. To be repeated under BUILD-LOCK when my own runs are over.
- Largest function: 1503 blocks, 2261 slots, 11763 LIR registers. vs_c before/after: `vsc_head.txt`, `vsc_new.txt`.
- Golden `isel_peephole_mi.mi`: `inspect --emit=mi` prints the machine code before register allocation, so a promoted variable shows as a virtual register `frame#N`; in the real -O2 binary of that program they are in r8-r11 and the frame shrinks from 0x120 to 0x40 bytes.

## Planted faults so far (final generator, 60 seeds, reversed register preference, `faults5.log`)
- FOUND: TLS_ADDR w RCX, TLS_ADDR w RAX, SHL r RCX, RMW_LOOP w R8 (U128TOF R8/R9 with the older generator).
- LATENT (no program compiles differently): CALL RCX/RDX/R8/R9/R10, IDIV w RAX, DIV, IMUL1, SAR, SHR, CMOVCC, CMPXCHG, XADD, XCHG.
- MISSED (code differs, output equal): MUL w RDX (seed 39 read: nothing new is written to rdx), CALL w R11 (one diff read partly), IDIV w RDX (one diff read: value not live across the idiv), SETCC w dest, RMW_LOOP w RAX (not read yet).
- Acceptance point "finds a planted fault for each kind" is therefore NOT met as worded. Working explanation, not proven for each site: the moves before and after most of these instructions name the same registers, `crosses_call` protects calls, RAX is never handed out.
- Seen on the way: a function deep in the call graph that reads a `static mut` makes the compiler run without end, the HEAD compiler too; needs its own task.

## Running in the background (may finish during the pause)
`faults5.log` (rest of the faults), `fuzz3.log` (seeds 20001..22100, prints at the end only), `ns.err`/`ns.log` (non-selfhost, 5 of 4649 ids at 18:53, longest first; runs in build-snap-T799l: do not refresh that snapshot before it ends).

## Next steps
1. Read the diffs of SETCC and RMW_LOOP w RAX: `python _workspaces/artifacts/T799l/show2.py <opcode> <wmask> <rmask> <faults_dir> <seeds>` (35 1 0; 21 0xffff 0); output of the last call in the task output b4nsesnkl.
2. Finish faults5, record each fault; keep the acceptance point open in the report if it stays unmet.
3. fuzz3 must end with 0 differences; non-selfhost run must have no new failure.
4. Self-build CPU under BUILD-LOCK with none of my jobs running, 3+ alternating pairs, min and median: `timing.py` (scratchpad `T799l/`), `axiomc_HEAD.exe` against `axiomc_B.exe`. The 30 % goal is NOT shown so far.
5. `fuzz_native.py` changed after the gated snapshot (compiler sources did not): refresh the snapshot and rerun the gate after the non-selfhost run. Remove `__pycache__` in tools/bench/vs_c and tests/run/tls_clobber.

STATUS: IN PROGRESS round=0
