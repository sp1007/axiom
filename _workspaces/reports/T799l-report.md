# T799l - Local variables live in registers at -O1

Scalar slots whose address does not escape get a virtual register at -O1/-O2, so the register allocator sees them. All checks for wrong code pass.
Two acceptance points are **not met as worded**: the self-build uses about 13 % less CPU time, not 30 % or more; and the generator does not find a planted fault for every kind of fixed-register instruction (table below).
The complete `non-selfhost` run on the final compiler is left to sweep 17, as the coordinator decided. It ran once, on the build before the last fix.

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

## What changed
- **isel.ax**: `isel_opt_promote_slots`. A slot is promoted when nothing lets its address escape and every address computed for it belongs to one counted whole load or store. Slot 0 (the return place) stays in memory. The new registers are appended to `LirBody.vregs` through the view, because frame lowering gets the same body. `X64MIBody.slot_vreg` names the promoted slots; only those get no frame space.
- **frame.ax**: one read table and one flags table for allocator and peephole; the second, inlined copy in the allocator is gone. Partial register writes (1/2-byte MOV, SETCC, 1/2-byte ATOMIC_RMW_LOOP) read the old register. Missing reads added: RAX of FPREM, XMM1 of VEC_REDUCE and VEC_BITMASK above 16 lanes. `x64_mi_flags_effect` corrected.
- `-O0` is unchanged. With `--panic unwind` nothing is promoted (`is_opt` is false there). I found no debug information that names a slot.
- **isel_peephole_mi.mi** (golden): `--emit=mi` prints the code before register allocation, so a promoted variable shows as a virtual register `frame#N`. In the real -O2 binary of that program the variables are in r8-r11, not in spill slots, and the frame shrinks from 0x120 to 0x40 bytes.

## Checks
| Check | Result | Compiler | Log |
|---|---|---|---|
| Build | FIXED-POINT (O1) OK, STAGE0-GUARD OK | final, d34553287acf990f | `build.log` |
| Task gate (snapshot on 2cfa0d6f) | exit 0: 261 PASS, 0 FAIL, 12 SKIP | final | `gate2.txt` |
| 631 tests around the last fix, -j 2 | 1441 PASS, 0 FAIL, 12 SKIP (variants counted) | final | `last.log` |
| Random programs, seeds 30001..32100 | 2100 programs, 0 differences | final | `fuzz4.log` |
| Random programs, earlier generators, seeds 1001..2100 and 20001..22100 | 3200 programs, 0 differences | before the last fix | `fuzz1.log`, `fuzz3.log` |
| Opcode table against the real instructions | 8037 forms, 85 opcodes OK; 24 planted table faults, 0 missed | test: final; planted faults: earlier build | `plant_table.log` |
| Complete non-selfhost run | 9646 PASS, 2 FAIL, 33 SKIP, 7 XFAIL | before the last fix, 7131fa79f3dd755c | `ns1.log` |
| memgate, full corpus | PASS (small corpus also in the final gate) | before the last fix | `memgate_full.txt` |
| Linux x86-64 in WSL, -O1 | 11 of 14 slot_to_register programs match; the target refuses the other 3 (`@link`, `--panic unwind`, thread_local) | before the last fix | - |

- The two failures of the complete run: `build/stage1_bundle/reduced_compiler.test` is in the baseline (T796); `conformance/p15/e15_8_regalloc_isel/e15_8_conformance.test` was new and mine. Every unused slot of an optimised body lost its frame space; now only promoted slots do, and the test passes.
- The 631 tests (`last_all.txt`): `conformance/p15/e15_8_regalloc_isel`, `run/slot_to_register`, `run/tls_clobber`, `mc`, `obj`, `lir`, and every non-selfhost id with unwind, panic, frame, stack, hardened or agg_arg_copies in its name. No test id names debug information.
- ASSERT, COMPILER_BARRIER and INLINE_ASM cannot be encoded alone, so the opcode test does not cover them.
- HEAD has moved since the final snapshot (compiler/mir/builder.ax, compiler/traits/solver.ax). The gate on the new HEAD is still to be run.

## Speed and size
Self-build, user CPU time, alternating pairs, HEAD (dae24f503ee138b3) against the final compiler, same source. Other agents were compiling all the time, so the absolute times vary a lot.

| Series | HEAD min / median | new min / median | new / HEAD per pair |
|---|---|---|---|
| `timing4_busy.log` | 172.6 / 197.5 s | 145.6 / 172.1 s | 0.86 0.87 0.85 0.93 0.84 |
| `timing4.log` | 143.3 / 155.0 s | 125.3 / 146.0 s | 1.04 0.85 0.79 0.87 0.93 |

