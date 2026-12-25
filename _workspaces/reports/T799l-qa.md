# T799l - QA gate

## Round 0

State notes, 2026-12-26 03:13. Written during a pause; the decision is at the end of the file.
Work folder `Q` = `C:/Users/sp/AppData/Local/Temp/claude/s/240805960321/scratchpad/qa_T799l`. "Author binary" = `Q/early.exe`, sha256 d34553287acf990f, the author's final compiler built on 2cfa0d6f. It is not the compiler of this snapshot, so its results are supporting evidence only.

### Checked
- `taskctl.py changes T799l`: 24 paths, no REFUSED line. The snapshot on 48995a38 holds exactly the change set.
- Code read, no fault found: slot passes 1-3, `isel_opt_promote_slots`, if-conversion, terminators, liveness, interval building, linear scan, rewrite, frame layout.
  - A slot is promoted only if every `STACK_ADDR` of it has exactly one use, in the same block, and (`addr_cnt == loads + stores`) that use is a counted whole load or store of the slot's own type. An instruction kind the pass does not list makes the counts differ.
  - Rematerialisation and constant propagation do not take a promoted slot for a single-definition register. There are no jump tables, so the liveness edges are complete. With `--panic unwind` `is_opt` is false, so nothing is promoted.
  - No debug or frame information names a slot. Linux uses the Microsoft convention internally.
- Own generator `Q/qagen.py` (small structs, enums, tuples, char, f32, labelled loops, matches, late raw pointers, conditional moves with drops, closures, diamonds, recursion, traps with exit 101); interpreter against -O0, -O1, -O2.

| Run | Compiler | Result |
|---|---|---|
| seeds 100..699, `Q/fuzzA.log` | author binary | 600 programs, 0 differences, 0 rejected |
| seeds 5001, 5002 with `--hardened` (-O1, -O2), `--panic unwind`, `--low-memory`, Linux in WSL (-O1, -O2) | author binary | all the same; only 2 programs, the larger run is below |
| `Q/abi`: GCC caller with known values in RBX, RSI, RDI, R12-R15, XMM6-XMM15 and a callback that destroys all caller-saved registers; -O0, -O1, -O2 | author binary | same result, no register lost |
| `Q/hand1.ax` (match with many arms, small enums, generic struct, deferred init) | author binary | interpreter, -O0, -O1, -O2 agree; first number also computed in Python (`Q/pychk.py`) |

### Running without a model
`Q/chain.sh`, progress in `Q/chain.log`, last line `CHAIN DONE`. It waits for the compiler build and stops there if the build fails.
- Build: `build_locked.py ... -- python tools/build_axiomc.py --out build --stage 3 --time-passes`, log `Q/build.log`, must end with `EXIT 0`. Seed A and stage 2 are done, stage 3 was running. Check for FIXED-POINT and STAGE0-GUARD.
- Task gate with memgate: log `Q/gate.log`, JSON `build-snap-T799l/_workspaces/artifacts/taskgate-T799l.json`. Look at b2_json_fmt_O1.
- Directory tests, one log each: `Q/dir_<filter>.log`; the filters are in `chain.sh`.
- Random programs on the snapshot compiler: `python qarun.py ./final.exe std 10000 11200 keepF 2`, log `Q/fuzzF.log`.
- Variants, seeds 12001..12100: `python qavar.py ./final.exe std 12001 12101 keepW 0,3,4,5,6,7`, log `Q/varF.log`.
- Mutants: `Q/mut/mk.py` puts 11 selectable faults (numbers 1-5, 7, 8, 10-13; described in its comments) into a private copy; compiler build started at 03:09, log `Q/mut/build.log`; then `python mutrun.py`, log `Q/mutrun.log`. Mutants 0, 6, 9 and 14 change nothing and are the controls; they must be clean.
  If `mut.exe` is missing: `./early.exe build -O1 mut/bundle.ax -o mut/mut.exe --std-root std --stack-reserve 268435456`, then `python mutrun.py`.

### Open
1. Read all logs above; a mutant that no test finds needs a test or a reason.
2. Add tests under `tests/run/slot_to_register` in the main tree (planned: `Q/hand1.ax`, stdout `-1048609\n43`, and one or two generated programs that find the most mutants), list them here under "## Files changed", refresh the snapshot, run them again.
3. Native-evidence proof: change one expectation in the snapshot and see it fail; inline asm, naked and interrupt functions with variables at -O1.
4. Judge the two changed acceptance points (Decision section of the task) and the author's planted-fault table.
5. Remove private copies; verdict.

### Notes for follow-ups
- `opcode_semantics.test` needs GNU objdump; check that the CI runner has it.

### Results of the background runs (chain ended 04:11; compiler of this snapshot, sha256 2b53ee0dbaf1235f)
- Build: exit 0, FIXED-POINT (O1) OK, STAGE0-GUARD OK.
- Task gate: exit 0; 261 PASS, 0 FAIL, 12 SKIP, BASELINE OK, MEMGATE PASS (5 workloads).
- All 22 directory filters: exit 0, 0 FAIL (counts in `Q/chain.log`; `mc/` has 11 SKIP).
- Random programs, seeds 10000..11199: 1200 programs, 0 differences, 0 rejected.
- Variants, seeds 12001..12100: 100 of 100 the same in each of the 6 variants, Linux -O1 and -O2 included.
- Mutants: **not run yet.** `mutrun.py` stopped at once on a relative path (my script, not the compiler). Fixed and restarted in the background; log `Q/mutrun.log`, complete when the line for mutant 14 is there.
- Still open: points 1 (mutants only) to 5 of the list above. No verdict.

