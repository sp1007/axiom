# T528c QA Gate Report (Round 1)

## Summary
- **Round 0 blocking finding resolved:** Byte-level verification confirmed all 3 updated `.ax.in` files replaced ONLY `error[AX_PARSE_EXPECTED_TOKEN]: Expected '{'` with `error[AX_PARSE_FN_BODY_REQUIRED]: function body required`:
  - `tests/selfhost/parse/qa_parse_corpus_c.ax.in`: exact match (`count: 1`)
  - `tests/selfhost/parse/qa_parse_corpus_d.ax.in`: exact match (`count: 1`)
  - `tests/selfhost/parse/qa_parse_qa_edge.ax.in`: exact match (`count: 2`)
- **Round 0 implementation & formatter audit:** Clean (`compiler/fmt/printer/mod.ax:2895-2936` preserves bodyless `extern "abi" fn` with and without `@at`; `fmt_cli`, `fmt_engine`, `if_comptime`, `e19_2_formatter_oracle` all PASS).
- **Adversarial tests retained (2):**
  - `tests/run/extern_overlay/overlay_two_aliases.ax` (interp, native, native-O1)
  - `tests/ui/extern_overlay/overlay_unaligned_interp.ax` (interp, exit 101)
- **Round 1 full `taskgate.py` in `build-snap-T528c/` (HEAD `2445805` + 28 changed files, reusing `build/axiomc2.exe` built at `45b2714`):**
  - Command: `python tools/taskgate.py --task T528c --changed "@_t528c_changed.txt" --compiler build/axiomc2.exe --cache-dir ../_workspaces/artifacts/compiler-cache --json-out ../_workspaces/reports/T528c-taskgate-r1.json`
  - Result: `axtest: TOTAL 1626 PASS 1619 FAIL 3 SKIP 4 XFAIL 0` (wall 1175 s)
  - `own`: 79 ids, **all PASS**, `0 WEAK-NATIVE` in task scope
  - `selfhost/parse/qa_parse_interp.ax`: **PASS** (25.2s)
  - `selfhost/parse/qa_parse_native.ax`: **PASS** (10.2s)
  - `selfhost/parse/bundles_current.test`: **PASS** (7.0s)
  - `smoke`: 38 ids, **all PASS**
  - `archcheck`: `294 files scanned, 0 violations`
  - `smoke-check`: OK (est. 77 s)
  - `memgate`: PASS (5/5 workloads, milestone M2)
  - Cache: `CACHED 405, miss 65, uncacheable 553, stored 27, dep_source exact, verification sample mismatch none`
- **2 unrelated non-T528c failures outside baseline (verified):**
  1. `std/async/waker_qa/qa_wake_during_poll.ax`: flaky concurrency timing under parallel load (`lost 4` / `lost 1` in `taskgate.py`); **PASSED** in Round 0 AND **PASSED** (3/3 modes) on immediate targeted rerun (`python tools/axtest.py --compiler build/axiomc2.exe --no-cache`).
  2. `mc/isel_peephole/isel_peephole_mi.ax`: golden `tests/mc/isel_peephole/isel_peephole_mi.mi` was updated on HEAD by commit `24458059` (T799t) between Round 0 (`45b2714`) and Round 1 (`2445805`), while `build-snap-T528c/build/axiomc2.exe` was reused from `45b2714` (PASSED in Round 0). Completely unrelated to T528c.

## Acceptance Criteria Audit
- [x] `tests/parse/extern_overlay`: goldens for item form with/without `@at`, line-break and `;` terminators; non-`extern` `fn` without body rejected with `AX_PARSE_FN_BODY_REQUIRED`.
- [x] Formatter & AST dump preserve bodyless `extern "abi" fn` with and without `@at` (`compiler/fmt/printer/mod.ax:2895-2936`).
- [x] `tests/run/extern_overlay/overlay_dynamic_call.ax` (interp, native, native-O1): dynamic `@addr(fn_addr(target))` overlay, >4 args, aggregate returned by value, direct & fn-ptr call, `fn_addr(overlay) == fn_addr(target)`.
- [x] `tests/run/extern_overlay/link_item_pid.ax` (native only): `@link("kernel32") unsafe extern "system" fn GetCurrentProcessId() -> u32`.
- [x] `tests/link/fixed_addr_image/extern_overlay_abs.test`: PASS (freestanding `--emit obj` absolute symbol `rom_fn` at `0x402000` with no section bytes; `--format bin` contains `0x00402000`).
- [x] `tests/ui/extern_overlay`: `@at` in `extern` block (`AX_ADDR_BAD_TARGET` + help), wrong address type (`AX_TYPE_MISMATCH`), call outside `unsafe` (`AX_UNSAFE_REQUIRED`), unmapped address in `run --interp` (exit 101).
- [x] `FIXED-POINT (O1) OK`; all T528c `own`, `smoke`, `selfhost/parse`, `archcheck`, `smoke-check`, and `memgate` checks pass with `0 WEAK-NATIVE` in task scope.

## Files changed
- tests/run/extern_overlay/overlay_two_aliases.ax
- tests/ui/extern_overlay/overlay_unaligned_interp.ax

## Verdict
VERDICT: PASS round=1
