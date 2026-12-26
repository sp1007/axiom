# T558q report

Design (init.ax / cap.ax):
- `CAP_PLACE_DROP_CONTAINER` stays as it is (the oracle and the verifier read it). A new table `CapGuards` (type in cap.ax, built by init.ax
  `own_guards_build`) lists the locals whose drop runs a `Drop` that reads a view, with their leaves (field / variant paths). A forward dataflow says at every point
  which leaves may still be owned; `cap_guard_live` = some leaf owned and a drop reachable. Only the typed run (`own_cap_check_access`) reads it.
- The MIR has no unwind edges before drop elaboration: under `--panic unwind` every call / assert / drop reached with an owned guard counts as its drop.

Done: code written in compiler/own/init.ax and compiler/own/cap.ax (first build running in build-snap-T558q; may not compile yet).
Tests written (generator scratchpad T558q/gen.py): tests/ui/drop_uses_view, tests/run/drop_uses_view; the run tests give the expected text with the HEAD compiler.
Done: sources pass `check` of the HEAD compiler and the axiom0 build of tests/selfhost/own/qa_own_init.ax (one local annotated for axiom0).
Next: stage-3 build (running), run both test directories, `check` of compiler/std/examples, check time, fixed point, task gate, axiom0 clean build.

STATUS: IN PROGRESS round=0
