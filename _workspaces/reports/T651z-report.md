# T651z — handle_tables / env_name / opcode_semantics on Linux (impl round 0)

## Diagnosis and fixes (all root-cause, no classification, no weakening)

1. **handle_tables x4** — the tests encode the Windows provider's handle-table
   contract (253 open files then -9, 64 listings, double close rejected
   exactly once), but the Linux provider returned raw kernel descriptors:
   256 files opened (next fd 258), and concurrent close of the same number
   could close a reused descriptor (native segfault in qa_handle_contention).
   Fix in `std/sys/linux/io.ax`: an open-file table, slots 3..255 holding the
   descriptor, guarded by a 3-state futex mutex (heap provider pattern);
   open claims a slot (full table closes the fd and returns -9), read/write/
   file_size resolve through the table, close releases the slot under the
   lock so exactly one closer wins. `std/sys/linux/fs.ax`: the listing table
   (already capped at 64) had the same check-then-set race its own comment
   flagged; dir_open/dir_next/dir_close now serialise on a futex mutex.
2. **env_name (3 legs)** — the Windows provider refuses env names over 254
   bytes (-4, never truncated); the Linux provider looked them up and
   returned -1. Fix in `std/sys/linux/process.ax`: same contract,
   `name_len > 254` returns -4. Interp delegates to the host provider, so
   all legs agree.
3. **opcode_semantics** — `bundle_common.assemble_template_bundle` always
   embedded the Windows provider set, whose `@link("kernel32")` a Linux
   target refuses (111 AX_TARGET_UNSUPPORTED_OP). Fix in
   `tests/selfhost/bundle_common.py`: the bundle runs on this host, so the
   provider set defaults to the host target (explicit `target=` still
   overrides; Windows hosts unchanged).

## Evidence (snapshot build-snap-T651z, HEAD 934df2f + 4 files)

- Before: targeted 8 FAIL (handle_tables diff 253/-9 vs 256/258, threads and
  contention interp/native disagree, env_name -4 vs -1 on 3 legs,
  opcode_semantics build failed).
- Stage-3 build: FIXED-POINT (O1) OK sha256 `2031c8da…`, 7,998,448 bytes.
- After: `axtest --no-cache -j 2 handle_tables env_name opcode_semantics`:
  TOTAL 8 PASS 8 FAIL 0.
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5. Archcheck: 511 files, 0 violations.

## Files changed

- std/sys/linux/io.ax
- std/sys/linux/fs.ax
- std/sys/linux/process.ax
- tests/selfhost/bundle_common.py

STATUS: COMPLETE round=0
