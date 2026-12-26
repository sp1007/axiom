# T514p QA Gate Report

## Round 0

### Summary
All T514p acceptance criteria, spec requirements (SPEC-52 AXS-FRE-011 item 3, ADR-0058 D3, REQ-OWNER-011, REQ-RT-018),
`taskctl.py changes T514p`, `harness_check.py`, `archcheck.py`, `memgate`, and `taskgate.py` passed inside the clean
snapshot `build-snap-T514p/` (HEAD `2fc2cdc0` + T514p's 8 changed files).

### Checks & Evidence

1. **Change-set check (`taskctl.py changes T514p`, repo root)**
   - Exit 0, zero `REFUSED` lines. Staged set matches the report's `## Files changed` exactly:
     - `_workspaces/reports/T514p-report.md`
     - `compiler/driver/pipeline.ax`
     - `compiler/lir/builder.ax`
     - `compiler/mir/async_lower.ax`
     - `compiler/types/types.ax`
     - `tests/link/freestanding_panic_info_glue/async_poll_after_complete.ax`
     - `tests/link/freestanding_panic_info_glue/simd_div_zero.ax`
     - `tests/link/freestanding_panic_info_glue/simd_extract_oob.ax`

2. **Harness check (`python .claude/skills/axiom-tasks/scripts/harness_check.py`, repo root)**
   - Exit 0: `HARNESS OK` (only optional WARN: `.claude/settings.json` `guard.py` not enabled).
   - Note: runtime was 8m37s (directory scan overhead; no hang). Note also `harness_check.py` lives under `.claude/skills/axiom-tasks/scripts/`, not `tools/`.

3. **Taskgate (`build-snap-T514p/`)**
   Command:
   `python tools/taskgate.py --task T514p --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --cache-dir "..\_workspaces\artifacts\compiler-cache" --json-out "..\_workspaces\artifacts\taskgate-T514p.json"`
   - Exit 0 (`TASKGATE T514p exit=0`, duration 19m52s)
   - `planned: 805 ids (own 3, affected 778, smoke 37; deduplicated), 32 under selfhost/`
   - `axtest: TOTAL 1343 PASS 1326 FAIL 0 SKIP 17 XFAIL 0` (exit 0)
   - `WEAK-NATIVE: 18 in the run; 0 in the task's own/changed tests`
   - `Baseline: BASELINE OK`, `Failing ids: none`
   - `archcheck: clean (exit 0) archcheck: 292 files scanned, 0 violations`
   - `smoke-check (tests/smoke.list): OK; est. worst-case draw 103 s`
   - `Cache: CACHED 0, miss 332, uncacheable 473, stored 311, dep_source exact, verification sample seed=None n=0 of 0 hits, mismatch none, rejected {}, producer snapshot`
   - `unmatched changed files: none`
   - `no-op: _workspaces/reports/T514p-report.md`
   - `deferred`: 21 heavy selfhost ids deferred to periodic full run (`selfhost/abi/*`, `selfhost/backend/*`, `selfhost/cap/*`, `selfhost/interp/*`, `selfhost/interp_opt/*`, `selfhost/isel/qa_isel_all.ax`, `selfhost/obj_link_driver/*`, `selfhost/opt/*`, `selfhost/own/*`, `selfhost/own_mir_verify/*`, `selfhost/traits/*`, `selfhost/typeck/*`, `selfhost/typeck_traits/*`, `selfhost/verify/*`, ...).

   ### memgate (`tools/memgate.py`, corpus small, milestone M2)

   | workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
   |---|---|---|---|---|---|
   | b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.8 (-6.1 %) | rss_mb<=32 | PASS |
   | b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 11.0 (-6.0 %) | rss_mb<=32 | PASS |
   | b2_json_fmt_O1 | 13.28 (-0.4 %) | 24.69 (+0.5 %) | 37.6 (-2.6 %) | rss_mb<=64 | PASS |
   | b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 58.0 (-1.7 %) | rss_mb<=128 | PASS |
   | b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 52.0 (-13.8 %) | rss_mb<=192 | PASS |

   `MEMGATE PASS (5 workload(s))`

4. **Remaining acceptance-list groups (not in `taskgate` affected set, run in `build-snap-T514p/`)**
   - `link/freestanding/ link/freestanding_panic_info/ std/freestanding_core/ run/panic_hook_slot/`:
     `TOTAL 94 PASS 93 FAIL 1 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
     - Only failure: `link/freestanding/freestanding_image.test`.
     - **Independently verified pre-existing at HEAD**: ran `tests/link/freestanding/freestanding_image_oracle.py` directly with both `build/axiomc2.exe` (T514p) and `..\_workspaces\artifacts\compiler-cache\axiomc2_O1_0bcd2d851d27f208.exe` (HEAD cached compiler). Both exited `1` with the exact same error: `FREESTANDING-IMAGE-ORACLE FAIL: function halt_forever not found in objdump -d output:` (disassembly shows only `__ax_dll_entry_0_i32` in `.text`; `.fwtext` is absent/empty).
   - `run/simd/ run/drop/ run/async/`:
     `TOTAL 536 PASS 535 FAIL 1 SKIP 0 XFAIL 0` (`WEAK-NATIVE 0`).
     - Only failure under `-j 2`: `run/async/oracle_aio_wait/timeout_zero_and_positive.ax [native]` (`aited=1` vs `aited=0`, byte 84).
     - Re-run alone (`-j 1`) passed 3/3 on both T514p (`build/axiomc2.exe`) and HEAD (`axiomc2_O1_0bcd2d851d27f208.exe`): `TOTAL 3 PASS 3 FAIL 0`. Timing/scheduler flake under load, unrelated to T514p.

5. **Spec & code audit**
   - `PanicInfo` layout (`compiler/lir/builder.ax:8171-8196`): 5 x `u64` array slot (40 bytes, 8-byte aligned via `b.max_slot_align = 8u32`), fields at offsets `0` (`message: Str`), `16` (`file: Str`), `32` (`line: u32`), `36` (`col: u32`). Matches `std/core/panic.ax` `@repr(C) pub struct PanicInfo` exactly. Zero heap allocation (REQ-RT-018).
   - Path normalization: `\` (92) rewritten to `/` (47).
   - Direct `@panic_handler` call: supports 0-arg and 1-arg handlers.
   - Hosted path isolation: `lb_pi_enabled` checks `(*b.interner).fixed_unhosted` (`PROFILE_FREESTANDING || PROFILE_KERNEL`), so hosted `axiom_panic` and T538 hook slot are untouched.
   - `source_db` null-guard: `(db_raw as usize) != 0 && sp.file.v != 0u32` safely falls back to empty file and `0:0` when `source_db == null`.
   - `compiler/mir/drop.ax` audit: searched all occurrences of `ASSERT|panic|PANIC|TERM_ASSERT|abort|ABORT`. `drop.ax` does not synthesize any panic or `MIR_TERM_ASSERT` terminator; it only inspects/remaps existing asserts and sets `assert_unwind.v = cleanup_head_v` under `--panic unwind`.
   - `compiler/mir/async_lower.ax`: confirmed `inv_bb` (`polling a completed Future state machine`) sets `span = (*func).span` and `location = (*func).span`.
   - Sub-MIR SIMD assert sites: confirmed all `lb_emit_simd_assert` call sites in `compiler/lir/builder.ax` route through `lb_pi_enabled` / `lb_emit_panic_info_block`.

6. **Native-evidence check (step 4a)**
   - All 3 new tests in `tests/link/freestanding_panic_info_glue/` run `modes: native`, `flags: --profile freestanding`, compare full formatted `BufWriter` text byte-for-byte, check `info.line` and `info.col`, and exit with distinct non-zero codes (`78`, `79`, `80`).
   - Spot-proof in `build-snap-T514p/`: mutated `exit: 78` -> `exit: 99` in `tests/link/freestanding_panic_info_glue/simd_extract_oob.ax` and ran `python tools/axtest.py --compiler build/axiomc2.exe --no-cache -j 1 link/freestanding_panic_info_glue/simd_extract_oob.ax`:
     - `FAIL link/freestanding_panic_info_glue/simd_extract_oob.ax [native]: exit code 78, expected 99`
     - `FAIL link/freestanding_panic_info_glue/simd_extract_oob.ax [native-O1]: exit code 78, expected 99`
     - Restored the file immediately.

### Non-blocking notes / Follow-ups
- **Minor cleanup (non-blocking):** `compiler/lir/builder.ax:7555` assigns `b.cur_span = unsafe { (*stmt).span };` inside `lb_local_dead_after_call` (a pure analysis helper called during `MIR_TERM_CALL` lowering). It appears to be a stray line from inserting `b.cur_span` after `let stmt = unsafe { mir_stmt_at(stmts, j) };`. Harmless today since `lir_lower_ext_opt` overwrites `b.cur_span` on the next statement and `MIR_TERM_CALL` is not a SIMD assert, but worth removing in a future touch of `builder.ax`.
- **Pre-existing failure (architect follow-up):** `link/freestanding/freestanding_image.test` fails identically on HEAD (`axiomc2_O1_0bcd2d851d27f208.exe`) and T514p (`build/axiomc2.exe`): `halt_forever not found in objdump -d output`. Needs a separate fix task.
- **Load flake note:** `run/async/oracle_aio_wait/timeout_zero_and_positive.ax [native]` failed once under `-j 2` (`aited=1` vs `aited=0`) and passed 3/3 alone (`-j 1`) on both T514p and HEAD.

## Files changed

(none — no additional QA test files written)

VERDICT: PASS round=0
