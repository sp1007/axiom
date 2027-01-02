---
id: T588j
title: E14.6 — The whole standard library offers its operations as methods
phase: P14-comptime-2-0-reflection-genera
owner: axiom-stdlib
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T588d, T588e]
priority: 24
status: todo
attempts: 0
paths: [std, tools/std_methods_check.py, tests/run/std_methods_first, spec/requirements/std-free-functions.txt]
spec: [spec/requirements/OWNER.md]
covers: [REQ-OWNER-017]
---
# T588j — E14.6 — The whole standard library offers its operations as methods

## Goal
REQ-OWNER-017: typing `.` after a value shows what can be done with it. On `main` `09e166b4` std has 1207 free `pub fn` and 3183 inside `impl` blocks; many of the free ones take their value first (`vec_push(v, x)`, `string_len(s)`).

## Scope
- `tools/std_methods_check.py`: lists every public free function whose first parameter is a type of std (also through `view`, `mut_view`) or a built-in type, and which has no method that does the same. Exit 1 when one is not on the list `spec/requirements/std-free-functions.txt`, where each line has its reason.
- Add the missing methods, module by module, collections, text, files and time first. The name is short (`push`, not `vec_push`) and the same for the same thing everywhere: `len`, `is_empty`, `push`, `pop`, `insert`, `remove`, `get`, `contains`, `clear`, `iter`. Constructors are `Type.new()`, `Type.with_capacity(n)`, `Type.from(x)`.
- Names read well after their module, because programs import modules (`use std.fs`, T588n): `fs.read(path)`, not `fs.fs_read(path)`; `env.args()` where people look for it (it is `std.process.args` today). The old names stay as `pub use` or thin calls for the code that has them. The check also lists public names that repeat the name of their module.
- The free functions stay where the compiler or old code uses them. A method calls the function; no second implementation.
- What belongs to no value stays free: `min(a, b)`, `swap`, `println`.
- The check runs in CI next to `tools/reachcheck.py`.

## Acceptance
- [ ] `tools/std_methods_check.py` exits 0; the list has no line without a reason; a new free function without a method makes it exit 1 (shown in the report).
- [ ] `tests/run/std_methods_first` (interp, native, native-O1, exact stdout): one program for each module that got methods; drop counts where a method takes its value.
- [ ] Size and build time of `hello.exe` and of the compiler do not change by more than 1 %.
- [ ] `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`; all of `run/`, `std/`; report `_workspaces/reports/T588j-report.md` with exact `## Files changed`.

## Log
- 2027-01-02 created at the request of the owner
- 2027-01-02 names without the module name in front
