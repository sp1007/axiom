# T534a QA Report — E13.1 Unsupported `unsafe asm` is an error; `@naked` emits only author's code

## Round 0

### Gate Summary
- Snapshot: `build-snap-T534a/` refreshed at `HEAD 536c234` + T534a's changed files (incl. QA adversarial test `tests/ui/inline_asm/qa_edge_cases.ax`); 47 bundle generators (163 files) regenerated cleanly.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T534a`: exit 0, 0 `REFUSED` lines (before adding QA test; re-verified after).
- `python tools/build_axiomc.py --stage 3 --out build` (in `build-snap-T534a/`): exit 0; `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 9ca7d459543e83535ff8fe215eb127ec7d060e00ee020daf21573a4205dda586` (`11197952` bytes).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit 0).
- `archcheck`: `292 files scanned, 0 violations` (exit 0).
- `memgate` (`corpus small`, milestone M2): `MEMGATE PASS` (5/5 workloads, exit 0).
- `taskgate.py`: `TOTAL 369 PASS 355 FAIL 2 SKIP 12 XFAIL 0`, `WEAK-NATIVE 0`, exit 1 — **2 FAIL findings** (`encode/encode_tables_current.test` and QA adversarial test `ui/inline_asm/qa_edge_cases.ax`).

### Acceptance Criteria Verification
1. **UI diagnostics & repros (`tests/ui/inline_asm`, `asm1.ax`) — PARTIAL (Finding 1 on `impl` methods):**
   - `build/axiomc2.exe check tests/ui/inline_asm/unsupported_mnemonics.ax` (exit 1): 4 errors, all `AX_TARGET_UNSUPPORTED_OP` on `cli` (suggests `.byte 0xFA`), `hlt` (suggests `.byte 0xF4`), `frobnicate rax, 7` in uninstantiated generic `unused_generic<T>`, and `out 32, al`.
   - `build/axiomc2.exe check tests/ui/inline_asm/bad_operands.ax` (exit 1): 5 errors, all `AX_TARGET_UNSUPPORTED_OP` on `mov rax, 5x` (names `5x`), `.byte 300` (out of range `0..255`), `shl rax, rbx` (names `rbx`), `add rax` (wrong operand count), and `nop; hlt; nop` (2nd of 3 lines, suggests `.byte 0xF4`).
   - `build/axiomc2.exe check _workspaces/parked/arch-findings-1225/asm1.ax` (exit 1): 2 errors (`AX_TARGET_UNSUPPORTED_OP` on `cli` in unused `f()` and `frobnicate rax, 7` in `main()`).
   - **Finding 1:** `tests/ui/inline_asm/qa_edge_cases.ax` fails because `unsafe asm("wrmsr")` inside an `impl` method emits **2 duplicate** `AX_TARGET_UNSUPPORTED_OP` diagnostics on the same line (see Findings below).
2. **`@naked` functions (`tests/run/inline_asm/naked_params.ax`, `naked_param.ax`) — PASS:**
   - `_workspaces/parked/arch-findings-1225/naked_param.ax` built at `-O0`, `-O1`, `-O2`: exit 0, stdout `77` at all three opt levels.
   - `tests/run/inline_asm/naked_params.ax` built at `-O0`, `-O1`, `-O2`: exit 0, stdout `p0=77 p1=77 p2=77 p3=77 p4=77 p5=77 p6=77` at all three opt levels.
   - `build/axiomc2.exe build <opt> --emit=obj` + `objdump -d` at `-O0`, `-O1`, `-O2`: every `@naked` function `n0`..`n6` contains **only** `c3` (`ret`), followed by 16-byte function alignment `90` padding (no prologue, no parameter spill, no register save, no epilogue).
   - **Native-evidence spot-proof (step 4a):** Mutated `tests/run/inline_asm/naked_params.ax` in `build-snap-T534a/` (`p0=77` -> `p0=99`), ran `python tools/axtest.py --compiler build/axiomc2.exe run/inline_asm/naked_params.ax --no-cache -j 2` -> `FAIL` on both `[native]` and `[native-O1]` (`stdout differs at byte 3`, exit 1); restored file -> `TOTAL 2 PASS 2 FAIL 0`, `WEAK-NATIVE 0` (exit 0).
