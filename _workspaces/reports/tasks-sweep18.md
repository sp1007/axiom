# Tasks opened from full sweep 18 (HEAD df6737fc)

Findings: `_workspaces/reports/fullrun-18.md`. New tasks: T534c (priority 0, `@naked` body `loop {}` emits no code),
T799u (two stale perf tests), T442a (`qa_obj_link_driver_diff` exit 103), T799v (`-O1` build ratio 5.1 against 5.0).
The six failing ids are in `_workspaces/baseline-failures.txt`, each with its owning task;
`reduced_compiler.test` moved from T796 (done) to T588.

## Tóm tắt

Mở bốn task cho các lỗi của đợt quét 18 và ghi sáu test đang hỏng vào baseline, mỗi test có task sửa.

## Files changed

- _workspaces/baseline-failures.txt
- _workspaces/fullrun-state.json
- _workspaces/reports/fullrun-18.md
- _workspaces/tasks/todo/T534c-e13-1-naked-body-emits-zero-bytes.md
- _workspaces/tasks/todo/T799u-e18-8-stale-expectations-yield-now-mark-copy.md
- _workspaces/tasks/todo/T442a-obj-link-driver-diff-native-exit-103.md
- _workspaces/tasks/todo/T799v-e18-8-build-scaling-o1-ratio.md
