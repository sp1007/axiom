# T599c QA — `S.Item` in free generic function signatures and bodies

## Round 0
Gate in snapshot `build-snap-T599c` (Linux, python3, -j2), report
`STATUS: COMPLETE round=0`, HEAD `a392ac21` + change set. Snapshot copies of the
three compiler files and both new test dirs are byte-identical to the main tree.

- Targeted `run/assoc_signature ui/assoc_signature` (`--no-cache`):
  TOTAL 16 PASS 16 FAIL 0 SKIP 0, WEAK-NATIVE 0 (interp/native/native-O1 legs).
- Taskgate `--task T599c --compiler build/axiomc2 --build-dir build
  --exclude-requires axiom0-internal -j 2`: exit 1, axtest
  TOTAL 647 PASS 549 FAIL 3 SKIP 95, WEAK-NATIVE 0 in own/changed tests,
  archcheck clean, smoke-check OK, memgate PASS (below). The only failing ids,
  outside `_workspaces/baseline-failures.txt`, are
  `modules/std_on_demand/bug_parent_provided_child_item.ax`,
  `modules/std_on_demand/qa_parent_provided_child_module.ax`,
  `modules/std_on_demand/qa_pub_vis_and_decl_seam.ax` — all
  `AX_MOVE_OUT_OF_PLACE` at `<std>/sync/once.ax:313` (`Option.Some(tmp[0])`,
  array-element move, the T593 check). Proven pre-existing at HEAD, not caused
  by this change set: the exact HEAD compiler from the compiler cache
  (`axiomc2_O1_80ba1ee754894a3c`, whose recorded inputs differ from the change-set
  compiler in exactly the three T599c files) fails the same three ids with the
  identical diagnostic. They need an architect fix task / baseline line; they do
  not block T599c.
- The 4 `ui/copy_generic/qa_item_*_err.ax` failures noted in the impl report are
  likewise pre-existing at HEAD: the HEAD compiler reports the same
  `AX_MOVE_OUT_OF_PLACE` instead of the annotated `AX_MOVE_USE_AFTER_MOVE`
  (verified in the same HEAD-compiler run: TOTAL 21 PASS 10 FAIL 7 SKIP 4 =
  the 3 std_on_demand ids + the 4 qa_item ids). Not in the taskgate affected
  set; distinguished here so they are not read as T599c regressions.
- Memgate PASS 5 workloads (in taskgate, corpus small, milestone M2).
  Smoke `--smoke`: TOTAL 58 PASS 53 FAIL 0 SKIP 5. Archcheck: 511 files,
  0 violations. Harness: HARNESS OK. `taskctl changes T599c` exit 0.
- Adversarial probes with the snapshot compiler:
  - two impls with different `Item` (`i64` vs `bool`) through one generic
    `pull<S: Src> -> S.Item`, `Option<S.Item>` return, `where S.Item: Copy`
    used twice, supertrait chain two levels (`Leaf: Mid: Src`) default method
    returning `Self.Item`: prints `5 5 5 5 T` on interp and native.
  - ambiguity resolved by the help spelling `T: A<Item = i64> + B`:
    `-> T.Item` resolves and runs (`8`).
  - wrong concrete use (`-> bool` returning `S2.Item`): rejected
    `AX_TYPE_MISMATCH` naming `S2.Item`.
  - unknown associated type `S.Nope`: rejected `AX_NAME_UNRESOLVED` at the path.
- Mutation: expected stdout of `pull_basic.ax` altered `42` → `43` in the
  snapshot copy → FAIL 3/3 legs; restored byte-identical, PASS 3/3 again.

Follow-up for architect: `std/sync/once.ax:313` violates the T593
array-element-move check, failing the three `modules/std_on_demand` ids at HEAD;
file a fix task (or baseline with fix task) — outside T599c paths.

VERDICT: PASS round=0
