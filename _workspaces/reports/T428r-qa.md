# T428r QA report

## Round 0

Gate model: sonnet. Snapshot `build-snap-T428r` (HEAD 66b62cf4 + this task's change set).

### Checks performed
- `taskctl.py changes T428r`: stages report, `compiler/interp/{interp,mod,value}.ax`, the 4 new tests and
  `one_string_type_io_env.ax`. No REFUSED line, no BUNDLES FAILED.
- Build: `python tools/build_axiomc.py --out build` in the snapshot. Stage 1/2 were REUSED by input hash
  (`sources_sha256 69265168...`, and the sha256 of the three changed interp files equals the hashes recorded in
  `axiomc2.exe.inputs.json`), so the executable was built from exactly these sources. `axiomc2 == axiomc3 == axiomc2_O1 ==
  axiomc3_O1` (sha256 cfadb3bd6a6c4375...): fixed point holds. (A first QA invocation raced a second one on the shared
  compiler cache with a `PermissionError` on a `.tmp` manifest; the retry alone was clean. Environment issue, not the task.)
- Code review of the diff: `interp_find_alloc_by_host` (value.ax), fallbacks in `interp_validate_raw_ptr`,
  `interp_validate_ptr_arith`, `interp_check_int_to_ptr`.
- Taskgate (`_workspaces/T428r_qa_taskgate.log`): `TOTAL 160 PASS 158 FAIL 2`; archcheck clean; WEAK-NATIVE 0 in the task's
  tests; the only failures are my two adversarial tests below. Affected set: map `compiler/interp` -> run/basic,
  run/intrinsics, selfhost/interp; bundle generators embedding `compiler.interp.value` -> selfhost/driver,
  selfhost/interp_opt, selfhost/obj_link_driver; own tests; `std/text/single_string_type`; smoke seed 1013114240.
- Extra affected set (the derivation did not pick up the async / UB suites that mention AX_UNSAFE_INTERP_UB), command
  `python tools/axtest.py --compiler build/axiomc2.exe -j 2 --exclude-requires axiom0-internal run/unsafe
  run/concurrency/atomics_oracle conformance/p11/e11_2_atomics std/async`: `TOTAL 329 PASS 321 FAIL 0 SKIP 8`
  (`_workspaces/T428r_qa_extra.log`). All existing UB tests (`run/unsafe/oracle_ub`, atomics oracle) still report.
- Native evidence (4a): `println_literal.ax` checks exact stdout natively. Mutation in the snapshot only
  (`// stdout: x\n...` -> `y\n...`): `FAIL ... [interp]`, `[native]`, `[native-O1]` all "stdout differs at byte 0";
  restored and verified with `cmp`. Interp and native stdout bytes are identical (`od -c`).
- Interp-internal address range: synthetic addresses start at 0x4000_0000_0000_0000; the fallback assumes real host
  addresses are below that and outside `[BASE, next_synth_addr)`. Windows x64 user-mode addresses are < 0x0000_8000_0000_0000,
  so no collision is possible. Note only.

### Findings

**F1 (FAIL) - out-of-bounds read one past a string literal is served from the neighbouring literal.**
Literals sit back to back in the host pool ("abc" = 4 bytes incl. its NUL slot, the next literal starts at +4; verified by
printing the pointer distances 4 and 5). `interp_find_alloc_by_host` attributes a host address by position only, so a typed
`ptr_add(pa, 4)` (one past the end of "abc", allowed for arithmetic) dereferenced afterwards is resolved to the *next*
literal's block and read silently.
Repro: `tests/run/str_ptr_host_intrinsic/qa_ub_literal_one_past_nul_reads_neighbor.ax`
(`build/axiomc2.exe run --interp ...` prints no diagnostic and exits 200 = 100 ('d' of "defg") + 100; expected exit 125
`AX_UNSAFE_INTERP_UB`). Before T428r this load was reported; the synthetic-address model reports it too
(`ub_oob_load_one_past_end`). The same one-past-end load on a frame-local slice view IS reported, so only blocks that are
adjacent in host memory are affected.
Expected fix direction: keep provenance instead of choosing by position, e.g. give literals / const allocations a guard
gap (register the `Str` data word to a private copy with padding), or store a synthetic address in the `Str` data word,
or make the deref of a host address that equals the end of one block and the start of another an error.

**F2 (FAIL) - use-after-free through a stale slice-view pointer is hidden when the host allocator reuses the address.**
The data word of a slice view over heap memory holds the host address of the block. After `heap_free` the block is dead,
but when the host allocator hands the same address to a new live allocation, "newest live block wins" attributes the stale
pointer to the new block and the load succeeds. Previously every such load was reported.
Repro: `tests/run/str_ptr_host_intrinsic/qa_ub_stale_view_reused_host_block.ax`: exit 77 (value written to the newer
block), expected 125 `AX_UNSAFE_INTERP_UB`. Deterministic: 3 consecutive runs gave exit 77 (collision at the 2nd
iteration of the loop). Without reuse the stale load is reported ("unmapped memory", e.g. `e7`-style repro), so the hole
only opens on reuse.
Expected fix direction: do not let a host-address lookup resolve to a block allocated after the pointer could have been
created (e.g. quarantine freed host ranges so the oracle never reuses a host address during a run, or record a generation
for blocks reachable through host addresses).

Both findings concern real UB that the new host-address fallback hides (not test errors). Everything else probed behaves:
far forgery above (+1,000,000) and below (-100,000) a literal, writing through a literal (store at +0 and at +3), pointer
arithmetic past the block (`ptr_add(pa, 5)` -> "pointer arithmetic out of allocation bounds"), integer step +200 from a
literal ("invalid provenance"), a dangling pointer to a frame-local slice view after the callee returned, and a stale
heap-view pointer when the address is not reused.

Non-blocking notes: host-intrinsic writes into a literal (`arg`/`read` with a literal pointer as buffer) are not checked
for read-only permission (`interp_check_write_perm` is only called on stores); not caused by this task. The report does not
mention the limitation of position-based attribution; document it in the fix.

### Files changed
- tests/run/str_ptr_host_intrinsic/qa_ub_literal_one_past_nul_reads_neighbor.ax
- tests/run/str_ptr_host_intrinsic/qa_ub_stale_view_reused_host_block.ax
- tests/run/str_ptr_host_intrinsic/qa_ub_far_forgery_above_literal.ax
- tests/run/str_ptr_host_intrinsic/qa_ub_far_forgery_below_literal.ax
- tests/run/str_ptr_host_intrinsic/qa_ub_write_literal_middle_byte.ax
- tests/run/str_ptr_host_intrinsic/qa_ub_dangling_frame_slice_view.ax

(The first two fail until F1/F2 are fixed; the other four pass today and pin existing behaviour.)

### Follow-ups
- Taskgate derivation did not include `run/unsafe`, `run/concurrency/atomics_oracle`, `std/async` for a `compiler/interp`
  change although they reference AX_UNSAFE_INTERP_UB / the oracle; consider extending `tools/affected_map.txt` for
  `compiler/interp` (architect).
- Architect: decide whether the oracle `Str`/slice data word should carry a synthetic address (removes the whole class).

VERDICT: FAIL round=0

## Round 1

Snapshot `build-snap-T428r` (HEAD de518fcc + the round-1 change set), refreshed with `taskctl.py snapshot T428r` after adding my new tests (bundles regenerated, 47 generators, no BUNDLES FAILED). `taskctl.py changes T428r`: no REFUSED line.

### Round 0 findings re-verified
- F1 (one past a literal reads the neighbour): fixed. `qa_ub_literal_one_past_nul_reads_neighbor.ax` now exits 125. Mechanism checked in the diff: `host_view = len + 1` for literals, so the NUL slot that separates packed literals belongs to no block; `interp_validate_ptr_arith` bounds the result by `host_view - 1`; `interp_validate_raw_ptr` rejects `h_off + size + 1 > host_view` as OOB.
- F2 (stale slice view served after address reuse): fixed. `interp_find_alloc_by_host` now matches only live `INTERP_PERM_READONLY` blocks with `host_view > 0` (literals, constant aggregates); heap, frame and `@addr` blocks are never resolved by host address (`host_view = 0` in `interp_register_alloc` / `interp_register_fixed`). `qa_ub_stale_view_reused_host_block.ax` now exits 125.

### Checks
- Build: `python tools/build_axiomc.py --out build` -> `BUILD-AXIOMC OK`; stage 1/2 were REUSED by input hash and the recorded `value.ax` / `interp.ax` hashes equal the files in the snapshot (ef487c1c... / ec2510c4...); axiomc2 == axiomc3 == axiomc2_O1 == axiomc3_O1 (sha256 9b5d9fdb74531a4a...): fixed point holds. Log `_workspaces/T428r_qa_build_r1.log`.
- Task tests + all `qa_ub_*` + `one_string_type_io_env.ax`, `--no-cache`: `TOTAL 32 PASS 32 FAIL 0`, WEAK-NATIVE 0 (interp, native, native-O1).
- Taskgate (`_workspaces/T428r_qa_taskgate_r1.log`): `TOTAL 611 PASS 611 FAIL 0`, BASELINE OK, archcheck clean (252 files, 0 violations), smoke-check OK, no UNMATCHED / UNRESOLVED / CACHE-MISMATCH, WEAK-NATIVE 0 in the task's tests. The derivation now covers the async groups (T449d map: `compiler/interp` -> async tests) as well as run (95), std (69), selfhost (12: interp, interp_opt, driver, obj_link_driver bundles).
- Affected groups explicitly, `python tools/axtest.py --compiler build/axiomc2.exe -j 2 --exclude-requires axiom0-internal run/unsafe run/concurrency/atomics_oracle conformance/p11/e11_2_atomics std/async`: `TOTAL 329 PASS 321 FAIL 0 SKIP 8` (`_workspaces/T428r_qa_extra_r1.log`); all existing UB tests still report.
- Native-evidence spot-proof: in the snapshot only, `qa_ok_forged_str_exact_len.ax` expectation `defg` -> `defx` made `[interp]`, `[native]` and `[native-O1]` all FAIL ("stdout differs at byte 3"); restored and `cmp`-verified against the main-tree file. (Round 0 did the same for `println_literal.ax`.)

### Attempts to break the `host_view` bound
| Attempt | Result |
|---|---|
| Constant aggregate one past the end (`address_of(A)` + 4 of `[4]u8`, a second const `B` present; A and B are 32 bytes apart) | last element readable (4); `ptr_add(pa, 4)` deref -> `AX_UNSAFE_INTERP_UB` out-of-bounds, exit 125 (`qa_ub_const_aggregate_one_past.ax`) |
| Empty literal `""` deref, with a packed literal behind it | exit 125, unmapped memory (`qa_ub_empty_literal_deref.ax`) |
| `Str` forged from "" with len 5, and from "defg" with len 5, printed via std.io (host intrinsic `write`) | exit 125 (unmapped / out-of-bounds at `io.ax:68`); forged len 4 (exact) prints `defg`, exit 0 (`qa_ub_forged_len_past_literal.ax`, `qa_ok_forged_str_exact_len.ax`) |
| Step back from literal B by one byte (`(pb as usize) - 1` -> NUL slot of the previous literal) | exit 125 (`qa_ub_step_back_into_nul_slot.ax`) |
| Far forgery +1,000,000 / -100,000 from a literal, store through a literal at +0 and +3, `ptr_add` past the block, dangling frame-local slice view | all still reported (round 0 tests, pass) |
| Slice view over a heap block, freed, then the address reused (round 0 F2 repro) | reported (exit 125) |
| `view(CONST)` of a `const` array | rejected by the capability checker (`AX_CAP_OUTLIVES_OWNER`), so not reachable |

Residual limitation (note, not a FAIL): an *integer* route `((pa as usize) + len + 1) as *const u8`, i.e. the exact start address of the next packed literal, is accepted by `interp_check_int_to_ptr` and reads the neighbour (`d` = 100). An integer that equals the address of another exposed block is not distinguishable from a legitimately exposed pointer to it (exposed-provenance semantics; the typed `ptr_add` path, the usual off-by-one, is fully bounded). The synthetic-address model would have reported it because blocks are padded by 16 bytes; the architect follow-up (synthetic addresses in `Str` / slice data words) removes the class. Also not caused by this task and unchanged: host-intrinsic writes into a literal are not permission-checked.

### Files changed
- tests/run/str_ptr_host_intrinsic/qa_ub_forged_len_past_literal.ax
- tests/run/str_ptr_host_intrinsic/qa_ok_forged_str_exact_len.ax
- tests/run/str_ptr_host_intrinsic/qa_ub_empty_literal_deref.ax
- tests/run/str_ptr_host_intrinsic/qa_ub_const_aggregate_one_past.ax
- tests/run/str_ptr_host_intrinsic/qa_ub_step_back_into_nul_slot.ax

(Round 0 tests, still part of the change set: qa_ub_literal_one_past_nul_reads_neighbor, qa_ub_stale_view_reused_host_block, qa_ub_far_forgery_above_literal, qa_ub_far_forgery_below_literal, qa_ub_write_literal_middle_byte, qa_ub_dangling_frame_slice_view.)

### Follow-ups
- Architect: carry synthetic addresses in `Str` / slice data words (removes the integer-route and the host-address attribution class); document that host-intrinsic writes into read-only blocks are not UB-07-checked.

VERDICT: PASS round=1