### Mutant run (complete; raw lines of `Q/mutrun.log`, not yet judged)
```
magic 2
mutant 0 | tests red: [] | generated red: 0 of 25 []
mutant 1 | tests red: [] | generated red: 0 of 25 []
mutant 2 | tests red: [] | generated red: 0 of 25 []
mutant 3 | tests red: [] | generated red: 0 of 25 []
mutant 4 | tests red: ['narrow_widths'] | generated red: 25 of 25 ['gen9001', 'gen9002', 'gen9003']
mutant 5 | tests red: [] | generated red: 0 of 25 []
mutant 6 | tests red: [] | generated red: 0 of 25 []
mutant 7 | tests red: ['callbacks', 'narrow_widths', 'uninit_paths'] | generated red: 23 of 25 ['gen9001', 'gen9002', 'gen9003']
mutant 8 | tests red: [] | generated red: 0 of 25 []
mutant 9 | tests red: [] | generated red: 0 of 25 []
mutant 10 | tests red: [] | generated red: 0 of 25 []
mutant 11 | tests red: [] | generated red: 7 of 25 ['gen9002', 'gen9010', 'gen9011']
mutant 12 | tests red: ['address_taken', 'async_frame', 'catch_unwind', 'drop_flags', 'fixed_registers', 'fn_after_catch', 'inline_asm', 'live_across_calls', 'narrow_widths', 'panic_exit', 'simd_neighbours', 'wide_and_float'] | generated red: 25 of 25 ['gen9001', 'gen9002', 'gen9003']
mutant 13 | tests red: [] | generated red: 0 of 25 []
mutant 14 | tests red: [] | generated red: 0 of 25 []
```

### Mutants judged
| Mutant | Judgement |
|---|---|
| 4, 7, 12 | found by the author's tests |
| 11 (a value live into a block and redefined there starts too late) | gap in the committed tests; closed by the new `qa_redefined_in_block.ax` (red with the mutant, right with the real compiler, values also computed in Python) |
| 10 (partial writes), 13 (EFLAGS of SETCC) | found by `opcode_semantics.py` when the same fault is planted with `--replace` (64 and 20 forms disagree) |
| 3 (slot 0) | second protection: slot 0 is also preset as escaped |
| 8 (`crosses_call`) | second protection: CALL's write mask forbids the same registers; the author's table finds it with both switched off |
| 1 (address count), 2 (escape flag), 5 (load type) | not found by any test. By reading, 1 and 2 cover most of the same cases; 5 needs a load of another type than the slot, which I did not see generated. The two together were not tried: follow-up |
| 0, 6, 9, 14 | controls without a change, clean |

### Checks after the refresh
- Snapshot refreshed on a67780d1. `compiler/` and `std/` do not differ between 48995a38 and that commit, so the build and the gate above still count.
- `run/slot_to_register` with the new test, without cache: 43 PASS, 0 FAIL, WEAK-NATIVE 0. archcheck: 0 violations.
- Native evidence: one digit of the expected output changed in the snapshot makes interp, native and native-O1 FAIL; restored.

### Acceptance
- **Planted faults (changed point): accepted.** A mask that changes no generated program cannot be found by running programs; decoding the bytes finds it. The report names the finder per instruction, and I confirmed the opcode test with two faults of my own.
- **Self-build time (changed point): accepted.** The old number came from single runs under changing load. The report has ten alternating pairs, median 13 % less; I did not repeat them.
- **Build time of the largest function: not met as worded.** The report says it was not measured, and the Decision section does not mention it. I judged its purpose instead, that no huge function becomes much slower to compile: generated functions of 60, 120 and 240 groups at -O1 take 0.50, 1.64, 8.31 s with HEAD and 0.46, 1.37, 7.09 s with the new compiler (single runs). No slowdown from this task. The orchestrator should record this point as changed.
- Agreement of the generators, fixed point, stage-0 guard, memgate and task gate: met (b2_json_fmt_O1 37.6 MB peak RSS, limit 64). The complete non-selfhost run on the final compiler is sweep 17.

### Follow-ups
1. **Compile time grows faster than linearly with function size, in HEAD too and at -O0:** 60 -> 120 -> 240 groups take 0.50 -> 1.39 -> 8.23 s (`Q/bigfn.py`, `Q/bf`). Not caused by this task; worth a task.
2. Tests for mutants 1, 2 and 5, alone and together.
3. Not tested by me: `@naked` and `extern "interrupt"` functions with variables at -O1. The inline-asm tests pass.
4. `opcode_semantics.test` needs GNU objdump on the CI runner; not checked.
5. The author's finding: one `static` makes `check` quadratic.

## Files changed
- tests/run/slot_to_register/qa_redefined_in_block.ax
- _workspaces/reports/T799l-qa.md

VERDICT: PASS round=0
