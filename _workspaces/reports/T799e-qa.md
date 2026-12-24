# T799e QA

## Round 0

Scope as ordered: evidence verified from logs and hashes in `build-snap-T799e` (no rebuild, no second full gate); own work = diff
review, adversarial comparison HEAD compiler against new compiler, review of the new tests.

### Evidence verified
- HEAD compiler `_workspaces/artifacts/compiler-cache/axiomc2_O1_1cf6e591c9a0ba0e.exe` = sha256 f1c2eea0414016d9... (= `scratchpad/T799/base.exe`).
- New compiler `build-snap-T799e/build/axiomc2.exe`, `axiomc3.exe` = sha256 f397addef8d2598c... I re-hashed the files: equal.
- `scratchpad/T799e/build_T799e.log`: seed A (output of the HEAD compiler on the new bundle, -O1) has the same sha256 f397addef8d2598c as B and C;
  `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`, `BUILD-AXIOMC OK`. So the -O1 output is byte-identical.
- `scratchpad/T799e/gate.md`: `TOTAL 516 PASS 511 FAIL 0 SKIP 5 XFAIL 0`, BASELINE OK, archcheck clean, MEMGATE PASS, 0 WEAK-NATIVE of the task, exit 0.
- The changed files in the main tree equal those of the snapshot (`cmp`), so the tested source is the one to be committed.
- memgate b2 at +1.9 % is not caused by this task: `build --mem-report` of `examples/json_fmt` gives 13,889,800 arena bytes with the HEAD compiler
  and 13,889,787 with the new one (13 bytes: length of the compiler path). The 2 % margin was used up by earlier commits (note for the architect).
- -O0: in the implementer's report and `scratchpad/T799e/cmp.log`; I hashed `o0_new.exe` and `o0_old.exe` myself: both sha256 2a5e523eed5f4808...,
  28,471,808 bytes, identical. `typeck` in these runs (one each, on a loaded machine): 611 s -> 33 s wall.

### Diff review (`compiler/types/check/unsafe_check.ax`)
- Match rule: the same condition is applied to the same items in the same order. A symbol that is set but unknown returns null without a try
  by name, as before. `@tls` items and non-`mut` statics are left out by the same filter; only top-level items, as before.
- The walk reads the HIR only; no item, symbol or flag changes between the collection and the lookups.
- Map keys: item addresses are even (alignment 8), symbol keys are odd, `usize` is 64 bits so the shift loses nothing: no collision.
  The first node wins for both kinds, as in the two linear passes; address before symbol. All nodes have an item (`count` = filled nodes).
  Symbol 0 is neither inserted nor looked up. Duplicate symbols (generic or trait clones): the first, as before.
- Map: one owner (moved into the graph, returned by value). `typeck_check_safety_profile` has no return between build and free; nothing uses it later.
  With no function the capacity is 0, and get and free both handle that.
- Casts: `SecOsGraph` is the only struct whose layout changed, and `sec_check_single_item` had the only cast of a field address to it; it now uses
  the address of the whole value. The other casts (`HirFile`, `Thir`, `StrInterner`, `DiagSink`) are of structs that are not changed. All three
  `SecBodyWalkCtx` literals set `os_graph` to that pointer, so the new dereference in the path case cannot be null.
- Diagnostics are reported by the walk, which is unchanged: same order.

### Adversarial comparison
`python scratchpad/T799e-qa/gen.py`: 69 programs, `check` with both compilers (exit code, stdout and stderr byte for byte); accepted ones
are also built with both, and the executables compared: **69 the same, 0 different**; 62 rejected, 7 accepted.
Covered: functions, methods, trait default bodies, generic functions and impls, closures (nested), const and static initialisers, comptime blocks and
functions, `@thread_local`, shadowing by let, parameter, closure parameter, pattern and loop variable, use before declaration, 40 statics, duplicate names,
extern static, `@forbid_unsafe` on module, item and impl, `@allow_unsafe` conflict; profiles system, safe and sandbox; sandbox graphs with recursion, cycles
(functions, methods, across modules), two authorities, trait dispatch, capability gates, same function name in two modules (both orders);
several files: same static name, only in another file, `use ... as`, module alias, nested module, private and unknown names.

### New tests
- Last item missing from the list: `positions.ax`, `comptime.ax`, `sandbox.ax` and `b.last()` use a static that is the last one of the program or file, with an
  expected error per use, so they would fail. Shown live: with the directive of the `use_last` line removed (snapshot only, restored) the runner
  reports `unexpected diagnostics: ERROR AX_SEC_UNSAFE_FORBIDDEN at line 19`, FAIL.
- Match by name instead of symbol: `b.SHARED` (immutable) next to `a.SHARED` (mutable) would get an unexpected error, and so would the shadowing local
  and parameter in `shadowed.ax`. A compiler with a mutation was not built (needs a full bundle compile); this is reasoned from the test text.
- `sec_os_find_node` had no test of the task. Added `qa_call_graph`; `qa_bodies.ax` adds default, generic, closure and const bodies.
  7/7 PASS with the HEAD compiler and with the new one (`axtest --filter ui/static_mut_lookup --no-cache -j 1`).
- `typeck_growth`: a ratio of times, not a counter. Both sizes are measured in turns, minimum of 3, and only 3 bad rounds in a row fail. With two
  or more other compiles running I measured 5.69 (limit 12, before the change 33): tolerant of load, not strictly independent of it. The task allows this form.

### Notes (not findings)
- `typeck_growth.test`: `stdout-contains: typeck growth` also matches the line `FAIL typeck growth`; the exit code decides, so the test is still valid.
- Existing behaviour, the same in HEAD: `comptime { unsafe { T } }` with a `@thread_local static mut`, and a `comptime fn` that reads a `static mut` through an
  ordinary function, are accepted. See Follow-ups.

## Follow-ups
- architect: decide whether comptime may read a `static mut` through an ordinary function or a `@thread_local static mut` (programs `ct_transitive`, `ct_tls`);
  a direct use is rejected with AX_CTM_CAPABILITY_DENIED.
- architect: memgate b2_json_fmt_O1 is at +1.9 % of 2 % in HEAD already.

## Files changed
- tests/ui/static_mut_lookup/qa_bodies.ax
- tests/ui/static_mut_lookup/qa_call_graph/axiom.toml
- tests/ui/static_mut_lookup/qa_call_graph/src/main.ax
- tests/ui/static_mut_lookup/qa_call_graph/src/a.ax
- tests/ui/static_mut_lookup/qa_call_graph/src/b.ax

VERDICT: PASS round=0
