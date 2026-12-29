# T589z QA — assignment through mut_view slice

## Round 0
Gate in snapshot `build-snap-T589z` (Linux, python3, -j2), report
`STATUS: COMPLETE round=0`:

- Targeted `elem_store_through_view_drop qa_mir_builder_edges move_out_view
  mut_view_hole`: TOTAL 48 PASS 44 FAIL 0 SKIP 4, WEAK-NATIVE 0. Both CI tests
  green on interp/native/native-O1 legs.
- Taskgate `--task T589z --changed compiler/own/init.ax`: exit 0,
  TOTAL 319 PASS 315 FAIL 0 SKIP 4, BASELINE OK, failing ids none.
- Memgate PASS 5 workloads; archcheck 511 files 0 violations; smoke-check OK
  (in taskgate); harness OK; `taskctl changes T589z` exit 0.
- Adversarial probes with snapshot compiler:
  - move `v[i]` out of `view<[S]>`: rejected `AX_MOVE_OUT_OF_PLACE`.
  - move `v[i]` out of `mut_view<[S]>` without reassign: rejected by the T590
    hole rule (`AX_MOVE_OUT_OF_PLACE` mut_view variant).
  - assign `v[i] = S{...}` through `mut_view<[S]>`: accepted (the CI bug).
  - assign through `view<[S]>`: rejected `AX_TYPE_ASSIGN_IMMUTABLE`.
  - assign through a stored `mut_view` reached via `view<H>`: still rejected
    `AX_MOVE_OUT_OF_PLACE` (view-ness preserved).
- Mutation: expected stdout of `elem_store_through_view_drop.ax` altered in the
  snapshot copy → FAIL 3/3 legs; restored byte-identical.

Windows CI leg pending after push.

VERDICT: PASS round=0
