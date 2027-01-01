# T798d QA round 0

Gate in snapshot `build-snap-T798d` (Linux, `-j 2`, compiler `../build/axiomc2` from main tree; snapshot has no own built compiler, no compiler/std code changed by this task):

- taskgate exit 0: `TOTAL 62 PASS 62 FAIL 0 SKIP 0`, BASELINE OK, WEAK-NATIVE 0, archcheck clean inside gate; memgate not run by taskgate (change set touches neither `compiler/` nor `std/`), run separately: MEMGATE PASS 5 workloads.
- targeted `tools/reachcheck` `--no-cache`: TOTAL 8 PASS 8 FAIL 0 SKIP 0, WEAK-NATIVE 0.
- smoke: TOTAL 60 PASS 55 FAIL 0 SKIP 5 windows-only (not PASS), WEAK-NATIVE 1.
- archcheck: 534 files, 0 violations. `axiom0_parse_check --root build-snap-T798d`: AXIOM0-PARSE OK.
- harness: 3 pre-existing problems (T559y/T559z no Acceptance, core.hooksPath `/dev/null`).
- `taskctl changes T798d`: exit 0, stages exactly the task files (board moves of T798a/T798d refused per report; accept `--allow-unlisted`).
- `taskctl validate`: OK (1093 tasks); `lint` OK for all 11 new connect tasks.
- reachcheck on snapshot tree: `115/235 compiler files reached by use (295555/452649 lines); 120 unreached (157094 lines), 120 allowlist entries`, 604 dead public entry points (information only), `reachcheck: OK`, exit 0.

Adversarial (in snapshot, restored byte-identical after each):
- allowlist entry repointed to done task T001 → exit 1, names finished task.
- allowlist entry removed → exit 1, module not reached and not listed.
- new unused module `compiler/qa_probe/mod.ax` → exit 1.
- restored tree → exit 0, allowlist byte-identical.

Mutation: expected stdout `reachcheck: OK` → `reachcheck: MUTATED` in `tree_is_owned.test` → FAIL 1/1; restored byte-identical → PASS.

Not verified: Windows leg / real CI jobs (reachcheck step added to both, CI decides), `axiom0 build` on bundle (no compiler code changed), self-build memory fit of connecting commands (owned by T821–T826/T882), triage of 604 dead entry points.

VERDICT: PASS round=0