- Median of the 10 pairs: 0.87. **The goal of at least 30 % less is not met.** The 196 s against 108 s of T799j were single runs under changing load, as its report says.
- Compiler size: 13191168 -> 11019264 bytes (16 % smaller). Peak memory 983 -> 978 MB.
- Largest function: 1503 blocks, 2261 slots, 11763 LIR registers. Its own build time was not measured separately.

`tools/bench/vs_c`, -O1, ns per round, single runs on the busy machine, build before the last fix:

| Program | HEAD | new | less time |
|---|---|---|---|
| array_sum | 10156.2 | 6054.7 | 40 % |
| bounds_gather | 10937.5 | 7812.5 | 29 % |
| bytes_clear | 21093.8 | 15625.0 | 26 % |
| closure_call | 14062.5 | 8593.8 | 39 % |
| div_shift | 296.9 | 144.5 | 51 % |
| enum_match | 195.3 | 89.8 | 54 % |
| fib_calls | 1302083.3 | 1041666.7 | 20 % |
| float_loop | 293.0 | 276.7 | 6 % |
| generic_fn | 18750.0 | 17968.8 | 4 % |
| hash_map | 552083.3 | 447916.7 | 19 % |
| iter_chain | 34375.0 | 26562.5 | 23 % |
| matrix | 937500.0 | 878906.2 | 6 % |
| slice_sum | 8203.1 | 6640.6 | 19 % |
| sort_insert | 17187.5 | 14843.8 | 14 % |
| string_build | 57291.7 | 46875.0 | 18 % |
| struct_pass | 18.8 | 14.8 | 21 % |
| vec_push_index | 46875.0 | 48437.5 | -3 % |

## Planted faults
One bit of one mask is wrong at a time, in a private copy of the compiler that prefers the registers the instructions use. FOUND = a generated program gives a wrong result. No code change = 60 to 80 programs (12 for vectors) compile to the same bytes. Logs: `faults7.log`, `faults8.log`; earlier runs `faults2.log` to `faults6.log`.

| Instruction | Result |
|---|---|
| TLS_ADDR | FOUND: RCX, RAX |
| CALL | FOUND: RDX, R8, R9, R10, R11, with the allocator's separate `crosses_call` check switched off as well. RCX: no code change. With only one of the two protections off, no difference was found |
| SHL (count in RCX) | FOUND (seeds 13 and 306) |
| ATOMIC_RMW_LOOP | FOUND: R8. RAX: code differs, result the same |
| UDIV128 | FOUND: R9. RCX, RDX, R8, R10, R11: no code change |
| U128TOF | FOUND: R8, R9. RCX: no code change |
| f16 -> f32 | FOUND: R8, R9. RCX: no code change |
| f32 -> f16, f64 -> f16 | FOUND: RDX, R8, R9. RCX: no code change |
| IDIV | Single bits not found: RAX no code change, RDX code differs, result the same. FOUND only when the whole entry is dropped (reads and writes, `faults5.log`) |
| MUL, F2I128 | RDX: code differs, result the same. F2I128 RCX: no code change |
| SETCC | Code differs, result the same |
| DIV, IMUL1, SAR, SHR, CMOVCC, CMPXCHG, XADD, XCHG, FPREM, VEC_BINOP, VEC_REDUCE | No code change |

- Why the last four rows are not found: in the selector the moves next to these instructions read or write the same registers, so the allocator avoids them anyway; and RAX is never handed out. I read this for the i128 and division code and for a sample of the differing programs, not for every site.
- These masks are therefore covered by the opcode test, not by the generator.
- The study also showed gaps in the generator, now closed: stored thread-local values were never printed, `f16` conversions always came in pairs that hid each other's fault, and there was no `u128` division and no subnormal `f16`.

## Finding for the board
**One `static` item makes `check` quadratic in the size of the program** (HEAD too; not fixed here, `compiler/own/unsafe.ax` is outside this task).
- Program: `_workspaces/artifacts/T799l/static_mut_endless.ax` (4000 small functions, one unused `static`). Command, in that folder: `./axiomc_HEAD.exe check static_mut_endless.ax --std-root std`. Two runs on the busy machine: 25.1 s and 22.2 s; without the `static` line 4.1 s and 4.0 s.
- Correction: I first described this as "a function deep in the call graph reads a `static mut`". That was wrong. Any `static` item does it, also an unused immutable one; reading it or its place in the call graph does not matter. "Without end" was also not shown: I stopped the full bundle after 330 s CPU.
- Place, from reading the source: `conc_find_static_item` (own/unsafe.ax:1459) returns at once when `static_count == 0`; with one static it walks the list of all items for every path it is asked about. Likely fix: keep the statics in their own list. `gen_find_static_item` (line 5580) has the same loop. Not confirmed by a changed compiler.

STATUS: COMPLETE round=0
