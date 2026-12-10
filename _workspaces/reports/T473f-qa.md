# T473f QA report — native evidence for `opt/const_fold_run.ax`

## Round 0

Gate run inside `build-snap-T473f` (HEAD 51947b91 + the 8 task files, bundles regenerated). Compiler under test:
`build/axiomc2.exe` (built in the snapshot); `build/axiom0.exe` used as the golden oracle. `-j 2` throughout.

### Change set (`taskctl.py changes T473f`)
Eight files staged, nothing REFUSED: `tests/opt/const_fold_run.ax`, `tests/selfhost/opt/gen_opt_tests.py`,
`tests/selfhost/driver/gen_driver_tests.py`, five goldens under `tests/selfhost/goldens/`. No change to
`tools/axtest.py`, CMake, `diag/codes.def`, `driver/pipeline.c`, `bootstrap/axiom0` or generated bundles (not listed).
The snapshot copies of the changed files are byte-identical to the main tree (`diff -rq`).

### 1. Native evidence (step 4a)
- Program: `if a + b == 42 { return 42; } return 1;` with `// flags: -O1` and `// exit: 42`. Shape unchanged.
- `axtest --compiler build/axiomc2.exe --build-dir build --no-cache -v opt/const_fold_run diff/opt/const_fold`:
  `opt/const_fold_run [interp] PASS`, `[native] PASS`, `diff/opt/const_fold [diff] PASS`, `WEAK-NATIVE 0`, `TOTAL 3 PASS 3`.
  The test pins `flags: -O1`, so its native leg is the native-O1 leg.
- Manual cross-mode check, exit code of the produced executable and of `run --interp`:

  | compiler | native -O0 | native -O1 | interp |
  |---|---|---|---|
  | axiom0 | 42 | 42 | 42 |
  | axiomc2 | 42 | 42 | 42 |

- Mutation, snapshot only, restored afterwards (`diff` against the main tree is empty):
  - `// exit: 42` -> `// exit: 43`: `FAIL opt/const_fold_run.ax [interp]: exit code 42, expected 43` and
    `[native]: exit code 42, expected 43`.
  - `return 42;` -> `return 7;`: `[interp]` and `[native]` both FAIL with `exit code 7, expected 42`. The diff test
    still passes there, as expected, because it only checks interp/native agreement.
  The native leg is live.
- Test prints nothing, so there is no stdout parity to check.

### 2. Golden verification (all five patched goldens)
Method: decode each golden's blobs, write the embedded source to a temp file, run `axiom0 inspect --emit=<kind>`, and
compare byte for byte (whitespace-trimmed).

| golden | blob | result |
|---|---|---|
| `interp_opt/qa_interp_opt_diff_mir_a` | lowered MIR | identical to `inspect --emit=mir` |
| `interp_opt/qa_interp_opt_diff_mir_b` | lowered MIR | identical |
| `interp_opt/qa_interp_opt_diff_run_b` | source, `exits[0]` | source is the new file, `exits[0] = 42` (run, interp and native, returns 42) |
| `backend/qa_backend_diff_lir_b` | LIR | identical to `inspect --emit=lir` |
| `backend/qa_backend_diff_mi_mc_b` | MI | identical to `inspect --emit=mi` |
| `backend/qa_backend_diff_mi_mc_b` | MC hex | NOT identical to current axiom0 (see below) |

Also: bundles produced by `gen_interp_opt_tests.py --refresh-goldens --axiom0 build/axiom0.exe` (fresh from axiom0) are
byte-identical to the bundles produced from the committed goldens, so the interp_opt goldens are fully consistent with
axiom0. (`--refresh-goldens` does not write goldens; it only generates the bundle from live axiom0 output, which is
what the comparison used.)

#### The hand-patched MC immediate: does it hide a real divergence?
No, and the task did not introduce it.
- The HEAD version of the MC golden for `const_fold_run.ax` already differed from the current axiom0 MC output of the
  HEAD file (517 vs 925 hex tokens: current axiom0 emits callee-saved `push`/`pop` and a different frame/regalloc). The
  patch changes exactly one token (`00` -> `2a`, the `49 bb` imm64 of `return 42`); the MI blob changes exactly one
  token (`mov rax, 0` -> `mov rax, 42`).
- Measured over the whole golden: 60 of 65 entries of `qa_backend_diff_mi_mc_b` and 2 of 3 of `..._mi_mc_a` have an MC
  blob that differs from current axiom0, while every MI blob (65 + 3) matches. So the MC goldens are systemically stale
  (axiom0 register allocation / prologue changed after they were captured). Every stale entry has the same line count.
