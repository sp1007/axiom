# T799w — QA gate

## Round 1

Gate run on Linux in `build-snap-T799w` (HEAD 19c0694 + the 2-file change set),
patched compiler `build-T799w/axiomc2` (sha256 `9ed8269c…`), pre-fix compiler
`build/axiomc2` in the main tree (sha256 `92ab59eb…`). `taskctl.py changes T799w`
exit 0, stages exactly `compiler/interp/value.ax` + the report, no REFUSED.
`git diff tests/perf/memory` is empty: no cap or baseline number was raised.

### Memory, re-measured by QA (same bundle, `-O1 --mem-report`)

Bundle `build-T799w/dir_stage2_O1/axiomc_bundle.ax`, one run per compiler:

| metric | pre-fix | patched |
|---|---|---|
| `heap_peak` | 1,068,753,939 B (1068.8 MB) | **870,082,899 B (870.1 MB)** |
| `heap_live` (total) | 725,354,367 B | 526,683,327 B |
| `ws_peak` (Linux resident) | 877.5 MB | 865.6 MB |
| wall | 74.7 s | 75.6 s (+1.2 %, inside the 3 % budget) |
| output sha256 | `d98b4a36…` | `d98b4a36…` (`cmp` identical) |

The report's numbers reproduce exactly. The Windows projection
(1035.5 − ~199 ≈ 837 MB, under the 900 MB acceptance) is arithmetically sound
because the deterministic `heap_peak` drop is 198.7 MB and the Windows commit
peak tracks it; it still needs the Windows CI / memgate confirmation after
push, as the report states. `b5_axiom0_stage1` and the no-seed chain are not
measurable on this Linux VM (no axiom0); the report says so plainly instead of
claiming them.

### Taskgate

`python3 tools/taskgate.py --task T799w --compiler build-T799w/axiomc2
--exclude-requires axiom0-internal -j 2` in the snapshot: planned 506 ids
(own 12, affected 462, smoke 32), archcheck clean (296 files, 0 violations),
smoke-check OK, **memgate PASS** (small corpus, M2, linux-x86_64; b2 heap_peak
−14.7 % vs baseline). axtest TOTAL 1141, PASS 787, FAIL 14, SKIP 340 — the 14
failing ids are outside `_workspaces/baseline-failures.txt`, so the gate
command exited 1.

Those 14 are pre-existing on Linux, not caused by this change: re-running
exactly those ids with the **pre-fix** compiler gives the identical result
(TOTAL 33, PASS 1, FAIL 14, SKIP 18). They are the T651r class of Linux gate
gap that this task's affected set (compiler/interp) is the first to select:
`selfhost/interp/qa_interp_all.ax` native/native-O1 (`@link("kernel32")`
rejected on x86_64-linux, no windows-only pattern), five
`conformance/p11/e11_6_async_io/*` and four `std/async/*` interp ids (IOCP /
overlapped-file behaviour on Linux), and `perf/memory/{b6_gate,b6_qa_gate,
m2_caps}` (expect the 8-workload Windows corpus/caps). Per the gate protocol,
failures shown identical at HEAD are reported as new pre-existing for the
architect and do not fail this task; they need windows-only entries with
reasons or Linux fixes in a follow-up, otherwise every future
compiler/interp task gate stays red on Linux.

Smoke separately: TOTAL 61, PASS 56, FAIL 0, SKIP 5. `harness_check.py`:
HARNESS OK.

### Adversarial use-after-free probes (QA-written, snapshot only)

Program with `const GREETING: Str = pick(6u32)` (comptime fn, loop + branch
returning a literal), a const `[2]Entry` and `[2]Str` built by comptime fns,
eight churn const evaluations interleaved, and a second `pick(6u32)` const:
patched compiler at -O0 and -O1 prints
`alpha-greetingfirst-entryfirst-entrysecond-entry-longerotheralpha-greeting`
and exits 42, byte-identical to the pre-fix compiler. No valid program was
found whose `str_bytes` points into the evaluation arena; the escape route
stays closed by `AX_CTM_RESOURCE_ESCAPE` (existing
`tests/ui/comptime/qa_t575_escape_adversarial_err.ax`, in the affected set
and passing). A failing comptime diagnostic (`AX_CONST_OVERFLOW` from a
comptime fn) renders identically before and after the fix. The probe was not
pinned as a test file: `tests/run/comptime` is outside this task's `paths:`
and `tests/perf/memory` is the memgate corpus directory; pinning it belongs
to a follow-up that owns `tests/run/comptime`.

### Mutation

Removing the `arena_destroy` line is exactly the pre-fix compiler, whose
`heap_peak` QA measured at 1068.8 MB above — the measurement is live, not
vacuous. (A bundle-level mutant compiler built by hand segfaulted on the
self-build bundle, but so did the unmutated control built the same way, so
that route proves nothing either way; the snapshot source was restored
byte-identical to the main tree, `cmp` clean.)

### Acceptance

- Self-build `-O1` peak: 870.1 MB deterministic heap on Linux, projected
  ≈837 MB Windows commit, under 900 MB; Windows confirmation pending CI.
- Output byte-identical on the self-build bundle; wall +1.2 %.
- No cap/baseline raised; memgate PASS; archcheck/harness clean.
- Not measurable here, honestly reported: `b5_axiom0_stage1`, no-seed peak,
  official Windows `b5_selfbuild_O1`.

## Follow-ups for the architect

1. Windows CI / memgate after push: confirm `b5_selfbuild_O1` ≤ 900 MB,
   no-seed < 1024 MB, `b5_axiom0_stage1` within its limit.
2. The 14 pre-existing Linux failures above need windows-only entries with
   reasons (and lifting tasks) or Linux fixes.
3. Pin the const-Str/comptime-fn probe as a run test under
   `tests/run/comptime`.

## Files changed
- (none in the main tree; QA probes and logs stayed in the snapshot)

VERDICT: PASS round=1
