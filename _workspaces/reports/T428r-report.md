# T428r report — `Str` pointers reach host intrinsics in the oracle

## Root cause
In the MIR interpreter a `Str` value (and a slice view) stores the **host** address of its bytes in its data word
(`exec_assign_use` writes `sbytes` for a constant `Str`; `exec_assign_ref` writes the host `src` for slice views). The
literal's bytes *are* registered as a read-only oracle allocation (`interp_ensure_const_str_alloc`), but every pointer
check looks an address up only by its **synthetic** address (`0x4000...` range) or in the `@addr` fixed map. So the
pointer std.io / std.env read with `*(address_of(s) as *const *const u8)` was a valid host address of a live allocation
that no check recognised:
- `interp_validate_raw_ptr` (host intrinsics `write`, `env_get`, ...; raw deref) → "pointer access to unmapped memory";
- `interp_validate_ptr_arith` (`ptr_add` on it) → "pointer arithmetic on pointer outside live allocation";
- `interp_check_int_to_ptr` (a `*const u8 as *mut u8` cast of it) → "invalid provenance: pointer forged from an integer".

All three reproduced with the pre-fix axiomc2 on the new tests (env_get at `<std>/env/env.ax:39`, `ptr_add`, the cast).

## Fix (compiler/interp only)
- New `interp_find_alloc_by_host(ctx, h, access, incl_end)` in `value.ax`: the newest **live** allocation whose host
  backing store contains `h` (prefers one the access fits in; otherwise the first containing one so OOB is reported).
- `interp_validate_raw_ptr`: when the address is neither synthetic nor in a fixed region, translate it through that
  lookup to the allocation's synthetic address and run the unchanged checks (liveness, bounds/OOB, init shadow, and
  `ub_last_alloc` so UB-07 write-to-read-only still fires).
- `interp_validate_ptr_arith`: same fallback; the result must stay within (or one past) the same backing store, else
  `PTR_ARITH_OOB`.
- `interp_check_int_to_ptr` (`interp.ax`): such a host address carries the allocation's provenance (not forged).
- `mod.ax`: re-export the helper.

Decision (no spec change needed): rather than switching the oracle's `Str` representation to synthetic addresses (touches
every Str/slice consumer in the interpreter), the oracle treats a host address inside a live oracle allocation as a
pointer into that allocation. Host addresses (< 0x0000_8000_0000_0000 on Windows x64) never collide with the synthetic
range (0x4000...). Addresses outside any live allocation are still UB (unmapped/dangling), and writes through a literal's
pointer are still UB-07 (SPEC-50 AXS-UNS-011/016). Only the failure path pays the linear scan.

## Tests
`tests/run/str_ptr_host_intrinsic/` (`modes: interp native`, exact stdout):
- `println_literal.ax` — `println`/`print` of literals, a literal held in a variable and passed on, `Xin chào thế giới`,
  bytes read through the literal's data pointer with `ptr_add`.
