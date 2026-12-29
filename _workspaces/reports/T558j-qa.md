# T558j QA — round 0

## Gate (snapshot `build-snap-T558j`, Linux, `-j 2`)

- `tools/taskgate.py --task T558j -j 2`: **exit 0** — axtest TOTAL 1024,
  PASS 924, FAIL 0, SKIP 100; BASELINE OK; archcheck 511 files, 0 violations;
  smoke-check OK; memgate PASS (5 workloads).
- `axtest --smoke`: TOTAL 59 PASS 54 FAIL 0 SKIP 5.
- `harness_check.py`: HARNESS OK.
- `taskctl changes T558j`: exit 0, stages exactly the report, the two compiler
  files and the new tests.
- Mutation: expected stdout `drop 7` -> `drop 8` in
  `tests/run/closure_default_method/generic_callee.ax` (snapshot only) gives
  TOTAL 3 FAIL 3, exit 1; restored byte-identical (sha256 unchanged).
- Pointer bindings: `clone_it: *mut HirItem` and `st: *mut AxType` are
  annotated; `st_pp`/`tr_pp` are inferred from function returns, not from a
  nested deref read.

## Adversarial finding — silent wrong code for a by-value `Self` over 8 bytes

The task program's implementing types are all at most 8 bytes (`i64`,
`W<i32>`, `W<R>` with `R` one `i32`). With a 16-byte implementing type whose
`Drop` prints both fields, the closure in the default method drops a corrupted
value, while the same code without the closure is correct:

```axiom
struct S { y: i64, z: i64 }
impl Drop for S {
    fn drop(self: mut_view<Self>) {
        print("dropS "); print_int(self.y); print(" ");
        print_int(self.z); print("\n");
    }
}
fn show<T>(t: T) { print("show\n"); }
trait Go { fn go(self: Self) { let c = || show(self); c(); } }
impl Go for S {}
fn main() { let s = S { y: 9, z: 123 }; s.go(); print("end\n"); }
```

Measured with the snapshot compiler:

- interp: `show / dropS 9 0 / end` (expected `dropS 9 123`)
- native -O0: `dropS 131579970919840 0` (garbage first field)
- native -O1: `dropS 130547679190592 0`

The same shape wrapped (`W<S>`, `S { y: i32, z: i64 }`) and a multi-type
program (`i64`, `W<i32>`, `W<R>`, `W<S>`, `R`, with pre-existing `show`
instances and a `self.base()` call in the closure) show the same corruption
only for the 16-byte type; drop counts are exactly once everywhere and the
smaller types bind correctly. Removing the closure (`show(self)` directly in
the default method) prints `dropS 9 123` in interp and native, so this is the
closure specialisation/capture path, inside this task's scope ("several
implementing types; values, sizes and drop counts ... equal in interp, native
and native-O1"). It is silent wrong code, not a clear compile error, so the
gate cannot pass until the by-value capture of a >8-byte `Self` is fixed and
pinned by a test with a multi-word implementing type.

## Files changed

- _workspaces/reports/T558j-qa.md

VERDICT: FAIL round=0

# T558j QA — round 1

## Gate (snapshot `build-snap-T558j`, Linux, `-j 2`)

- Repro from round 0 now pinned as `tests/run/closure_default_method/multiword_self.ax`:
  targeted `--filter closure_default_method --no-cache` TOTAL 27 PASS 27 FAIL 0
  (9 programs x interp/native/native-O1), including `dropS 9 123` twice.
- Adversarial beyond the pin: 24-byte `A { i64, i64, i64 }`, 32-byte
  `B { i64, i64, i64, i64 }` and `W<B>` implementing types through the same
  closure-in-default-method shape print every field exactly
  (`dropA 11 22 33`, `dropB 44 55 66 77`, `dropB 1 2 3 4`) in interp,
  native -O0 and native -O1, drop exactly once each.
- `tools/taskgate.py --task T558j -j 2`: **exit 0** — axtest TOTAL 1028,
  PASS 928, FAIL 0, SKIP 100; BASELINE OK; archcheck 511 files, 0 violations;
  smoke-check OK; memgate PASS (5 workloads).
- `axtest --smoke`: TOTAL 61 PASS 56 FAIL 0 SKIP 5.
- `archcheck.py`: 511 files scanned, 0 violations. `harness_check.py`: HARNESS OK.
- Mutation: expected `dropS 9 123` -> `dropS 9 124` in `multiword_self.ax`
  (snapshot only) gives TOTAL 3 FAIL 3, exit 1; restored byte-identical
  (sha256 unchanged) and green again 3/3.
- `taskctl changes T558j`: exit 0, stages exactly the reports, the two compiler
  files and the new tests.

The round-0 silent-wrong-code finding is fixed and pinned; no new adversarial
failure at 24/32 bytes.

## Files changed

- _workspaces/reports/T558j-qa.md

VERDICT: PASS round=1
