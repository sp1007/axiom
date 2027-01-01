# T659d QA round 0

Gate in snapshot `build-snap-T659d` (Linux, `-j 2`, compiler `build/axiomc2`):

- taskgate exit 0: TOTAL 255 PASS 213 FAIL 0 SKIP 42, BASELINE OK, WEAK-NATIVE 0.
- memgate PASS 5 workloads (milestone M2).
- Targeted `driver/tls_cross_module run/concurrency/tls driver/dep_file --no-cache`: TOTAL 42 PASS 25 FAIL 0 SKIP 17 (windows-only), WEAK-NATIVE 0.
- Smoke: TOTAL 59 PASS 54 FAIL 0 SKIP 5 (windows-only).
- archcheck: 534 files, 0 violations. `axiom0_parse_check --root build-snap-T659d`: OK.
- harness: 3 pre-existing problems (T559y/T559z Acceptance, hooksPath).
- `taskctl changes T659d` refused only for other tasks' WIP under paths (`build.ax` T659b/T659c, `target_linux.ax` unlisted); accept needs `--allow-unlisted` and must not sweep them. Note `build.ax` also carries T659c hunks.

Adversarial (own project, snapshot compiler): two `@thread_local` statics in module `a` written from `main` — Windows target builds at -O1 (the link that used to fail), Linux runs printing `15`; entry as `src/main.ax` from project folder and `main.ax` from inside `src` both resolve; a lone file in `other/` of the project is not hijacked as the project entry (prints `42`).

Mutation: expected stdout `12 99 12` → `12 99 13` in the oracle makes `driver/tls_cross_module` FAIL; restored byte-identical, PASS again.

Not verified: running the Windows-target program and `low_memory_matrix.py … windows` reporting 0 wrong (no Windows host; Windows CI/reviewer decides), `axiom0 build` on the bundle. Linux-skipped tests are not PASS.

VERDICT: PASS round=0
