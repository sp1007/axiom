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

## State 17:55
- axiom0 crash was one expression in `mi_setcc_upper_bits_dropped` (a chain of `(unsafe { (*n).ops[..] }) == .. && ..`); rewritten with typed locals. The stub-list hit #02045 was `x64_mi_flags_effect`; the scans now call the private `mi_flags_effect`.
- Build: FIXED-POINT (O1) OK, STAGE0-GUARD OK (`build_final1.log`). memgate full PASS (`memgate_full.txt`). Size 13206016 -> 10976256.
- slot_to_register: all 14 agree with the pinned stdout. Fuzz seeds 1001..2100 with the first generator: 0 differences.
- Largest function: 1503 blocks, 2261 slots, 11763 LIR registers; most slots+registers 2338 + 12322.
- vs_c before/after: `vsc_head.txt`, `vsc_new.txt`. Self-build CPU: `timing1.log`, `timing2.log` (very noisy); paired runs in progress (`pair.py` in the scratchpad).
- Planted faults: `faults.py`, logs `faults2.log`, `faults3.log` (LATENT = same code for every program); second variant with reversed register preference in progress (`faults4.log`).
Next: gate, fuzz with the extended generator (leaf functions), non-selfhost run.

STATUS: IN PROGRESS round=0
