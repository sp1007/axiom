# T587 — 8-byte thread context in the interpreter

## Root cause
Both internal thread-packet magic probes in `compiler/interp/interp.ax` validated the user-supplied `ctx` pointer (`a1` / `ctx_addr`) using `interp_validate_raw_ptr`:
1. `HOST_INTR_THREAD_SPAWN` (line 9040): called `interp_validate_raw_ptr(mut_view(*ctx), a1, 40u64, 8u32)` to check for the 40-byte `std.thread` packet (`AX_THREAD_SLOT_MAGIC = 0x4158544852504B54u64`).
2. Thread panic containment path (line 9771): called `interp_validate_raw_ptr(mut_view(*ctx), ctx_addr, 16u64, 8u32)` to check for `EXEC_WORKER_CTX_MAGIC` (`0x4158455857524B52u64`) and `AX_THREAD_SLOT_MAGIC`.

When a caller passed a smaller user context (e.g. `heap_alloc(8, 8)`), `interp_validate_raw_ptr` pushed `AX_UNSAFE_INTERP_UB: out-of-bounds pointer access` into the interpreter diagnostic sink and set `ctx.failed = true`. The `else` branch only cleared `ctx.failed = false`, leaving the diagnostic buffered so the program printed its result (`ctx=42`) and then exited 1 with the spurious UB error at the `thread_spawn` line.

Pre-fix reproduction on unpatched cached compiler (`_workspaces/artifacts/compiler-cache/axiomc2_O1_acbbe784cb5bc2e2.exe`):
```text
ctx=42
error[AX_UNSAFE_INTERP_UB]: out-of-bounds pointer access
 --> tests/run/interp_thread_ctx/ctx8_deref.ax:27:24
   |
27 |     let tid = unsafe { thread_spawn(entry, raw, 0usize) };
   |                        ^^^^^^^^^^^^
   |
1 error, 0 warnings
EXIT=1
```

## Fix
- Added non-reporting `interp_probe_raw_ptr(ctx: view<InterpCtx>, addr: u64, size: u64, align: u32) -> *mut u8` in `compiler/interp/value.ax`. It verifies alignment, mapping (synthetic runtime allocs, `@addr` fixed regions, and host literal blocks), liveness, and overflow-safe bounds `[addr, addr + size)` without emitting `AX_UNSAFE_INTERP_UB`, mutating `ctx.failed`/`ctx.exit_code`/`ctx.ub_last_alloc`, or marking bytes initialised in the shadow bitmap.
- Updated both internal thread-packet magic probes in `compiler/interp/interp.ax` (`HOST_INTR_THREAD_SPAWN` and the thread-panic containment path) to use `interp_probe_raw_ptr` instead of `interp_validate_raw_ptr` + `ctx.failed = false`.
- User-code pointer validation through `interp_validate_raw_ptr` is completely unchanged, so genuine out-of-bounds accesses (e.g. reading byte 9 of an 8-byte context) still report `AX_UNSAFE_INTERP_UB: out-of-bounds pointer access`.

## Tests added (`tests/run/interp_thread_ctx/`)
- `ctx8_deref.ax`: spawn thread with `heap_alloc(8, 8)` holding `21i64`, thread doubles in place, main joins and prints `ctx=42\n`, frees context.
- `ctx_sizes.ax`: context sizes 1, 8, 16, 24 bytes (all smaller than the 40-byte packet).
- `ctx8_two_threads_atomic.ax`: two spawned threads sharing one 8-byte `heap_alloc(8, 8)` context through `AtomicI64.fetch_add`.
- `ctx8_free_after_join.ax`: `heap_free` of an 8-byte context after `thread_join`.
- `ctx8_oob_read9.ax`: `modes: interp`, `exit: 125`, asserts `AX_UNSAFE_INTERP_UB` and `out-of-bounds pointer access` when reading offset 8 (9th byte) of an 8-byte context.
- `ctx8_panic_clean.ax`: `--panic unwind`, thread with an 8-byte context catches a panic and updates the context cleanly.

## Verification (snapshot `build-snap-T587/`)
- Snapshot refreshed with the 8 T587 files (HEAD `bd64491`), bundles regenerated cleanly (47 generators, 163 files).
- Stage-3 build (`python tools/build_axiomc.py --stage 3 --out build` inside `build-snap-T587/`):
  - `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 99d0d3dab3671b9ac761c8241784c4b9232130df88c28d5de2c204319c0ae516` (12189184 bytes)
  - `STAGE0-GUARD OK` (6 smoke programs incl. `Xin chào thế giới`)
  - `BUILD-AXIOMC OK`
- `axtest.py --compiler build/axiomc2.exe --no-cache -j 2 -v run/interp_thread_ctx`:
  - `TOTAL 16 PASS 16 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- `axtest.py --compiler build/axiomc2.exe --no-cache -j 2 run/concurrency std/thread std/async run/catch_unwind_host_intrinsic selfhost/interp`:
  - `TOTAL 428 PASS 428 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`
- `axtest.py --compiler build/axiomc2.exe --no-cache -j 2 --smoke` (seed `3811941289`):
  - `TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 1` (0 on T587 tests)
- `python tools/archcheck.py`: `279 files scanned, 0 violations`
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (warning: optional PreToolUse guard hook not enabled)
- Full `taskgate.py` is deferred to QA per `AGENTS.md`.

## Notes
- Generated selfhost bundles are git-ignored build products and are not listed below.
- Parallel task T784's files (`compiler/driver/*`, `compiler/mir/*`, `compiler/opt/*`, `tests/perf/memory/*`) were not touched.

## Files changed
- compiler/interp/interp.ax
- compiler/interp/value.ax
- tests/run/interp_thread_ctx/ctx8_deref.ax
- tests/run/interp_thread_ctx/ctx8_free_after_join.ax
- tests/run/interp_thread_ctx/ctx8_oob_read9.ax
- tests/run/interp_thread_ctx/ctx8_panic_clean.ax
- tests/run/interp_thread_ctx/ctx8_two_threads_atomic.ax
- tests/run/interp_thread_ctx/ctx_sizes.ax
- _workspaces/reports/T587-report.md

STATUS: COMPLETE round=0
