# T504b QA — GNU-ld cross-link regressions (B1 local C callbacks, B2 dynamic `@addr` shadow)

## Round 0

Snapshot `build-snap-T504b` (HEAD ccb32b1 + the task change set), compiler `build/axiomc2.exe` built by the engineer from exactly these sources
(exe 20:19 is newer than `compiler/driver/pipeline.ax` 20:09 and `compiler/lir/builder.ax` 19:57; fixed point B==C reported). All runs `-j 2`.

### Checks and evidence

1. **Change set** (`taskctl.py changes T504b`): stages `compiler/driver/pipeline.ax`, `compiler/lir/builder.ax`, the 4 files of `tests/link/gnu_ld_t504/`, the report. No REFUSED line
   (the only REFUSED seen was my own added test before it was listed below). No edits outside `paths:`/`locks:`, no shared-file violation (axtest.py, CMake, `diag/codes.def` untouched), no `bootstrap/axiom0` change, no bundle listed.
2. **Own tests + the regression T311 found**: `axtest --no-cache link/gnu_ld_t504 link/dll/gnu_ld_run.test` -> `TOTAL 6 PASS 6 FAIL 0` (`link/dll/gnu_ld_run.test` PASS = all 1246 programs link with GNU ld and match the self-linked PE).
   After my test was added: `link/gnu_ld_t504` `TOTAL 7 PASS 7 FAIL 0`; the oracle run directly prints `GNU-LD-T504-ORACLE ok (10 programs)` (7 T504 programs + 2 engineer B1 programs + my 1).
3. **taskgate** (inside the snapshot): `python tools/taskgate.py --task T504b --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2 --json-out _workspaces/artifacts/taskgate-T504b.json`
   -> exit 0, `TOTAL 359 PASS 348 FAIL 0 SKIP 11`, `Failing ids: none`, `archcheck: 252 files scanned, 0 violations`, `WEAK-NATIVE: 3 in the run; 0 in the task's own/changed tests`,
   cache line `CACHED 105 ... mismatch none`, `UNMATCHED: none`, no UNRESOLVED/MAP-NOTE/DEFERRED. Derivation rules: `compiler/driver -> tests/driver`, `compiler/lir -> tests/lir`, plus the selfhost
   groups abi, backend, driver, lir, obj_link_driver (the 9 changed bundles), `tests/modules`, `tests/mc`, `tests/inspect`; smoke seed 12657629 (34 ids, one per group + the three always-cases: `run/str/hello.ax`, `ui/typeck/type_unknown.ax`, `diff/002-arithmetic.ax`). Counts: own 10 ids/23 results, affected 206/291, smoke 34/55.
4. **Explicit scope the taskgate affected set does not derive** (`axtest --no-cache -j 2 --exclude-requires axiom0-internal link/gnu_ld_t504 run/ffi run/unsafe link conformance/p13`): `TOTAL 270 PASS 266 FAIL 1 SKIP 3`; the single FAIL was my own new
   test's invalid directive (`modes: native native-O1`, fixed to `modes: native` by me, re-run PASS). No failure in `run/ffi`, `run/unsafe`, `link/**` (incl. `link/dll/gnu_ld_run.test`), `conformance/p13` (incl. `e13_1_unsafe_ffi_addr`). The 3 SKIPs equal the engineer's.
5. **Native evidence (4a)**: `gnu_ld_t504` programs are `modes: native` with exact `// stdout:`; the native-O1 variants run automatically (T504b-tests PASS in both). Mutation proof, snapshot only:
   `sed -i 's#^// stdout: \(.*\)1 2 3#// stdout: \19 2 3#' tests/run/ffi/callback_qsort.ax` -> `axtest --no-cache run/ffi/callback_qsort.ax` -> `FAIL [native]` and `FAIL [native-O1]` (`stdout differs at byte 7`, `TOTAL 2 PASS 0 FAIL 2`), file restored. `WEAK-NATIVE 0`.
   The oracle additionally compares exit code + stdout + stderr of gnu.exe against self.exe and against the declared stdout.
6. **B1 scrutiny** (`pipe_is_local_extern_def_ref`, `pipe_lower_dll_imports_for_obj` in `pipeline.ax`):
   - applies only to `--emit=obj` (`if for_obj` call site); self-linker path (`linker_rewrite_resolved_dollar_relocs`) untouched: all selfhost/driver/native tests PASS.
   - classification by definition: HIR fn item with ABI + body + no `@link`, dll prefix exactly `KERNEL32.dll`, and no bodiless `@link` item of the same name (returns false -> still import). My test `qa_callback_pick_two_defs.ax` imports `abs`/`qsort` via `@link("msvcrt")` next to two defined callbacks:
     `objdump -t` of its `--emit=obj` shows `__imp_qsort` and `__imp_abs` still undefined (imports preserved) and `cmp_asc`/`cmp_desc` defined with the `KERNEL32.dll$cmp_*` names turned into local aliases (scl 3, same value/section). Both defined-and-imported cases work under ld.
   - the 2 engineer B1 programs fail the oracle's "object imports functions it defines itself" check at HEAD by construction (the T311 report records the 3 `__imp_` link failures at HEAD); with the fix `GNU-LD-T504-ORACLE ok`.
7. **B2 scrutiny** (`lb_fixed_xlat`): shadow `A + 2^40` -> `A ^ 2^44` (branch-free). Shadow addresses are never observable (`static_addr`/`addr_of` keep the nominal address), and no expected `// stdout:` of any test changed (`git diff` shows only pipeline.ax / builder.ax / the new tests; the 4 `@addr` programs unchanged). Evidence of the cause (image at `0x7ff6...` under ld, `A+2^40 > 2^47`) is in the report and is consistent with `objdump -p` DllCharacteristics. `grep` for other uses of the `2^40` shadow in `compiler/`, `std/`, `spec/`: none.
   Residual collision risk: `A ^ 2^44` is a bijection, so a program that also places an `@addr` object at exactly `A ^ 2^44` aliases the shadow. I confirmed it with a scratch program (`@addr(base+0x100)` and `@addr((base+0x100) ^ 2^44)` both read `11`). The old `A + 2^40` had the identical aliasing (at `A + 2^40`), so this is not a regression; the engineer documents it in the report Notes but the builder comment does not mention it (note, see Follow-ups).

### Findings
None blocking. Notes:
- N1 (note) `compiler/lir/builder.ax:1745-1748` comment does not state the shadow-collision limitation (documented only in the report); suggest SPEC-50 AXS-UNS-024 mention that the shadow of a read-only fixed address is implementation-defined and may alias another fixed address that differs only in bit 44.
- N2 (pre-existing, not caused by this task) A `static` initialiser holding an `extern "C" fn` value fails to self-link: `static TABLE: [2]extern "C" fn(*const i32, *const i32) -> i32 = [cmp_asc, cmp_desc];` -> `AX_LINK_UNDEFINED_SYMBOL '__ax_externc_cmp_asc' ... in function '__ax_static_32_TABLE'` (self-link path, different symbol naming than the B1 code path). Repro file written as scratch (`t1.ax` pattern in the statement above); the task does not touch static-initialiser lowering.

### Follow-ups for the architect
- File a task for N2 (fn-value of a defined `extern "C" fn` inside a static initialiser names `__ax_externc_<fn>`, which is never defined).
- N1: document the bit-44 shadow aliasing limitation in SPEC-50.

### Files changed
- tests/link/gnu_ld_t504/qa_callback_pick_two_defs.ax
- _workspaces/reports/T504b-qa.md

VERDICT: PASS round=0