3. **`tests/encode` and existing `tests/run/inline_asm` — FAIL (Finding 2):**
   - Existing `tests/run/inline_asm/*` all PASS (`0 WEAK-NATIVE`).
   - `encode/encode_tables_current.test` FAILS in clean snapshot because git-tracked `tests/encode/axiom/gnu_as_vectors.ax` was not regenerated after editing `compiler/target/x64/encode.ax` (see Finding 2 below).
4. **Fixed-point, archcheck, harness_check, memgate — PASS.**
5. **Pre-existing `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`:** deferred by `taskgate` to periodic full run; did not fail here.

### `taskgate.py` Output (`build-snap-T534a/`)
Command:
```
python tools/taskgate.py --task T534a --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\axtest-cache" -j 2 --json-out _workspaces/artifacts/taskgate-T534a.json
```

- root `D:/projects/compiler/new lang/build-snap-T534a`, HEAD `536c2341df65`, compiler `build/axiomc2.exe`, `-j 2`
- change set: 9 file(s) (`_workspaces/reports/T534a-report.md`, `compiler/driver/pipeline.ax`, `compiler/target/x64/encode.ax`, `compiler/target/x64/frame.ax`, `compiler/target/x64/mod.ax`, `tests/run/inline_asm/naked_params.ax`, `tests/ui/inline_asm/bad_operands.ax`, `tests/ui/inline_asm/qa_edge_cases.ax`, `tests/ui/inline_asm/unsupported_mnemonics.ax`)
- planned: 269 ids (own 9, affected 233, smoke 37; deduplicated), 12 under `selfhost/`; wall time 499.4 s (axtest 471.2 s)
- Cache: `CACHED 0, miss 112, uncacheable 157, stored 104, dep_source exact, mismatch none`
- `WEAK-NATIVE: 0`
- `archcheck: clean (exit 0) archcheck: 292 files scanned, 0 violations`
- `smoke-check (tests/smoke.list): OK; est. worst-case draw 93 s`

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 9 | 12 | 11 | 1 | 0 | 0 | 0 |
| affected | 233 | 314 | 300 | 2 | 12 | 0 | 0 |
| smoke | 37 | 58 | 58 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 269 | 369 | 355 | 2 | 12 | 0 | 0 |

### memgate (`tools/memgate.py`, corpus small, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.8 (-6.1 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 11.0 (-6.0 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.28 (-0.4 %) | 24.69 (+0.5 %) | 37.5 (-2.8 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 58.1 (-1.5 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 52.0 (-13.8 %) | rss_mb<=192 | PASS |

`MEMGATE PASS (5 workload(s))`

### Findings (FAIL)

1. **Duplicate `AX_TARGET_UNSUPPORTED_OP` diagnostic for `unsafe asm` inside `impl` methods**
   - **Location:** `compiler/driver/pipeline.ax` (`pipe_check_asm_item`, lines ~4970-4989)
   - **Expected:** A single invalid `unsafe asm(...)` inside an `impl` method emits 1 `AX_TARGET_UNSUPPORTED_OP` diagnostic.
   - **Actual:** It emits **2 identical `AX_TARGET_UNSUPPORTED_OP` diagnostics** on the exact same span (line 47 col 9 of `tests/ui/inline_asm/qa_edge_cases.ax`), causing `ui/inline_asm/qa_edge_cases.ax` to FAIL with `unexpected diagnostics: ERROR AX_TARGET_UNSUPPORTED_OP at line 47`.
   - **Root cause:** `compiler/hir/lower.ax:hir_postprocess_items` (lines 2376-2381) shallow-clones every `HIR_ITEM_IMPL` member onto the end of `ctx.hir.items`. Because `pipe_check_asm_item` recurses into `HIR_ITEM_IMPL.members` *and* `pipe_check_inline_asm_hir` also visits the cloned top-level `HIR_ITEM_FN` in `ctx.hir.items`, every `impl` method body is checked twice. (`HIR_ITEM_TRAIT` is not hoisted by `hir_postprocess_items`, so `HIR_ITEM_TRAIT` should still be walked, while `HIR_ITEM_IMPL` should not.)
   - **Repro:** `build/axiomc2.exe check tests/ui/inline_asm/qa_edge_cases.ax` or `python tools/axtest.py --compiler build/axiomc2.exe ui/inline_asm/qa_edge_cases.ax --no-cache` in `build-snap-T534a/`.

