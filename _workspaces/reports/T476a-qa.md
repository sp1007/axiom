# T476a QA

## Round 0

Scope: test-only fix. Snapshot `build-snap-T476a` (HEAD b0c08219 + 3 changed files). Compiler under test: `build-snap-T476a/build/axiomc2.exe`, built in the snapshot with `python tools/build_axiomc.py --out build`. BUILD-AXIOMC OK and FIXED-POINT (O1) OK (axiomc2 == axiomc3, sha256 c580903c...). Some runs used the snapshot's `axiomc1.exe` while axiomc2 was still building, and are marked below. The compiler sources are unchanged by this task.

### 1. Diff and `taskctl changes`
- `taskctl.py changes T476a` stages only `_workspaces/baseline-failures.txt`, `_workspaces/reports/T476a-report.md` and `tests/abi/win64_simd/win64_vec_abi_lir.ax`. There is no REFUSED line. The only ignored line is the report's `STATUS: COMPLETE` line, which has no round number. Note for the format: the report's last line is `STATUS: COMPLETE`, not `STATUS: COMPLETE round=<n>`.
- `git diff HEAD` in the snapshot for the `.ax` file is exactly `+@target_feature("avx2")` above `fn call_chain`. The `.test` file is not in the diff, so its expectations are unchanged.
- The baseline diff removes only the "Admitted 2026-12-09" block (3 comment lines, 1 blank line and the id `abi/win64_simd/win64_vec_abi_lir.test`).
- `tests/selfhost/generated-files.txt` shows as modified in the snapshot. It comes from the main tree's mid-edit state and is not in the task's change set (`changes` does not list it). It is not a finding.

### 2. `tests/abi`
- `axtest.py --compiler build/axiomc1.exe -j 2 abi` gave TOTAL 147 PASS 147 FAIL 0 (axiomc1).
- `axtest.py --compiler build/axiomc2.exe -j 1 abi run/simd` gave TOTAL 180 PASS 180 FAIL 0 SKIP 0 XFAIL 0 (axiomc2). This includes `abi/win64_simd/win64_vec_abi_lir.test`.

### 3. Mutation
I removed the attribute in the snapshot copy only: `sed` deleted the `@target_feature("avx2")` line above `fn call_chain`. Then `axtest.py --compiler build/axiomc1.exe -j 1 abi/win64_simd` gave FAIL: `exit code 1, expected 0; error[AX_TARGET_FEATURE_MISMATCH] ... win64_vec_abi_lir.ax:34:5 pass_ret_v256(b, b)` (TOTAL 1 PASS 0 FAIL 1). I restored the file and `git diff HEAD --stat` shows the one-line insertion again.

### 4. Other `@target_feature` tests
`grep -rl target_feature tests --include=*.ax` outside `selfhost` lists tests in `abi/win64_simd`, `lir/simd`, `lir/simd_sse41`, `run/simd/{sse41_native,v256_split}` and `ui/simd/target_feature`.
- `axtest.py --compiler build/axiomc1.exe -j 2 lir/simd lir/simd_sse41 run/simd ui/simd/target_feature` gave TOTAL 55 PASS 55 FAIL 0 (axiomc1).
- `axtest.py --compiler build/axiomc2.exe -j 1 abi/win64_simd lir/simd lir/simd_sse41 ui/simd/target_feature` gave TOTAL 17 PASS 17 FAIL 0 (axiomc2).
- The `run/simd` native legs all passed with axiomc2, in the 180-test run in section 2.

### 5. CI check, archcheck, smoke
- `python tools/ci_hosted.py --check` printed `CI-HOSTED CHECK OK`.
- `python tools/archcheck.py` printed `archcheck: 260 files scanned, 0 violations`.
- `taskgate.py` with axiomc1 had run for over 30 minutes without output. Its smoke draw included a selfhost fixed-point oracle that rebuilds the bundle, which takes about 15 minutes per stage. I killed only my own process tree (PID 12248 and its children) and ran the scope directly.
- Smoke, run directly: `axtest.py --smoke --seed 3 --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal --baseline _workspaces/baseline-failures.txt -j 2` gave `BASELINE OK`, TOTAL 59 PASS 59 FAIL 0 SKIP 0 XFAIL 0. The always-included cases `run/str/hello.ax`, `ui/typeck/type_unknown.ax` and `diff/002-arithmetic.ax` are in it. The smoke draw has one pick per top-level group.
- The smoke printed `WEAK-NATIVE 3`. None of the 3 is a test this task added or changed, because the only changed test is an `inspect --emit=lir` test with no native leg. It is unrelated to this task.
- Affected set (derivation): the change set is one test source plus the baseline file, and the `.ax` is referenced only by its own `.test`. So the affected set is `abi/win64_simd` plus every other test that uses `@target_feature`, as listed in section 4.
- Native-evidence step 4a: N/A. The task's only changed test is an LIR-inspect test (`cmd: inspect --emit=lir`, exit 0, `stdout-contains` lines), which runs no native leg. The mutation in section 3 proves the test is live.

### 6. Baseline
No test failed in any run, so every failing id is inside the baseline (the set is empty). The removal of `abi/win64_simd/win64_vec_abi_lir.test` from `_workspaces/baseline-failures.txt` is justified: the test passes with axiomc2 and with axiomc1.

### 7. Boundary cross-check (adversarial)
Ad hoc, in a scratch copy under the snapshot that I deleted afterwards: `call_chain` with `@target_feature("avx")` while `pass_ret_v256` requires `avx2` gives `error[AX_TARGET_FEATURE_MISMATCH]` at the `pass_ret_v256(b, b)` call, as the avx2 rule requires. The fix is therefore not satisfied by any feature on the caller. I added no file to the repo. The existing `ui/simd/target_feature` tests already cover the guard rules, and they pass.

### Spec check
Behaviour matches SPEC-44 (call-site feature rule, T476). The `.test` expectations are unchanged. No new diagnostics. There is no `BOOTSTRAP-SHORTCUT`. The shared-file check is clean: `tools/axtest.py`, CMakeLists.txt and the CI scripts are untouched.

## Files changed
- _workspaces/reports/T476a-qa.md

### Follow-ups
- None. For the orchestrator: `taskgate` buffers its output until it ends and picked a selfhost fixed-point test in its smoke draw, so a snapshot gate can pass 30 minutes without printing anything.

VERDICT: PASS round=0
