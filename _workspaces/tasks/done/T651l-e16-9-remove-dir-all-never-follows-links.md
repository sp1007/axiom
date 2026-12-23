---
id: T651l
title: E16.9 — `std.fs.remove_dir_all` never deletes through a link (data outside the tree is lost)
phase: P16-targets-platforms
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T651]
priority: 10
status: done
attempts: 1
paths: [std/fs/fs.ax, std/sys/windows/fs.ax, std/sys/linux/fs.ax, tests/std/fs_links]
spec: [spec/SPEC-80-linux-x86-64-elf-static.md, spec/SPEC-04-core-extensibility.md, spec/decisions/ADR-0068-linux-host-first.md]
covers: [REQ-OWNER-015, REQ-OWNER-014]
started: 2026-12-23 20:26:33
finished: 2026-12-24 05:24:10
---
# T651l — E16.9 — `std.fs.remove_dir_all` never deletes through a link (data outside the tree is lost)

## Goal
`remove_dir_all(path)` deletes what is inside `path` and nothing else. A link inside the tree is removed as a link; the directory it points to and its files stay.

Found by reading (T651-qa finding 2, 2026-12-23), not run yet. `remove_dir_all` (`std/fs/fs.ax`) enters every entry for which `is_dir` is true:
- Linux: `__ax_host_metadata` calls `newfstatat` with flags 0, which follows a symbolic link, so a link to a directory counts as a directory.
- Windows: `__ax_host_metadata` tests the directory attribute (0x10) before the reparse attribute (0x400). A directory symbolic link and a junction have both, so they count as directories.

## Scope
- Reproduce first on both systems, only inside a temporary directory that the test makes itself: a tree with a link to a directory outside the tree that holds files. On Windows use a
  junction (`mklink /J`), which needs no administrator right; test a symbolic link too if the machine allows it, and skip that case with a reason if not.
- Fix it for: a link to a directory, a link to a file, a dangling link, a link to a parent directory (cycle), and `path` itself being a link. For the last one remove only the link,
  or return an error; decide, state it in the doc comment, and do the same on both systems.
- A link that cannot be removed gives an error. The function must never go on into its target.
- `metadata` and `is_dir` keep following links for callers, as specified. If `Metadata.is_symlink` can never be true for a directory link, say so in the report; changing it is not part
  of this task.
- Prefer a solution inside these files without a new host function. If a new one is needed, stop and report: `std/core/host.ax` and `compiler/interp` belong to T651e.

## Acceptance
- [ ] `tests/std/fs_links`: every case above on Windows (interp, native, native-O1) and on Linux through WSL as `tests/run/linux_sys` does it. Each test checks that the outside files still
      exist with their exact content, that the tree is gone, and that the test fails with the code before the fix.
- [ ] A tree without links is removed as before (nested, empty and read-only entries: same results and error kinds as at HEAD).
- [ ] Task gate passes in `build-snap-T651l`; `FIXED-POINT (O1) OK` if the compiler bundle contains a changed file.
- [ ] Report `_workspaces/reports/T651l-report.md` with exact `## Files changed`.

## Out of scope
- Other functions of `std.fs`, a public API for links (T909), protection against another process that swaps entries during the call (name it in the report).
- Editing `docs/` or `bootstrap/axiom0/`.

## Log
- 2026-12-23 created by orchestrator (T651-qa finding 2; the Windows part from reading std/sys/windows/fs.ax)
- 2026-12-23 20:26:33 started (attempt 1) T651l-impl
- 2026-12-24 05:24:10 accepted by QA -> done