2. **`encode/encode_tables_current.test` FAILS: git-tracked `tests/encode/axiom/gnu_as_vectors.ax` is out of date**
   - **Location:** `tests/encode/axiom/gnu_as_vectors.ax` (embeds a verbatim copy of `compiler/target/x64/encode.ax`)
   - **Expected:** `encode/encode_tables_current.test` PASSES in a clean snapshot (Acceptance criterion 3).
   - **Actual:** `encode/encode_tables_current.test` FAILS (`exit 1`):
     `FAIL: verbatim copy of compiler/target/x64/encode.ax in ...\tests\encode\axiom\gnu_as_vectors.ax does not match compiler/target/x64/encode.ax on disk.`
     `Run 'python tools/gen_encode_tests.py' to regenerate.`
   - **Root cause:** Contrary to the note in `T534a-report.md`, `tests/encode/axiom/gnu_as_vectors.ax` is **git-tracked** (`git ls-files tests/encode/axiom/gnu_as_vectors.ax`) and is **not** in `tests/selfhost/generated-files.txt`, so `taskctl.py snapshot` does not regenerate it. Prior tasks that modified `compiler/target/x64/encode.ax` (`f76de01a`, `33fd641a`, `d1ccc33b`) regenerated and committed `tests/encode/axiom/gnu_as_vectors.ax`.
   - **Action / Orchestrator note:** Add `tests/encode/axiom/gnu_as_vectors.ax` to T534a's `paths:` (or `locks:`), run `python tools/gen_encode_tests.py` in the main tree, and list `tests/encode/axiom/gnu_as_vectors.ax` under `## Files changed` in `T534a-report.md`.
   - **Repro:** `python tools/axtest.py --compiler build/axiomc2.exe encode/encode_tables_current.test --no-cache` in `build-snap-T534a/`.

