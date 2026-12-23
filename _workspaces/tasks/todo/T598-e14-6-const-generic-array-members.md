---
id: T598
title: E14.6 — Array members and repeat literals whose length is a const parameter
phase: P14-comptime-2-0-reflection-genera
owner: axiom-semantics
reviewer: axiom-qa
model: sonnet
gate_model: opus
depends: [T558b, T593]
priority: 20
status: todo
attempts: 0
paths: [compiler/types, compiler/mir, compiler/interp, compiler/lir, tests/run/const_generic_arrays, tests/run/derive_bodies, tests/ui/const_generic_arrays]
spec: [spec/SPEC-60-comptime-2-0.md, spec/SPEC-10-ownership.md]
covers: []
---
# T598 — E14.6 — Array members and repeat literals whose length is a const parameter

## Goal
Two failures at HEAD `ca4bba63` for valid programs:
```
struct A<const N: usize> { v: [N]i32, n: i32 }
let a = A<3> { v: [1, 2, 3], n: 1 };                                    // AX_TYPE_MISMATCH

struct A<T, const N: usize> { v: [N]T }
fn mk<T: Copy, const N: usize>(t: T) -> A<T, N> { A<T, N> { v: [t; N] } }
let a = mk<i32, 3>(5); a.v[2]                                           // native: "index out of bounds"; `run`: exits 127, no message
```
In the second one a length of the array is not the instantiated `N`. Find out whether the storage is too small as well; that would be a memory-safety defect, so raise the priority if it is.

## Scope
- Substitute const parameters in array lengths wherever type parameters are substituted: struct members, literals, repeat counts, `len`, bounds checks, layout, mangling.
- Two instances that differ only in `N` have different layout and different symbols.
- A const parameter used as a value in a body (`N as i32`, `while i < N`) has the value of the instance. T558b made this `AX_TYPE_UNSUPPORTED_IN_BOOTSTRAP` in methods of impls
  because it read an unrelated number; remove that error and `tests/run/derive_bodies/const_param_value_err` with it.
- `[e; N]` and `len` inside a generic function or a method count `N` as 0 today (`len([0i32; N])` is 0 for `A<3>`); both must use the instantiated value.
- Derived operations on a member `[N]T` compare, hash and clone every element. T558b rejects such a member because the derived body did nothing; remove that error and
  adapt `tests/run/derive_bodies/qa_const_len_array_err.ax`.
- `run` must not end without a message; fix the cause of the silent exit. T558b saw heap corruption of the compiler process (exit 0xC0000374) on `let v = [0i32; N]` in a generic function, at HEAD
  too and depending on the program size (`free<0>()` plus 33 unrelated structs). Find the write out of bounds first; a run that happens to pass proves nothing.
- Remove `compiler/types/check/const_len.ax` (T558b's temporary rejection) and its callers, and adapt `const_len_method_err.ax` and `qa_const_len_array_err.ax` in `tests/run/derive_bodies`.
- `const_len.ax` does not reject these forms, so they are silently wrong until this task: generic free functions, `impl A` without parameters, `size_of<A<3>>()` (0), and `len(a.v)` outside
  such methods. All of them must give the value of the instance.

## Acceptance
- [ ] `tests/run/const_generic_arrays` (interp, native, native-O1; exact stdout): both programs, two values of `N` in one program, neighbouring locals unchanged after writing every element,
  `size_of` of the instances, `N` read as a value in a free function and in a method, an element with `Drop`,
  `[e; N]` and `len` in a generic free function, `len(a.v)` in `main`.
- [ ] The program with `free<0>()` and 33 unrelated structs (and with 0, 1, 64 and 200 of them) runs under `run --interp` with the right output and exit code; the report names the faulty write.
- [ ] No file `const_len.ax` and no reference to it is left.
- [ ] `tests/ui/const_generic_arrays`: `[1, 2]` for `A<3>`, and an index out of range that is a constant.
- [ ] Full task gate passes, failing ids within `_workspaces/baseline-failures.txt`, `0 WEAK-NATIVE` for the new tests.
- [ ] Report `_workspaces/reports/T598-report.md` with exact `## Files changed`.

## Out of scope
- Arithmetic on const parameters in types (`[N + 1]T`).

## Log
- 2026-12-22 created by architect (unblock-T558a, ADR-0067)
- 2026-12-23 orchestrator: value of a const parameter in bodies (T558b-report.md round 1)
- 2026-12-23 orchestrator: `[e; N]` in methods, derives on `[N]T` members (T558b-qa.md round 1); priority 160 -> 20 because results are silently wrong
- 2026-12-23 architect (unblock-T528a): notes of T558b-report.md round 2 (const_len.ax, heap corruption, forms that are not rejected)
