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

## State 22:42 (snapshot on HEAD 2cfa0d6f)
- Final build: FIXED-POINT (O1) OK d34553287acf990f, 11019264 bytes (HEAD 13227008), STAGE0-GUARD OK (`build.log`). Task gate exit 0: TOTAL 273 PASS 261 FAIL 0 SKIP 12 (`gate2.txt`).
- First complete non-selfhost run (`ns1.log`, compiler 7131fa79f3dd755c): TOTAL 9688 PASS 9646 FAIL 2 SKIP 33 XFAIL 7. One failure is in the baseline (`build/stage1_bundle/reduced_compiler.test`, T796); the other was new and mine: `conformance/p15/e15_8_regalloc_isel/e15_8_conformance.test`, because every unused slot of an optimised body lost its frame space. Fixed: `X64MIBody.slot_vreg` names the promoted slots and only those get no space; the test passes. Second complete run with the final compiler is running (`ns.log`).
- Random programs: 2100 (seeds 20001..22100, compiler 7131fa79f3dd755c), 0 differences (`fuzz3.log`). The generator then got `f16` conversions apart (also subnormal), `u128` division and vector sums in leaf functions; final run with the final compiler: seeds 30001..32100, `fuzz4.log`, running.
- Planted faults: `faults5.log`, `faults6.log`; final run `faults7.log` (final compiler and generator, also with `crosses_call` switched off), waiting for BUILD-LOCK.
- Linux x86-64 (WSL, -O1): 11 of 14 slot_to_register programs build and match the pinned stdout; callbacks (`@link`), catch_unwind (`--panic unwind`) and fixed_registers (thread_local) are refused by that target.
- Self-build CPU: `timing2.log` min head/new 115.2/117.3 s, median 150.0/129.7 s, very noisy. To be repeated (`pairs.sh` in the scratchpad).
- Largest function: 1503 blocks, 2261 slots, 11763 LIR registers. vs_c before/after: `vsc_head.txt`, `vsc_new.txt`. memgate full PASS with compiler 7131fa79f3dd755c (`memgate_full.txt`); small corpus PASS in the last gate.
- Golden `isel_peephole_mi.mi`: `inspect --emit=mi` prints the machine code before register allocation, so a promoted variable shows as a virtual register `frame#N`. In the real -O2 binary of that program they are in r8-r11, not in spill slots, and the frame shrinks from 0x120 to 0x40 bytes.

## Finding for the board
**One `static` item makes `check` quadratic in the size of the program** (HEAD too; not fixed here, `compiler/own/unsafe.ax` is outside this task).
- Program: `_workspaces/artifacts/T799l/static_mut_endless.ax` (4000 small functions, one unused `static`). Command, in that folder: `./axiomc_HEAD.exe check static_mut_endless.ax --std-root std`. Two runs on the busy machine: 25.1 s and 22.2 s; without the `static` line 4.1 s and 4.0 s.
- Correction: I first described this as "a function deep in the call graph reads a `static mut`". That was wrong. Any `static` item does it, also an unused immutable one; reading it or its place in the call graph does not matter. "Without end" was also not shown: I stopped the full bundle after 330 s CPU.
- Place, from reading the source: `conc_find_static_item` (own/unsafe.ax:1459) returns at once when `static_count == 0`; with one static it walks the list of all items for every path it is asked about. Likely fix: keep the statics in their own list. `gen_find_static_item` (line 5580) has the same loop. Not confirmed by a changed compiler.

## Running since 22:42, state 23:50
Complete non-selfhost run (`ns.err`, 13 of 4651 ids, the longest tests come first), `fuzz4.log`, `faults7.log` (UDIV128 w R9 is FOUND now, unsigned division was missing in the generator). Then 5 alternating timing pairs start by themselves (`timing4.log`, user time only, no BUILD-LOCK; HEAD compiler `axiomc_HEAD2.exe` = cached seed dae24f503ee138b3).
Left after that: write the table of planted faults and the timing, remove `__pycache__`, final STATUS.

STATUS: IN PROGRESS round=0
