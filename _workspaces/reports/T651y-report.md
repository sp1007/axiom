# T651y report — Classify last Linux sweep ids + harness headings

Round 0, HEAD 73732a49, Linux.

## What changed
- `tests/windows-only.list`: 3 lines classifying the last platform ids from the
  T313 Tier-2 round-2 sweep, each with reason and lifting/follow-up:
  - `build/std_reach/std_reach.test` — oracle builds/runs Windows PE on the host
    (Linux parity leg via WSL); follow-up: Linux-host variant.
  - `run/panic_hook_slot/panic_hook_link.test` — Windows DLL + LoadLibraryA host
    (`windows.h`, `-lkernel32`); lifting task T659 (.so/dlopen).
  - `run/panic_hook_slot/qa_two_modules.test` — qad.dll/qae.exe + windows.h host;
    lifting task T659.
- Added `## Acceptance` heading (checklist form, content preserved) to the three
  done task files harness_check flagged: T442b, T651w, T651x.

No baseline additions, no weakening.

## Evidence (snapshot build-snap-T651y, compiler axiomc3_O1 from T313 snapshot)
- Before classification the ids fail on Linux with platform refusals:
  `AX_TARGET_UNSUPPORTED_OP: x86_64-linux does not support @link declarations yet`
  (panic_hook_link) and `does not support artifact kinds other than executable,
  object or static library yet` (qa_two_modules --kind dll).
- After: `axtest --filter std_reach --filter panic_hook --no-cache -j 2` →
  TOTAL 29 PASS 8 FAIL 0 SKIP 21, exit 0 (other panic_hook_slot legs still run).
- Mutation: removing the 3 lines in the snapshot brings FAIL back (5 FAIL across
  the three ids' legs); list restored byte-identical.
- `harness_check.py`: HARNESS OK (was 3 problems).
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5. Archcheck: 511 files, 0 violations.

## Files changed
- tests/windows-only.list
- _workspaces/tasks/done/T442b-obj-link-bootstrap-linux-ids.md
- _workspaces/tasks/done/T651w-e16-9-classify-remaining-linux-ids.md
- _workspaces/tasks/done/T651x-e16-9-std-num-io-write-failed.md

STATUS: COMPLETE round=0
