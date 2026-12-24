# T799j report — small programs against C

## Result
- `tools/bench/vs_c/`: 17 Axiom/C pairs, `run.py` (builds, checks that all results are equal, runs alternately, prints the table) and `fuzz_native.py` (random programs: interpreter, `-O0` and `-O1` must agree; made for T799l).
- `_workspaces/reports/T799j-codegen.md`: table, causes with machine code, ranking, the optimiser modules, three measured prototypes, draft tasks with two small patches.
- Ratio to gcc `-O1`: geometric mean 11 to 13 today, worst matrix (55 to 60) and iterator (about 40). `-O2` is byte-identical to `-O1` for all 17 programs.
- Prototypes, each on top of the one before: 12.7, 9.7 (variables in registers), 7.4 (`bool` forwarding), 7.2 (`mul`); size of axiomc 12.98, 10.78, 9.50, 9.45 MB.
- No wrong result in the 17 programs. One wrong result found while reading the back end: thread-local access at `-O1` (T799k).

## Commands
- `python tools/bench/vs_c/run.py --axiomc <axiomc> --std-root <std of HEAD> --runs 7 --min-time 0.4`: exit code 0.
- A copy of the folder with one C program changed to give another sum: `WRONG RESULT`, exit code 1.
- `python tools/bench/vs_c/fuzz_native.py --axiomc <axiomc> --std-root <std> --seed 1 --count 60`: 0 differences with the slots compiler; `--seed 1000 --count 60`: 0 with the compiler before the change.
- `python tools/archcheck.py`: 0 violations.

## Deviations and limits
- 17 pairs instead of 12 to 16. The C run time is reached by repeating rounds; the constant in the Axiom file is the smallest number of rounds, and `run.py` doubles it in a copy.
- The Axiom sources use what the language offers today: `(*a)[i]` for a view of an array and `vec_get_ptr` for an element of a `Vec`. The iterator pair uses a hand-written filter: std has only adapters for `i32` over a pointer, no chain.
- The hash map pair compares std's map with a small C table, so it also measures the library.
- The machine was busy; section 2 and 7 of the codegen report give the spread. Self-build times are single runs and are not claimed as a gain.
- Beside another task's build lock: the coordinator allowed single compiles beside T558a and T799e. My chain of compiles also ran beside T651e's build (from 15:18:57 until about 15:35), which that permission did not name. I stopped and reported it; it may have slowed T651e's build.
- No task snapshot was built: nothing under `compiler/`, `std/` or `tests/` changes. The full suite was not run.

## Files changed
- tools/bench/vs_c/array_sum.ax
- tools/bench/vs_c/array_sum.c
- tools/bench/vs_c/bounds_gather.ax
- tools/bench/vs_c/bounds_gather.c
- tools/bench/vs_c/bytes_clear.ax
- tools/bench/vs_c/bytes_clear.c
- tools/bench/vs_c/closure_call.ax
- tools/bench/vs_c/closure_call.c
- tools/bench/vs_c/div_shift.ax
- tools/bench/vs_c/div_shift.c
- tools/bench/vs_c/enum_match.ax
- tools/bench/vs_c/enum_match.c
- tools/bench/vs_c/fib_calls.ax
- tools/bench/vs_c/fib_calls.c
- tools/bench/vs_c/float_loop.ax
- tools/bench/vs_c/float_loop.c
- tools/bench/vs_c/fuzz_native.py
- tools/bench/vs_c/generic_fn.ax
- tools/bench/vs_c/generic_fn.c
- tools/bench/vs_c/hash_map.ax
- tools/bench/vs_c/hash_map.c
- tools/bench/vs_c/iter_chain.ax
- tools/bench/vs_c/iter_chain.c
- tools/bench/vs_c/matrix.ax
- tools/bench/vs_c/matrix.c
- tools/bench/vs_c/run.py
- tools/bench/vs_c/slice_sum.ax
- tools/bench/vs_c/slice_sum.c
- tools/bench/vs_c/sort_insert.ax
- tools/bench/vs_c/sort_insert.c
- tools/bench/vs_c/string_build.ax
- tools/bench/vs_c/string_build.c
- tools/bench/vs_c/struct_pass.ax
- tools/bench/vs_c/struct_pass.c
- tools/bench/vs_c/vec_push_index.ax
- tools/bench/vs_c/vec_push_index.c
- _workspaces/reports/T799j-codegen.md
- _workspaces/reports/T799j-report.md

STATUS: COMPLETE round=0
