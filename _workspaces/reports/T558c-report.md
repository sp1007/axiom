# T558c — E14.2 — Compiler POD ids derive `Copy`; retire `dc_is_bootstrap_copy_pod`

## Summary
- Added `@derive(Copy)` to the 7 compiler-internal POD integer structs:
  - `Span` in `compiler/source/span.ax`
  - `StrId`, `FileId`, `NodeId`, `SymbolId`, `TypeId` in `compiler/kernel/id.ax`
  - `MirBbId` in `compiler/mir/mir.ax`
- Removed the `BOOTSTRAP-SHORTCUT (T558 -> retired by T558c)` function `dc_is_bootstrap_copy_pod`, its now-unused helper `dc_sv_eq_lit`, and its call site in `dc_adt_satisfies_trait` in `compiler/types/derive_check.ax`.
- `tests/selfhost/bundle_common.py` did not require any change (it has no source rewriting for these 7 structs; only `StrView` gets `@derive(Copy)` injected).

## Verification (in `build-snap-T558c/`)
- `git grep -n "dc_is_bootstrap_copy_pod\|BOOTSTRAP-SHORTCUT (T558" compiler`: 0 matches.
- `python .claude/skills/axiom-tasks/scripts/taskctl.py snapshot T558c`: created `build-snap-T558c/` (HEAD `bb0a5f6` + 4 changed files; 47 generators / 163 selfhost bundle files regenerated in 58.0s).
- `build_locked.py -- python tools/build_axiomc.py --stage 3 --out build --cache-dir ...`:
  - `FIXED-POINT (O1) OK`: `sha256(axiomc2_O1) == sha256(axiomc3_O1) == 8d2d3e5b7b3aaafbc0a59f36068ad0a8ef7b1604256a231c2273ddfdd8cbe6a0` (9751552 bytes).
  - `STAGE0-GUARD OK`: `axiomc1` and `B` produced byte-identical `.exe` on 7 smoke programs (O1, incl. `Xin chào thế giới`).
  - Note for stage-1 stub maintenance: the reduced stage-1 bundle initially hit `axiomc1: stage-1 stub reached #00457` when compiling `tests/run/str/hello.ax`; `build_axiomc.py` automatically fell back to the complete stage-1 bundle, which built cleanly and passed both `FIXED-POINT (O1) OK` and `STAGE0-GUARD OK`. Regenerating the stage-1 stub list (`tools/bootstrap.py --record-stage1-stubs`) is outside this task's `paths:`.
- `python tools/axtest.py --compiler build/axiomc.exe ui/derive run/derive_bodies selfhost/types`: `TOTAL 114 PASS 114 FAIL 0 SKIP 0 XFAIL 0`.
- `python tools/axtest.py --compiler build/axiomc.exe --smoke`: `TOTAL 61 PASS 61 FAIL 0 SKIP 0 XFAIL 0`.
- `python tools/archcheck.py`: `293 files scanned, 0 violations`.
- Full `taskgate.py` deferred to `qa` phase per `AGENTS.md`.

## Files changed
- compiler/kernel/id.ax
- compiler/mir/mir.ax
- compiler/source/span.ax
- compiler/types/derive_check.ax

STATUS: COMPLETE round=0
