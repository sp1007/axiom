# T799q QA

## Round 0

### Mechanical results (read from `_workspaces/artifacts/T799q-qa0*.log`, not repeated)
- The logs belong to this change set: `build-snap-T799q/build/axiomc2.exe` sha256 `fa515489f53e83d2...` matches the build, cross and summary logs; the snapshot's `target_linux.ax` equals the main tree's.
- `FIXED-POINT (O1) OK`, cross build OK (97.2 s wall), gate 241/241 PASS, memgate PASS, Ubuntu/Windows host comparison 1/1 PASS. The task report records `STAGE0-GUARD OK`, archcheck clean and the `--force` build.

### Review of the diff of `compiler/driver/target_linux.ax`
No behaviour change found.
- First match wins: `LxNames` keeps the lowest symbol index; `LxItems` inserts in the old pre-order (item, members, next) and never overwrites.
- Symbols defined during `linux_prepare_object` (`__ax_linux_exit$rt`, `KERNEL32.dll$` alias, `axiom_panic`) are added to the index. Defined symbols are never renamed; no symbol is appended; `has_panic` is still computed before the loop.
- `judged`: every path after the mark depends only on the symbol (name, items), except the report, which returns at once. The first error is therefore unchanged.
- Symbol id 0 or out of range returns null before `number` is computed.
- Both tables are at most half full; an object without symbols gets 64 empty slots.

### Adversarial programs (old = `build-snap-fullrun-17`, new = `build-snap-T799q`, `--target x86_64-linux`)
Exit code, output and image (where one is written) were equal in every case:
- two unsupported std features used in several functions, in both orders;
- a foreign function used many times beside a second one;
- user functions named `GetTickCount`, `ExitProcess`, `thread_yield` (image `4787717e8405`), checked division with a static (`38f55854a227`);
- a method with the same name as a std function;
- freestanding and hosted `@panic_handler` programs (both compilers refuse them identically);
- function values in static tables and `[f; n]`, which reach `linux_check_object` itself: one error, same place.

### New scaling shape
`typeck_scaling.py --shape linux`: old compiler FAIL, ratios 17.04, 18.67, 21.91 (`obj_final` 4000: 53 to 57 s); new compiler OK, ratio 3.16 (0.063 s).

### Native evidence
The task adds no natively executed test; its evidence is the ratio check above, shown to fail on the old compiler.

### Tests added
`perf/typeck_scaling/qa_linux_first_error`: two programs refused by the pass over the object; checks the feature, the place and that exactly one error is reported and no file is written. PASS with the new compiler; the old compiler prints `OK` for both cases too.

### Findings
None.

### Follow-ups (not caused by this task)
- A `@panic_handler` declared `-> never` with a `while true {}` body is refused with `AX_VERIFY_UNINIT_USE: return place _0 is uninitialized` by both compilers (hosted `x86_64-linux` build). Worth a look by the architect.

## Files changed
- tests/perf/typeck_scaling/qa_linux_first_error.py
- tests/perf/typeck_scaling/qa_linux_first_error.test
- _workspaces/reports/T799q-qa.md

## Verdict

VERDICT: PASS round=0
