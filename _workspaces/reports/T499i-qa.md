# T499i QA Report

## Round 0

Gate of **T499i** (`E12.6 — Split compiler/types/typeck.ax, part 2 (expressions, method/call resolution, unsafe validation, THIR emitter) into compiler/types/check/`), run exclusively in isolated snapshot `build-snap-T499i/` (HEAD `1a3afac5` + T499i's 10 changed files, generated selfhost bundles refreshed in snapshot).

### 1. Changes, freeze & static hygiene checks

- `python .claude/skills/axiom-tasks/scripts/taskctl.py changes T499i` → exit `0`, **0 `REFUSED`**; stages exactly 10 files:
  - `_workspaces/reports/T499i-report.md` (last line `STATUS: COMPLETE round=0`)
  - `compiler/README.md`
  - `compiler/types/check/calls.ax`
  - `compiler/types/check/exprs.ax`
  - `compiler/types/check/profiles.ax`
  - `compiler/types/check/thir_emit.ax`
  - `compiler/types/check/unsafe_check.ax`
  - `compiler/types/typeck.ax`
  - `tools/affected_map.txt`
  - `tools/archcheck_rules.txt`
  - No generated selfhost bundles listed or staged.
- `python .claude/skills/axiom-tasks/scripts/harness_check.py` → `HARNESS OK` (exit `0`).
- `python tools/archcheck.py` (in `build-snap-T499i`) → `archcheck: 272 files scanned, 0 violations` (exit `0`).
- `python tools/axtest_affected.py --check-map` (in `build-snap-T499i`) → `MAP-CHECK OK` (exit `0`).

### 2. ADR-0054 D3 & verbatim-split audit

- **Line counts** under `compiler/types/` and `compiler/types/check/` (every T499i file well below the ~6k-line guide):
  - `compiler/types/typeck.ax`: **3,259 lines** (down from 17,800; `git diff --diff-algorithm=histogram --numstat` reports `-14,612` / `+71`)
  - `compiler/types/check/calls.ax`: **4,032 lines**
  - `compiler/types/check/exprs.ax`: **4,310 lines**
  - `compiler/types/check/unsafe_check.ax`: **3,489 lines**
  - `compiler/types/check/profiles.ax`: **2,354 lines**
  - `compiler/types/check/thir_emit.ax`: **1,150 lines**
  - Untouched siblings: `coercion.ax` (1,883), `items.ax` (6,187), `patterns.ax` (1,356), `exhaust.ax` (1,408), `layout.ax` (648), `mod.ax` (290), `types.ax` (4,564).
- **Independent verbatim-body verification** (multiset comparison of `HEAD:compiler/types/typeck.ax` vs new `typeck.ax` + 5 `compiler/types/check/*.ax` files, ignoring comments, blank lines, `use`/`pub use`, `@intrinsic`, and `pub` visibility modifiers):
  - `only_old = 0`, `only_new = 5` — exclusively the 5 `module compiler.types.check.<seam>` declarations.
  - Non-import additions in `compiler/types/typeck.ax`: solely `pub` visibility modifiers on 12 existing helper functions.
  - Zero logic edits, zero renames, zero diagnostic code/message changes; each new module has a header comment documenting its seam and C origin (where applicable).
- **Docs & maps**:
  - `compiler/README.md`: adds 5 module-map rows (`calls.ax`, `exprs.ax`, `profiles.ax`, `thir_emit.ax`, `unsafe_check.ax`) in layer `types` (Core).
  - `tools/archcheck_rules.txt` and `tools/affected_map.txt`: comments updated cleanly for `T499h + T499i`.

### 3. Stage-3 fixed-point verification (in `build-snap-T499i/`)

Command:
```
python tools/build_axiomc.py --root build-snap-T499i --out build-snap-T499i/build --stage0 build/axiom0.exe --stage 3 --cache-dir _workspaces/artifacts/compiler-cache
```
Result:
- `SEED`: hit HEAD base commit compiler `_workspaces/artifacts/compiler-cache/axiomc2_O1_1b863eb3b5a44979.exe` (`sha256=9c4ea864d6e7d8f0`).
- `SEED-A (O1) OK`: `11,427,840 bytes`, `sha256=3a132a70351096e6` (311.36s).
- `STAGE2 (O1) OK`: `11,427,840 bytes`, `sha256=3a132a70351096e6` (291.48s).
- `STAGE3 (O1) OK`: `11,427,840 bytes`, `sha256=3a132a70351096e6` (283.24s).
- `FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 3a132a70351096e6db5614ba0055d388f1f05c733f0d5c7e88d3fa1d60c83fc6` (11,427,840 bytes).
- Note: pre-existing `stage0-guard` failure (`axiomc1` rc=`3221225477` on `tests/run/str/hello.ax`) reproduces identically on pure HEAD and is unrelated to T499i.

### 4. Full-corpus refactor equivalence (`tools/refactor_equiv.py`)

Command:
```
python tools/refactor_equiv.py --before _workspaces/artifacts/compiler-cache/axiomc2_O1_1b863eb3b5a44979.exe --after build-snap-T499i/build/dir_stage2_O1/axiomc2.exe --root build-snap-T499i --jobs 2
```
Result:
- **1,456 / 1,457** corpus files matched byte-for-byte directly in `refactor_equiv.py` (314.2s).
- **1 / 1,457** flagged (`tests/run/async/addr_stable_locals/loop_reawait_buffer.ax`, line 234 `let _115: type#57;` vs `type#34;`). Independent verification on HEAD (`axiomc2_O1_1b863eb3b5a44979.exe`) vs T499i (`dir_stage2_O1/axiomc2.exe`) proved this is pre-existing ASLR `type#N` nondeterminism in HEAD whose 4-retry probe in `refactor_equiv.py` happened to hit the 5/6 majority hash 4 times in a row:
  - HEAD 6 runs: 5× `raw=ed3dfda18632ad49` (`type#57`) + 1× `raw=30d0ea7bcf629af8` (`type#34`); all 6 normalize (`type#\d+` → `type#?`) to `e0d5dfb6000b3fc2`.
  - T499i 3 runs: 1× `raw=ed3dfda18632ad49` (`type#57`) + 2× `raw=30d0ea7bcf629af8` (`type#34`); all 3 normalize to `e0d5dfb6000b3fc2`.
  - Native `.exe` build: HEAD `sha256=b9ecaad669de5580` (16,896 B) == T499i `sha256=b9ecaad669de5580` (16,896 B), byte-for-byte identical.
- Effective corpus result: **1,457 / 1,457 equivalent** (0 real diffs).

### 5. Per-task gate (`tools/taskgate.py`)

Command (inside `build-snap-T499i/`):
```
python tools/taskgate.py --task T499i --compiler build/dir_stage2_O1/axiomc2.exe --build-dir build --cache-dir ../_workspaces/artifacts/axtest-cache --exclude-requires axiom0-internal -j 2 --json-out ../_workspaces/artifacts/taskgate-T499i.json
```

### taskgate T499i (`tools/taskgate.py`)

- root `D:/projects/compiler/new lang/build-snap-T499i`, HEAD `1a3afac57678`, compiler `D:/projects/compiler/new lang/build-snap-T499i/build/dir_stage2_O1/axiomc2.exe`, `-j 2`
- change set: 10 file(s) (working tree of `build-snap-T499i` vs HEAD)
- planned: 308 ids (own 0, affected 275, smoke 35; deduplicated), 18 under `selfhost/`; wall time 768.5 s (axtest 383.2 s)

| part | ids | results | PASS | FAIL | SKIP | XFAIL | CACHED |
|---|---|---|---|---|---|---|---|
| own | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| affected | 275 | 453 | 448 | 0 | 5 | 0 | 0 |
| smoke | 35 | 56 | 56 | 0 | 0 | 0 | 0 |
| **total (dedup)** | 308 | 507 | 502 | 0 | 5 | 0 | 0 |

- Skipped (5): 4× `native-after: T472` (`typeck/simd/const_selector/{const_array_selector,folded_expr_selector}.ax` `[native, native-O1]`), 1× `requires axiom0-internal` (`selfhost/drop/drop_oracle.test`).
- Affected-set derivation: `compiler/types` map row (`tests/typeck`, `tests/ui/typeck`, `tests/run/closure`, `tests/ui/closure`, `tests/unit/types`, `tests/run/unsafe`, `tests/ui/unsafe`, `tests/conformance/p13/e13_1_unsafe_ffi_addr`, `tests/selfhost/types`) + selfhost `bundles_current.test` + tool self-tests (`archcheck`, `axtest`, `taskgate`). `unmatched`: `compiler/README.md` (doc-only). `deferred`: 18 heavy selfhost ids to periodic full run.
- Smoke: `seed=618910941`, always `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax` + 32 group picks.
- Cache: `CACHED 0, miss 176, uncacheable 132, stored 163, dep_source exact, mismatch none`.
- `WEAK-NATIVE`: 19 in the run; **0** in the task's own/changed tests.
- `Baseline`: `BASELINE OK`, failing ids: **none**.
- Tool self-tests: `tools/tests/archcheck` PASS (55/55, 11.5s); `tools/tests/axtest` PASS (147/147, 165.7s); `tools/tests/taskgate` PASS (54/54, 106.4s).
- `archcheck`: clean (`272 files scanned, 0 violations`), `smoke-check`: OK.
- `axtest`: `TOTAL 507 PASS 502 FAIL 0 SKIP 5 XFAIL 0` (exit `0`), `TASKGATE T499i exit=0`.

### 6. Native-evidence & boundary notes

- T499i is a behaviour-neutral split (`own: 0` test files added/modified; no test directories in `paths:`), so no new test files were added by QA. All affected native tests (conformance, closure, unsafe, selfhost/types, smoke) passed.

### Findings

none

### Follow-ups

- Minor tooling note: `tools/refactor_equiv.py` retries `--before` up to 4 times to detect pre-existing ASLR `type#N` nondeterminism; on `tests/run/async/addr_stable_locals/loop_reawait_buffer.ax` where the minority hash occurs ~1/6 of runs, 4 retries can occasionally miss it (consider increasing retries to ~8 in a future tooling tweak if seen again).

## Files changed

(none — QA added no files)

VERDICT: PASS round=0
