# T558k QA report

## Round 0
Snapshot `build-snap-T558k` (HEAD `6aaccf8f` + this task). `taskctl.py changes T558k`: no `REFUSED` line. `pipeline.ax` in the snapshot equals the main tree; the diff is the one 12-line hunk.

Binaries:
- **New:** snapshot `build/axiomc2.exe`, sha256 `f1c2eea0...`. Its input manifest (335 files) differs from HEAD in `compiler/driver/pipeline.ax` only.
- **HEAD stand-in:** `head-axiomc2.exe`, sha256 `ba6c66c4...`. The manifest with this output hash (`_workspaces/artifacts/compiler-cache/axiomc2_O1_e2a5d9c860cec316.exe.inputs.json`) equals HEAD in every
  `compiler/` file. It differs in three std files (`std/fs/fs.ax`, `std/sys/{linux,windows}/fs.ax`), which do not take part in the move check.

### 1. Coverage of the condition: no unchecked route found
- In `pipeline.ax`, bodies for output are built only in `pipe_build_item_body` (5 call sites: slot, prebuilt, two low-memory loops, std helpers, low-memory rebuild), so all modes pass the hunk.
- Symbols: instances with type arguments get file `0xFFFFFFFE`; default-method instances start at `0x50000000`, closures at `0x40000000`, synthesized drops at `0x70000000`; all are above `0x08000000`.
- Prebuilt async bodies return before the hunk. They are checked in `session_lower_async_item` before lowering; default `async fn`, also generic, with a double move: refused by both compilers.
- Specialised `comptime` callees: the callee is itself an instance and is refused (probe 17).
- 23 bad programs through different routes, each at `-O0`, `-O1`, `--low-memory` (O0, O1), `--jobs 2`. HEAD builds 15 of them: 14 drop twice, 1 returns a view of a dead local. The new compiler refuses all 15 in
  every mode, exit 1, no output file. Two closure programs (a captured value moved twice) build in both compilers and under `run`: T558i.
- `--kind obj|lib|dll`, `--emit=obj`, also with `--low-memory`, and a three-module package (file and directory, exe and lib): refused, no file.
- Exception without risk: `--kind lib` contains no instance of a generic at all (undefined symbol, same at HEAD), so nothing unchecked is emitted. See follow-up 1.
- There is no incremental object cache in `build`; `--jobs` was tested. An unused default body is still accepted, as at HEAD (T591).

### 2. No valid program refused
- 43 method bodies, each written as a trait default and as an ordinary `impl` method, run + `-O0` + `-O1` + `--low-memory`: the new compiler gives the same answer for both spellings in all 43.
  39 build with output equal to `run`; 2 do not type-check (my slice syntax); 2 are refused in both spellings (`Str` used twice; a returned view that does not come from `self`).
- 11 further programs (Vec, Box, String, user iterators with default methods, closures, generic async, owned `self`, const items, generic bounds): same output in `run`, all build modes and HEAD.
- `derive` is covered in the 43. Trait objects do not exist yet (`AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP`).
- `limit_default_body_closure.ax` is refused (known, ADR-0067 D6). `limit_item_copy_wrapped.ax`, `self_capture_ok.ax`, `default_body_bare_param_ok.ax` build as at HEAD.
- **Not in the implementer's table:** the hunk also refuses default bodies that return a view not derived from the root parameter (`AX_CAP_OUTLIVES_OWNER`), e.g. `fn m(self: view<Self>, a: view<i32>) -> view<i32> { a }`.
  HEAD's `build` accepts them, `run` and the `impl` spelling refuse them. Correct by AXS-CAP-010.

### 3. Drops
Counted from output: no double drop of the kind the hunk targets gets through. The remaining ones are equal to HEAD and belong to T558i and T599 (`head_item_*`).

### 4. Message
`use of moved value` points at the second use in the default body, with file and line, and marks the first move; correct file in the package. Reported once, also with three implementing types, three modules, `--jobs 2`
and `--low-memory`.

### 5. CPU cost: criterion met
- I summed the 74 records of `instr_run.log`: 0.25 ms + 0.95 ms = 1.2 ms, slowest body 0.07 ms, no symbol twice. The self-build takes about 700 s, so 2 % is 14 s, about 10,000 times more.
- The hunk is the only source difference and adds no later pass. The same `typeck` work took 512 to 607 s in the logged runs, so the +9 % is within the drift. In the back-to-back run the new compiler was not slower.
- Limits: the clock is wall time (an upper bound for CPU here), and `instr.ax` was deleted, so I checked the script and the log, not the instrumented source.

### 6. Mutation
Own tests with my two additions, `--no-cache`: new compiler `TOTAL 20 PASS 20 FAIL 0`; HEAD stand-in 15 pass, 5 fail: exactly the four build refusal tests and `qa_routes_err`. WEAK-NATIVE 0.
Liveness: one expected value changed in `default_bodies.ax` (snapshot only, restored): interp, native and native-O1 fail.

### 7. Gate evidence
- `tg.log` and `taskgate-T558k.json`: 131 ids, `TOTAL 224 PASS 224`, exit 0, BASELINE OK, archcheck clean, MEMGATE PASS. It ran at HEAD `73b10203`; up to `6aaccf8f` only `tools/` and `tests/` changed.
- Sample of 39 ids (random from the gate, plus hello, a diff test and a compile-fail test), `--no-cache -j 2`: `TOTAL 65 PASS 65 FAIL 0`, BASELINE OK. An earlier start of this sample hit my own 115 s limit and was repeated.
- `archcheck`: 0 violations. Fixed point taken over from the implementer (the binary hash matches); not rebuilt.

### Findings
Must fix: none.

Follow-ups (none caused by this task):
1. `build --kind lib` leaves out generic instances: `libok.lib` has `U dbl_I2E` and `U go_115` with both compilers. A consumer cannot link it. I found no open task for it.
2. Default `async fn` without `self`, called as `S.go(7)`: `run` exits 101, `build` gives `AX_LINK_UNDEFINED_SYMBOL`, both compilers.
3. A trait default that uses `Option<Self.Item>` with `Item = R`: `run` works without dropping the items, `build` gives `AX_LINK_UNDEFINED_SYMBOL`, both compilers. Probably T599.
4. The implementer's list of newly refused programs should mention the `AX_CAP_OUTLIVES_OWNER` case above.

## Files changed
- tests/ui/instance_move_check/qa_routes_err.test
- tests/ui/instance_move_check/fixtures/qa_routes.py
- tests/run/instance_move_check/qa_default_body_flow.ax

VERDICT: PASS round=0
