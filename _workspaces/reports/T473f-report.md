# T473f report — native evidence for `opt/const_fold_run.ax`

## Round 0

### Changes
- `tests/opt/const_fold_run.ax`: the folded branch now returns 42 (`if a + b == 42 { return 42; } return 1;`) and the
  file carries `// exit: 42`. Shape is unchanged (two `let`s, one comparison, one branch, `// flags: -O1`).
- `tests/selfhost/opt/gen_opt_tests.py`: Case 7 snippets 13 (lowered MIR) and 14 (post-`-O1` MIR) now have
  `_0 = const 42` in bb3. Snippet 14 was checked byte-for-byte against `axiom0 inspect --emit=mir -O1` on the new
  file. The `load_opt_fixture_as_fn` pipeline source picks up the new text from disk, so it needed no edit.
  The `*.ax.in` templates reference the fixture only in comments or by blob index and needed no edit.
- `tests/selfhost/driver/gen_driver_tests.py`: `commands_b` ran `run --interp -O1 tests/opt/const_fold_run.ax` and
  pinned `AX_EXIT_OK`. `run` forwards the interpreted program's exit code, so the pin is now `rccf == 42`.
- `tests/selfhost/interp_opt/gen_interp_opt_tests.py` and `tests/selfhost/backend/gen_backend_tests.py` needed no
  edit. The `run_b` expected exit is parsed from the `// exit:` directive (42 now), and the backend entries read the
  source from disk. Only their cached goldens changed.
- `tests/selfhost/goldens/` (committed fixtures; the generators never read their own output). They were patched with
  a scratch script, and every derived blob was checked against `axiom0 inspect` of the new file:
  - `interp_opt/qa_interp_opt_diff_mir_a.json` and `..._mir_b.json`: source blob refreshed; post-`-O1` MIR blob has
    `_0 = const 42` in bb3 (one unique substitution).
  - `interp_opt/qa_interp_opt_diff_run_b.json`: source blob refreshed; `exits[0]` 0 -> 42.
  - `backend/qa_backend_diff_lir_b.json`: source and LIR blobs (single line `v35 = const 0` -> `const 42`).
  - `backend/qa_backend_diff_mi_mc_b.json`: source and MI blobs (single line `mov rax, 0` -> `mov rax, 42`), and the
    MC hex blob (one unique `49 bb <imm64 0>` -> `<imm64 42>` patch).
    The existing MC golden predates the current axiom0 register allocation (it differs from current axiom0
    output even for the unchanged file). Its consumer only checks line count and the prologue/epilogue, so I
    patched the immediate instead of replacing the whole blob. See Follow-ups.
- Generated bundles were not edited. They were regenerated with `tools/gen_selfhost_bundles.py --force` and
  `--check` is clean (47 generators, 163 files).

### Consumers outside `paths:`
- `tools/bootstrap.py` `STAGE0_SMOKE_SET` lists this file but only compares the produced `.exe` bytes of two
  compilers. It does not pin an exit code, so nothing is needed there.
- `tests/diff/opt/const_fold.ax` takes this file as `input:`. A diff test compares interp, native and O1, so 42 is fine.
  It passes.
- `tests/smoke.list` pool `opt` lists the file. No change.

### Evidence (all inside `build-snap-T473f`, compiler `build/axiomc2.exe` built there with `tools/build_axiomc.py`; fixed point OK)
- `python tools/axtest.py --compiler build/axiomc2.exe --build-dir build --no-cache -v --exclude-requires axiom0-internal opt/const_fold_run diff/opt/const_fold`
  -> interp PASS, native PASS, diff PASS; `WEAK-NATIVE 0`; `TOTAL 3 PASS 3`. The file uses `// flags: -O1`, so its
  native leg is the O1 leg.
- Mutation check, snapshot only (`sed` `// exit: 42` -> `// exit: 43`, then restored; `diff` against the main tree is
  empty): with `axiom0` both legs FAIL (`exit code 42, expected 43`), so the native leg is live.
- `python tools/taskgate.py --task T473f --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T473f.json`
  -> exit 0, `TOTAL 78 PASS 78 FAIL 0`, BASELINE OK, archcheck clean, `WEAK-NATIVE 0` in the task's own/changed
  tests, smoke-check OK. The affected set had selfhost `opt` (3 ids) and `driver` (4 ids) plus `opt/const_fold_run`
  and `diff/opt/const_fold`. The goldens were listed as "unmatched", so `interp_opt` and `backend` were run explicitly:
- `axtest -j 2 --no-cache -v selfhost/interp_opt selfhost/backend` -> `TOTAL 13 PASS 13 FAIL 0 SKIP 0 XFAIL 0`,
  `WEAK-NATIVE 0`.

### Follow-ups (architect)
1. `tools/axtest_affected.py` does not map `tests/selfhost/goldens/<area>/` to the selfhost group `<area>`. The
   gate listed the goldens as unmatched, and `interp_opt` and `backend` were not in the affected set.
2. The committed MC golden of `qa_backend_diff_mi_mc_b` is stale against current axiom0 register allocation.
   It is only checked loosely, so it is harmless, but it is not reproducible from axiom0.

## Files changed
- tests/opt/const_fold_run.ax
- tests/selfhost/opt/gen_opt_tests.py
- tests/selfhost/driver/gen_driver_tests.py
- tests/selfhost/goldens/interp_opt/qa_interp_opt_diff_mir_a.json
- tests/selfhost/goldens/interp_opt/qa_interp_opt_diff_mir_b.json
- tests/selfhost/goldens/interp_opt/qa_interp_opt_diff_run_b.json
- tests/selfhost/goldens/backend/qa_backend_diff_lir_b.json
- tests/selfhost/goldens/backend/qa_backend_diff_mi_mc_b.json

STATUS: COMPLETE round=0
