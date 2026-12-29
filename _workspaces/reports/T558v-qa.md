# T558v QA

## Round 0

Gate run independently in `build-snap-T558v` on Linux with `python3 -j 2`. The
implementation report ends with `STATUS: COMPLETE round=0`; `taskctl.py changes
T558v` exits 0 and stages exactly the report plus `compiler/mir/builder.ax`.

### Diagnostic and targeted evidence

- `build/axiomc check tests/ui/trait_default_own/closure_in_default_err.ax`:
  exit 1, `error[AX_MOVE_USE_AFTER_MOVE]` at line 16:17 with the moved-here note
  at line 15 — the exact diagnostic CI reported missing, not weakened.
- Targeted `ui/trait_default_own run/closure_default_method`: TOTAL 49 PASS 49
  FAIL 0, WEAK-NATIVE 0 (includes the T558j multiword_self legs).

### Adversarial probes

- Trait with no impl and a valid closure in the default method: `check` exit 0,
  `run` prints `ok`, exit 0 — the check-only shared body is not emitted/called.
- Trait with a 16-byte implementing type and a use-after-move inside the default
  method's closure: `AX_MOVE_USE_AFTER_MOVE`, exit 1.
- Multi-word capture (`multiword_self.ax`) still prints `dropS 9 123` twice,
  exit 0 — the T558j fix is intact.
- Async trait default closure with use-after-move and no impl: rejected with
  `AX_VERIFY_UNINIT_USE` (pre-existing async trait-default breakage), not
  silently accepted.

### Gate evidence

- `python3 tools/taskgate.py --task T558v --changed @<compiler/mir/builder.ax>
  -j 2`: exit 0. Planned 514 ids (own 22, affected 461, smoke 33);
  `TOTAL 938 PASS 846 FAIL 0 SKIP 92 XFAIL 0`, BASELINE OK, failing ids none,
  `closure_in_default_err.ax` PASS inside the gate. Memgate PASS (5 workloads,
  linux-x86_64) and archcheck clean within the gate.
- Separate smoke: `TOTAL 61 PASS 56 FAIL 0 SKIP 5 XFAIL 0`.
- `python3 tools/archcheck.py`: 511 files scanned, 0 violations.
- `harness_check.py`: `HARNESS OK` (only the pre-existing optional-hook warning).

### Mutation check

Mutating the expected annotation `AX_MOVE_USE_AFTER_MOVE` to `AX_BOGUS_MUTATION`
in the snapshot test made axtest FAIL (missing bogus diagnostic, unexpected real
one at line 16); restoring the file byte-identical (sha256 `c6393a92…`) made it
PASS again. The diagnostic is genuinely produced by the compiler, not matched
vacuously.

VERDICT: PASS round=0
