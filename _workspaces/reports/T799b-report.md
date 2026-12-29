# T799b — E18.8 — Small programs do not pay memory for std code that they never call

## Measurement first (HEAD 8f907d1, Linux, compiler sha256 9ed8269c, `build -O1 --mem-report examples/json_fmt/main.ax`)

Peak arenas 13748146 at the `build` sample; heap_peak 21961188; wall 0.61 s. Per-arena at the peak:
hir 9952064 (72 %), proj 2289246 (17 %), thir 864452, backend 361285, sess 281099, mir 0 (per-body arenas
already freed), lex/parse/resolve 0 (released at their stage boundaries, T783).

- The program loads 28 files (251524 source bytes, `sess.source_db` 252161). HIR is 9.95 MB for that:
  22658 `HirExpr` x 384 B = 8700672, 1605 `HirItem`, 5510 `HirType`. Only 91 MIR bodies are built, so most
  of the HIR/THIR belongs to std functions the program never reaches. A snapshot experiment that skipped
  typechecking every std body (not shipped) dropped the typeck sample 13146646 -> 12666116 and thir
  685612 -> 224052, i.e. about 480 KB is THIR work for std bodies; it also showed why that cut cannot ship
  from `compiler/types/check` alone: the ownership/unsafe stage (`compiler/own`, outside this task's paths)
  then reports false `AX_UNSAFE_REQUIRED` in std, so reachable-only checking needs the own stage to skip
  the same bodies. That is the follow-up if the HIR share itself must go.
- `proj` 2289246 is the std index: it keeps the text of every std file it read for module headers
  (std is 2164451 bytes in 150 files), loaded or not, plus probe/disk paths with the root prefix repeated
  per file — hence the growth with std and the dependence on the root path length. It is dead after the
  source stage: the index is a local of that stage, loaded texts are copied into `sess.source_db`,
  diagnostics copy their messages into the diag arena, and the manifest strings live in the manifest's
  own arena. This is the share this task removes.

## Change

`compiler/driver/pipeline.ax`: `pipe_release_project_arena`, called from the stage-boundary hook
`pipe_check_mem_limit` (first boundary past the source stage; the `--low-memory` discovery and unit
contexts reach it after source/parse respectively). It copies into `sess.arena` only what later phases
still read — each file's display and module path always; disk path and text when a dep file will hash
them at the end of the command (`dep_file_requested`, recorded in `pipeline_ctx_apply_opts`); a user
file's text in `--low-memory` mode, whose discovery context splits it into per-module units after this
boundary — then poisons (under `AXIOM_DEBUG_POISON_ARENA=1`) and destroys `ctx.proj.arena`.
`inspect` keeps the arena via `keep_frontend_arenas`, as with the other front-end arenas.

No cap or baseline number was raised. `tests/perf/memory/baseline.json`: the Linux section is lowered by
`memgate.py --corpus small --update-baseline` to the measured numbers; the shared (Windows) `b2` arena
number is lowered back from the temporary 13979856 to the pre-raise 13644037, as the ADR-0064 amendment
required. The shared Windows heap/RSS numbers are not re-recorded from Linux; they drop by the same
project-arena share at the next Windows recording. ADR-0064 amendment resolution recorded.

New test `tests/perf/memory/std_index_release/`: proj is 0 at every stage after `source` and the peak is
under 13644037; a ~400 KB unused std module adds 12 arena bytes (bound 8192); the same std tree under a
short and a long `--std-root` gives the identical peak (11459939 == 11459939); `--dep-file` still hashes
`std/fs/fs.ax`; poisoned release is byte-identical.

## Numbers after (compiler sha256 13c20111, FIXED-POINT (O1) OK)

- `b2_json_fmt_O1`: arenas 13748146 -> 11459935 (-2288211, -16.6 %; memgate recording 11460025, the
  difference is the output path), heap_peak 21961188 -> 19247614, rss 25.8 -> 23.3 MB. Against the
  present shared baseline 13979856 that is 18.0 % headroom (acceptance: at least 3 %); against the
  pre-raise 13644037 it is 16.0 % under. Output byte-identical (sha256 1db13f46... before and after,
  also `--low-memory` and poisoned).
- memgate small corpus PASS, all numbers lowered or unchanged: b1 arenas 140439 -> 134790,
  b3 18493120 -> 18181423 (heap_peak 47980694 -> 47608769), b4 8676689 -> 8551875
  (heap_peak 28254008 -> 28068978).
- Compile time: json_fmt wall 0.61 s before, min 0.445 s of 5 after; wc min 0.404 s of 5 after;
  self-build stage walls 81.20/78.96/79.22 s before, 74.97/80.78/76.74 s after (same within noise),
  peak_ws 877.1/864.1/861.8 MB before, 877.7/852.6/852.7 MB after.

## Verification (snapshot build-snap-T799b)

- `build_axiomc.py --stage 3 --force --seed build/axiomc2`: FIXED-POINT (O1) OK, sha256 13c20111.
- Targeted: `axtest.py perf/memory --exclude-requires axiom0-internal -j 2` TOTAL 24 PASS 21 FAIL 0
  SKIP 3 (includes the new std_index_release test, also run alone `--no-cache`: PASS).
- `axtest.py dep_file low_memory low-memory --exclude-requires axiom0-internal -j 2` TOTAL 24 PASS 21
  FAIL 0 SKIP 3. Smoke TOTAL 56 PASS 51 FAIL 0 SKIP 5. archcheck 296 files, 0 violations.
  harness_check OK.
- `check`, `run` (interp, prints the formatted JSON), `build --low-memory` (byte-identical output) and
  `inspect --emit=hir` on json_fmt/hello all exit 0 with the new compiler.

## Follow-up for the architect

Reachable-only THIR/ownership work for loaded-but-unreached std functions (about 480 KB of THIR at b2,
and the 9.95 MB HIR itself) needs `compiler/own` (and HIR lowering) in scope; from `compiler/types/check`
alone it produces false unsafe diagnostics, as measured above. Unloaded std code now costs nothing after
parsing, which is what made the ratchet fail.

## Fix round 1 (QA FAIL round 0, architect unblock)

The only QA finding: `run/mem_report/mem_report.test` `check_monotone` asserted arenas never
decrease between stages, which the proj-arena release legitimately breaks (hello: source 13492
with proj=5992, lex 7768 with proj=0). Architect extended `paths:` with `tests/run/mem_report`.
`check_mem_report.py` now asserts the designed invariant instead: proj is positive on the
`source` line and exactly 0 on every later line (a surviving proj fails), the non-proj arenas
never decrease at any step (so the total may drop only at source→lex, by at most the released
proj bytes; a drop beyond that, or at any other step, fails), and lexing must grow the non-proj
arenas. Mutation-checked against synthetic rows: the legitimate release passes; proj surviving
past source, a decrease at a later stage, a source→lex drop beyond the proj bytes, and proj=0
already at source all fail. No compiler code changed in this round; the QA test
`std_index_release_qa` is kept as added.

Verified in snapshot `build-snap-T799b` (refreshed, compiler `build/axiomc2`):
- `axtest.py -j 2 --no-cache --exclude-requires axiom0-internal run/mem_report perf/memory`:
  TOTAL 29 PASS 25 FAIL 0 SKIP 4.
- `axtest.py dep_file low_memory low-memory --exclude-requires axiom0-internal -j 2`:
  TOTAL 24 PASS 21 FAIL 0 SKIP 3.
- Smoke TOTAL 58 PASS 53 FAIL 0 SKIP 5. archcheck 296 files, 0 violations.

## Files changed
- compiler/driver/pipeline.ax
- spec/decisions/ADR-0064-compiler-memory-budget-streaming-pipeline.md
- tests/perf/memory/baseline.json
- tests/perf/memory/std_index_release/check_std_index_release.py
- tests/perf/memory/std_index_release/std_index_release.test
- tests/perf/memory/std_index_release_qa/check_std_index_release_qa.py
- tests/perf/memory/std_index_release_qa/std_index_release_qa.test
- tests/run/mem_report/check_mem_report.py
- _workspaces/reports/T799b-report.md

STATUS: COMPLETE round=1