### Follow-ups (non-blocking)
- Shrinking the 17-register save set around `unsafe asm` to follow declared outputs and `clobbers(..)` was deferred per task Scope ("If this grows, leave the saving as it is and report a follow-up").
- `compiler/types/check/profiles.ax:fre_type_ok_in_naked_sig` (outside T534a's `paths:`) currently rejects `f32`/`f64` parameters in `@naked` signatures with `AX_TYPE_INVALID_NAKED_FN`; architect follow-up if float parameters should be permitted in `@naked` functions.

## Round 1

### Gate Summary
- Snapshot: `build-snap-T534a/` (HEAD `536c2341df65` + T534a's 11 changed files, bundles regenerated; `build/axiomc2.exe` rebuilt for Round 1 with `FIXED-POINT (O1) OK`, sha256 `5ac27a0e1f124f34df19247c735bbd26b9751a670c4f234d3857e44a48e5b6b9`).
- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T534a`: exit 0, 0 `REFUSED` lines (all 11 files cleanly staged, including `tests/encode/axiom/gnu_as_vectors.ax` and `tests/ui/inline_asm/qa_edge_cases.ax`).
- `python .claude/skills/axiom-tasks/scripts/harness_check.py`: `HARNESS OK` (exit 0).
- `tests/encode/axiom/gnu_as_vectors.ax` line endings: `CRLF: 0 LF: 36080` (pure LF).
- `archcheck`: `292 files scanned, 0 violations` (exit 0).
- `memgate` (`corpus small`, milestone M2): `MEMGATE PASS (5 workload(s))` (exit 0).
- `taskgate.py`: `TOTAL 372 PASS 360 FAIL 0 SKIP 12 XFAIL 0`, `WEAK-NATIVE: 1 in the run; 0 in the task's own/changed tests`, `BASELINE OK`, `TASKGATE T534a exit=0`.

### Round 0 Findings Verification
1. **F1 (duplicate `AX_TARGET_UNSUPPORTED_OP` on `impl` methods) — RESOLVED:**
   - `compiler/driver/pipeline.ax:pipe_check_asm_item` no longer recurses into `HIR_ITEM_IMPL.members` (since `hir_postprocess_items` already hoists them into `ctx.hir.items`).
   - `[217/270] PASS ui/inline_asm/qa_edge_cases.ax (0.1s)` in `taskgate.py`.
2. **F2 (stale `tests/encode/axiom/gnu_as_vectors.ax`) — RESOLVED:**
   - Regenerated and tracked with LF line endings (`CRLF: 0 LF: 36080`).
   - `[45/270] PASS encode/encode_tables_current.test (0.8s)` and `[5/270] PASS encode/axiom/gnu_as_vectors.ax (64.6s)` in `taskgate.py`.

### Other Key Tests in `taskgate.py`
- `[139/270] PASS run/inline_asm/naked_params.ax (0.2s)`
- `[176/270] PASS ui/inline_asm/unsupported_mnemonics.ax (0.1s)`
- `[182/270] PASS ui/inline_asm/bad_operands.ax (0.1s)`

### `taskgate.py` Output (`build-snap-T534a/`)
Command:
```
python tools/taskgate.py --task T534a --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --cache-dir "D:\projects\compiler\new lang\_workspaces\artifacts\axtest-cache" -j 2 --json-out _workspaces/artifacts/taskgate-T534a.json
```

- root `D:/projects/compiler/new lang/build-snap-T534a`, HEAD `536c2341df65`, compiler `build/axiomc2.exe`, `-j 2`
- planned: 270 ids (own 9, affected 233, smoke 38; deduplicated), 12 under `selfhost/`; wall time 623.8 s (axtest 548.9 s)
- Cache: `CACHED 0, miss 115, uncacheable 155, stored 108, dep_source exact, verification sample seed=None n=0 of 0 hits, mismatch none, rejected {}, producer snapshot`
- `WEAK-NATIVE: 1 in the run; 0 in the task's own/changed tests`
- `Baseline: BASELINE OK`, `Failing ids: none`
- `archcheck: clean (exit 0) archcheck: 292 files scanned, 0 violations`
- `smoke-check (tests/smoke.list): OK; est. worst-case draw 84 s`
- deferred to periodic full run (4 ids): `selfhost/backend/qa_backend_interp.ax`, `selfhost/backend/qa_backend_native.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_diff.ax`, `selfhost/obj_link_driver/qa_obj_link_driver_smoke.ax`

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 9 | 12 | 12 | 0 | 0 | 0 | 0 |
| affected | 233 | 314 | 302 | 0 | 12 | 0 | 0 |
| smoke | 38 | 61 | 61 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 270 | 372 | 360 | 0 | 12 | 0 | 0 |

### memgate (`tools/memgate.py`, corpus small, milestone M2)

| workload | arenas MiB (vs baseline) | heap_peak MiB | rss MB (vs baseline) | cap | status |
|---|---|---|---|---|---|
| b1_hello_O0 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.8 (-6.1 %) | rss_mb<=32 | PASS |
| b1_hello_O1 | 0.13 (+1.7 %) | 0.85 (+0.1 %) | 10.9 (-6.8 %) | rss_mb<=32 | PASS |
| b2_json_fmt_O1 | 13.28 (-0.4 %) | 24.69 (+0.5 %) | 37.5 (-2.8 %) | rss_mb<=64 | PASS |
| b3_intrinsic_ops_O1 | 17.63 (+0.2 %) | 45.85 (+0.2 %) | 57.9 (-1.9 %) | rss_mb<=128 | PASS |
| b4_gen_large_O1 | 8.34 (+1.5 %) | 27.40 (+1.7 %) | 52.0 (-13.8 %) | rss_mb<=192 | PASS |

`MEMGATE PASS (5 workload(s))`

### Findings
None. Both Round 0 findings (F1, F2) are cleanly resolved.

## Files changed
- tests/ui/inline_asm/qa_edge_cases.ax

VERDICT: PASS round=1
