# T799l - Local variables live in registers at -O1

State at the quota pause, 2026-12-25 about 15:00. Nothing below is accepted yet: the new compiler has not been built once.

## Files changed
- _workspaces/reports/T799l-report.md
- compiler/target/x64/frame.ax
- compiler/target/x64/isel.ax
- tests/run/tls_clobber/opcode_semantics.ax.in
- tests/run/tls_clobber/opcode_semantics.py
- tests/run/tls_clobber/opcode_semantics.test
- tests/run/tls_clobber/opcode_table.py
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

## Open problem
- The snapshot build (`artifacts/T799l/build.log`) chose the full chain instead of a cached seed (reason not looked at). axiom0 then failed on the reduced stage-1 bundle: `internal compiler error: TypeInterner: invalid id 0` (interner.c:114). Cause unknown: either the stub list or a construct in my changes. The build fell back to the complete bundle by itself and was still running at the pause; it holds BUILD-LOCK (mine) and `T799l/build.sh` in the scratchpad removes the lock when it ends.

## Next steps
1. Read build.log. If the complete bundle fails too, bisect my frame.ax/isel.ax changes against axiom0; if it passes, find why only the reduced bundle fails (compare with HEAD without my changes). `tests/perf/memory/stage1_stubs.txt` is not in this task's paths.
2. With the new compiler: `pin.py` must leave the pinned stdout unchanged, `opcode_semantics.test`, then the fuzzer with 2000+ seeds (record them).
3. Planted-fault run for the generator: private copy whose clobber masks depend on one constant that is patched in the exe, so one build serves all faults.
4. FIXED-POINT (O1), STAGE0-GUARD, memgate, largest function (time, blocks, registers), `tools/bench/vs_c` before/after, alternating self-build CPU times (30 % lower wanted).
5. Refresh the snapshot, task gate, then the complete non-selfhost run once.

STATUS: IN PROGRESS round=0