- `println_string.ax` — a `Str` viewing a heap-backed std `String` (built from a literal's bytes) printed with `println`.
- `env_var_literal.ax` — `std.env.var` with literal names (set `Xin chào thế giới` value, and NotFound).
- `ub_write_through_literal.ax` (negative, interp only) — read through the literal pointer is OK, store through it →
  exit 125, `AX_UNSAFE_INTERP_UB` "read-only memory".
- `tests/std/text/single_string_type/one_string_type_io_env.ax` switched to `modes: interp native` (stdout unchanged).

## Verification (snapshot `build-snap-T428r`, `python tools/build_axiomc.py --out build`)
- Build: `BUILD-AXIOMC OK`, `FIXED-POINT (O1) OK` (sha256 cfadb3bd...), STAGE0-GUARD OK.
- New tests + io_env: `TOTAL 13 PASS 13 FAIL 0`, WEAK-NATIVE 0 (interp, native, native-O1).
- `python tools/taskgate.py --task T428r --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --baseline ../_workspaces/baseline-failures.txt`:
  `TOTAL 155 PASS 155 FAIL 0`, BASELINE OK, archcheck clean, includes `selfhost/interp/**`, `selfhost/interp_opt/**`,
  `selfhost/driver/**` bundles; WEAK-NATIVE 0 in the task's tests. `TASKGATE T428r exit=0`.
- `python tools/axtest.py --compiler build/axiomc2.exe -j 2 std/ run/`: `TOTAL 4413 PASS 4398 FAIL 0 SKIP 8 XFAIL 7`
  (WEAK-NATIVE 112 there are pre-existing tests, none of this task's).
- Logs: `_workspaces/T428r_build1.log`, `_workspaces/T428r_taskgate.log`, `_workspaces/T428r_suites.log`.

## Round 1

QA (`T428r-qa.md` round 0) found that the round-0 host-address fallback hid real UB:
- **F1**: `ptr_add` one past a literal ("abc" + 4), then deref, resolved into the adjacent packed literal "defg".
- **F2**: a stale slice-view pointer into a freed heap block resolved to a newer live block when the host allocator reused
  the address.

Fix: a host address may designate only an **immortal read-only constant block**, and only its exact bytes.
- `InterpAlloc` gains `host_view: u64` = 1 + the number of bytes a host address may designate (0 = not host-addressable).
  `interp_register_alloc` / `interp_register_fixed` set 0 (heap, frame locals, `@addr` regions are reachable only by their
  synthetic address). `interp_ensure_const_str_alloc` sets `len + 1` (the literal's `len` bytes, **not** the NUL slot that
  separates packed literals). `interp_register_const_allocs` sets `agg_size + 1`.
- `interp_find_alloc_by_host` matches only live `INTERP_PERM_READONLY` blocks with `host_view > 0`, over
  `[host, host + n)` (one-past `host + n` only for pointer arithmetic, the int-to-ptr check, or a zero-size access).
- `interp_validate_raw_ptr` bounds a host-resolved access by those `n` bytes (OOB otherwise). `interp_validate_ptr_arith`
  bounds the result by `n` (`PTR_ARITH_OOB` otherwise).
- F1: "abc"+4 is past `host + 3`, so the `ptr_add` is reported (exit 125). The NUL slot belongs to no block, so the next
  literal is never reached from the previous one.
- F2: heap blocks are never resolved by a host address, so a stale host pointer stays "unmapped memory". Literals and
  constant blocks are never freed, so host-address reuse cannot alias them. No generation counter is needed.
- Empty literals (`host_view = 1`): their address is valid for zero-size accesses (`env.var("")`, `write(h, p, 0)`).

Kept limitation (pre-existing before T428r, not widened): a host address taken from the data word of a slice view over
**frame or heap** memory is still "unmapped" when dereferenced as a raw pointer in interp. std code does not do that: a
heap `String` pointer is synthetic. Constant aggregates are trusted not to be packed back to back without padding.
Architect follow-up (QA note): carrying synthetic addresses in `Str` / slice data words would remove this class entirely.

Verification (snapshot `build-snap-T428r`, refreshed after the edits; `python tools/build_axiomc.py --out build`):
- `BUILD-AXIOMC OK`, `FIXED-POINT (O1) OK` (sha256 9b5d9fdb...), STAGE0-GUARD OK.
- Own tests + all 6 QA `qa_ub_*` tests + `one_string_type_io_env.ax`: `TOTAL 19 PASS 19 FAIL 0`, WEAK-NATIVE 0
  (`_workspaces/T428r_own_r1.log`). Both F1/F2 repros now exit 125 with `AX_UNSAFE_INTERP_UB`.
- taskgate (same command as round 0): `TOTAL 160 PASS 160 FAIL 0`, BASELINE OK, archcheck clean, `TASKGATE T428r exit=0`
  (`_workspaces/T428r_taskgate_r1.log`).
- `axtest.py -j 2 --exclude-requires axiom0-internal run/unsafe run/concurrency/atomics_oracle conformance/p11/e11_2_atomics std/async`:
  `TOTAL 329 PASS 321 FAIL 0 SKIP 8` (`_workspaces/T428r_extra_r1.log`).
- `axtest.py -j 2 std/ run/`: `TOTAL 4419 PASS 4404 FAIL 0 SKIP 8 XFAIL 7` (`_workspaces/T428r_suites_r1.log`; the
  WEAK-NATIVE 112 there are pre-existing tests, none of this task's).

## Files changed
- compiler/interp/value.ax
- compiler/interp/interp.ax
- compiler/interp/mod.ax
- tests/run/str_ptr_host_intrinsic/println_literal.ax
- tests/run/str_ptr_host_intrinsic/println_string.ax
- tests/run/str_ptr_host_intrinsic/env_var_literal.ax
- tests/run/str_ptr_host_intrinsic/ub_write_through_literal.ax
- tests/std/text/single_string_type/one_string_type_io_env.ax
- tests/run/str_ptr_host_intrinsic/qa_ub_literal_one_past_nul_reads_neighbor.ax
- tests/run/str_ptr_host_intrinsic/qa_ub_stale_view_reused_host_block.ax
- tests/run/str_ptr_host_intrinsic/qa_ub_far_forgery_above_literal.ax
- tests/run/str_ptr_host_intrinsic/qa_ub_far_forgery_below_literal.ax
- tests/run/str_ptr_host_intrinsic/qa_ub_write_literal_middle_byte.ax
- tests/run/str_ptr_host_intrinsic/qa_ub_dangling_frame_slice_view.ax

STATUS: COMPLETE round=1