- The only consumer of the MC blob is `harness_backend_diff_mi_mc.ax.in` (lines 564/692): it uses `count_newlines`
  of the golden as the expected function count and then checks the actual output for hex format, the `55 48 89 e5`
  prologue prefix and the `5d c3` epilogue. The bytes of the golden are never compared. The current axiom0 output
  also ends in `5d c3`. So the patch is harmless and the staleness is a pre-existing, task-independent condition. It is
  reported as a follow-up, not a FAIL.

### 3. Generator and bundle checks
- `python tools/gen_selfhost_bundles.py --check`: `bundles check: 47 generator(s), 163 file(s)` clean (run twice,
  before and after my golden experiments; the generators were re-run without `--axiom0` afterwards so the bundles match
  the committed goldens again). That covers every generator's `--check`.
- Individual `--check` for `gen_opt_tests.py`, `gen_interp_opt_tests.py`, `gen_driver_tests.py`,
  `gen_backend_tests.py`: all `up to date`, rc 0.

### 4. Task gate
`python tools/taskgate.py --task T473f --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal
-j 2 --no-cache --json-out _workspaces/artifacts/taskgate-T473f-qa.json` (inside the snapshot):
- exit 0, `TOTAL 75 PASS 75 FAIL 0 SKIP 0 XFAIL 0`, `BASELINE OK`, failing ids none, `archcheck: clean (270 files
  scanned, 0 violations)`, smoke-check OK, `WEAK-NATIVE: 0 in the run; 0 in the task's own/changed tests`,
  cache `CACHED 0 ... mismatch none`. Wall time 2553 s (driver full native alone 2037 s).
- Planned: 45 ids = own 1, affected 11 (incl. my 2 added tests), smoke 35 (dedup). Affected-set derivation as printed:
  `opt/const_fold_run` and `diff/opt/const_fold` by exact dependency; selfhost `driver` (4 ids) and `opt` (3 ids) because
  `gen_driver_tests.py` / `gen_opt_tests.py` live in those test directories.
- `UNMATCHED`: the five goldens under `tests/selfhost/goldens/` (see Follow-ups 1). Because of that, `interp_opt` and
  `backend` were NOT in the affected set, so I ran them explicitly:
  `axtest -j 2 --no-cache -v --exclude-requires axiom0-internal selfhost/interp_opt selfhost/backend` ->
  `TOTAL 13 PASS 13 FAIL 0 SKIP 0 XFAIL 0`, `WEAK-NATIVE 0`.
- Smoke seed 3233048931 (always: `run/str/hello.ax` Xin chao, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax`),
  one pick per top-level group (33 groups). No `UNRESOLVED`, no `DEFERRED`, no timeouts.

### 5. Adversarial tests added (step 5)
Both pass in interp and native-O1 with distinct exact exit codes, which exercises the paths the task did not: the
not-taken branch of a folded comparison and a nested fold.
- `tests/opt/qa_const_fold_false_branch.ax`: `a + b == 43` is folded to false; expects `exit: 17` (the fall-through).
- `tests/opt/qa_const_fold_nested.ax`: `c = a * b` folded to 42, `c - 42 == 0` true, inner `a + b == 14` false; expects
  `exit: 23`.
(Both were picked up by the taskgate above as changed test files, rule `test: changed test file`, and PASS.)

### Findings
None. Scope check (R7) n/a (no C), mode check OK (default interp+native; no mode restriction), shared-file check OK.

### Follow-ups (for the architect)
1. `tools/axtest_affected.py` does not map `tests/selfhost/goldens/<area>/*.json` to selfhost group `<area>`
   (taskgate listed all five as "unmatched"; `interp_opt` and `backend` were skipped). Confirms the implementer's note.
2. Stale MC goldens: 60/65 entries of `tests/selfhost/goldens/backend/qa_backend_diff_mi_mc_b.json` (and 2/3 of `_a`)
   differ from current `axiom0 inspect --emit=mc`; only the line count is consumed. Either regenerate them or make the
   harness stop pretending to carry exact bytes. Also 2 stale LIR blobs in `qa_backend_diff_lir_b.json`
   (`tests/run/native_const/identical_tables.ax`, `qa_table_str_empty_and_multitables.ax`), unrelated to this task and
   not observed by any failing test.
3. Goldens are only editable by hand or by a script: neither `--refresh-goldens` nor `--axiom0` writes them
   (`save_golden_fixture` is unused by those two generators), so a regeneration path would help.

## Files changed
- tests/opt/qa_const_fold_false_branch.ax
- tests/opt/qa_const_fold_nested.ax

VERDICT: PASS round=0
