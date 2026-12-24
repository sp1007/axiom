# T651b QA report

## Round 0

Compiler under test: `build-snap-T651b/build/axiomc2.exe`, sha256 `db7a708d3c2e9270...`, on 1e2586b2 (with T799k). Its
build log says FIXED-POINT (O1) OK, STAGE0-GUARD OK and BUILD-AXIOMC OK. Linux: WSL
Ubuntu-26.04. "Linux exit 11/139" is SIGSEGV.

### Findings (must fix)

**F1. The task's own test `run/linux_x64/freestanding.test` fails with T799k** (acceptance: task tests pass; Scope:
freestanding `@entry`). `linux_x64.py ... freestanding` -> `freestanding -O0: exit 11, expected 5`.
gdb: `sys3+22: movaps %xmm6,-0x50(%rbp)`, `rbp = 0x7fffffffe138`, called from `kstart`.
Cause: the kernel enters the image with `rsp % 16 == 0`; every compiled function assumes 8 (after a `call`, AXS-ELFS-005).
`e_entry` is the `@entry` function itself. T799k only made it visible: a freestanding program with `f32x4` crashes the
same way with the compiler from before T799k (`from_array: movaps %xmm6,-0x20(%rbp)`), in safe code.
Needed: `@entry` must run with the alignment that generated code expects (aligned prologue, or a small entry stub).
Decide in the same fix what a returning `@entry fn -> i32` does: SPEC-52 allows it, Windows exits with the value, Linux
jumps to address `argc` and crashes. AXS-ELFS-004 says "directly", so a stub needs an architect note.

**F2. `--stack-protector strong` and `--hardened` build a program that crashes at once** (exit 139, no output, -O0 and
-O1; Windows: 42). gdb: `println+15: mov %gs:0x14,%r11`: the canary comes from the Windows TEB. AXS-ELFS-058: "a crash
at run time is a bug". Also `tests/run/hardened/zero_padding_repr_c.ax` crashes. Refuse the canary with
AX_TARGET_UNSUPPORTED_OP (naming the option), or take it from a Linux source.

**F3. A program function named `ExitProcess` is not called; the program ends instead** (silent wrong result in safe code).
`fn ExitProcess(code: u32) -> i32 { code as i32 + 1 }`, called with 3: Windows and the interpreter continue and give 4,
Linux exits with 3 before the next statement; -O0, -O1, and with the function in another module.
`compiler/driver/target_linux.ax:683` turns every external symbol of that name into `exit_group`, also when the program
defines it. The runtime's exit call and the user's name must stay apart.

**F4. `--format bin` is ignored**: `build --target x86_64-linux --profile freestanding --format bin` ends with exit 0 and
writes an ELF file (magic 7f454c46, 4688 bytes). The Linux branch in `pipeline.ax` comes before the FORMAT_BIN branch.
Without `--target` it writes the raw image. Support it (AXS-ELFS-038) or refuse it.

**F5. Foreign inputs `foo.o`, `foo.so` are ignored** (exit 0, file written, even when the input does not exist). These are the
Linux names of what AXS-ELFS-058 says is rejected; only `.obj`, `.lib`, `.a` are. The Windows target ignores them too
(older), but for Linux the acceptance list asks for this entry.

**F6. `@at(E) let` in a function gives `error[AX_LINK_UNDEFINED_SYMBOL]: VirtualQuery`**, without place or advice.
AXS-ELFS-058 names hosted `@at` items: AX_TARGET_UNSUPPORTED_OP with feature, place and what to do. No file is written.
The same kind of message appears when a thread function is only stored in a `static` table or a `[f; 3]` array
(`thread_yield` undefined): `linux_scan_body` does not look at repeat operands or static initialisers.

**F7. Evidence missing.** `_workspaces/artifacts/T651b` holds four build logs of other tasks (T524, T557, T577, T790), no
gate, memgate or build log of T651b. The report's "gate 337 PASS" and "MEMGATE PASS" could not be checked; I ran memgate
and samples myself (below). The next round needs a taskgate run with the final compiler and its log in place.

### Passed

| Check | Result |
|---|---|
| `linux_x64.py` basic / numeric / multi / examples | PASS 12, 28, 8, 6 builds; freestanding FAIL (F1) |
| `linux_target.py` | PASS 25 cases |
| Existing run/std tests built for Linux (300 picked, seed 23, -O0 or -O1), checked against their directives | 236 OK, 57 refused with a clear message, 4 no build, 3 bad (below) |
| Exit codes 0..255 by `main` and by `exit`, -O0 and -O1 | 256/256 |
| Panic, index out of range, division by zero, overflow | message on stderr, 101, as on Windows |
| Traits, closure, float, drop order, `read_dir`, 40 M element Vec | same as Windows |
| stdin/stdout 30 MB, file and pipe | byte-identical |
| `head -n1` on 200000 lines, `/dev/full`, closed stdout, directory as stdin | no crash, no hang; write error reported on `/dev/full` |
| Stack overflow | SIGSEGV on the guard page (Windows also dies without a message) |
| 1 GiB blocks until `heap_alloc` fails (`ulimit -v`) | null, program continues |
| argv, environment, paths in Vietnamese | PASS in the `basic` group |
| `--low-memory`, other directory with blanks and accents, absolute path | byte-identical |
| Output over a file that is running | replaced, rc 0, the running program ended normally |
| ELF (`readelf -a`, hosted -O0 and -O1; header and segments of one freestanding file) | no warning; R E / R / RW, stack RW; no interpreter, no dynamic section; no Windows name or path in the strings |
| Windows bytes, against a cached compiler of 1e2586b2 (differs only in another task's `verifier.ax`): 48 programs x 4 (-O0, -O1, --low-memory, obj) | 168 identical, 0 different, 24 refused identically |
| `memgate.py --corpus small` | MEMGATE PASS (5 workloads) |
| Smoke, `link/elf_image`, `run/linux_sys` (fork/execve/wait), `check_hardened_traps`: axtest -j 2 --no-cache | 52 results: 50 PASS, 0 FAIL, 2 SKIP |
| `taskctl changes T651b`; archcheck; harness_check | no REFUSED; 0 violations; HARNESS OK |

The 3 bad: `zero_padding_repr_c` (F2), `freestanding_box_vec` (returning `@entry`, F1), `process_memory` (follow-up).
The 4 without a build: three `tests/diff` files are not programs but point to another file (one tried on Windows: no `main` either), one is F6.

### Tests added (they fail until the findings are fixed)
`run/linux_x64/qa_linux_x64.test` (F1, F2, F3) and `ui/linux_target/qa_refused.test` (F4, F5, F6).

### Not checked
- `taskgate.py` as a whole, the `selfhost/driver` and `selfhost/obj_link_driver` groups, a full build of my own (the fixed point is read from the build log).
- Threads: refused on Linux, so not reachable. Atomics only as far as the 300 tests use them.
- Syscall wrappers under a debugger, except the crashes above. Windows stdin and 30 MB runs.
- AVX2 beyond the task's tests; a Linux without WSL.

### Follow-ups (not a reason for the verdict)
- `Vec` growth when memory runs out: SIGSEGV instead of a panic (`ulimit -v 200000`). std; Windows not tried.
- `process_memory_peak_bytes` is below `peak_private_bytes` on Linux, so `tests/run/mem_report/process_memory.ax` exits 3 (T651e).
- `--stack-reserve abc`, `0x100000`, `5000000000` are accepted and the default is used, without a message; not only for Linux.
- `extern "C" { static environ: usize }` without a definition builds and reads 0; the same on Windows and in the interpreter.
- `build` needs `-o` although AXS-ELFS-035 has a default name (only `--kind exe` uses it). `--help` is an unknown option, and
  `help` does not mention `--target`. For REQ-OWNER-014, `build x.ax --target x86_64-linux` should simply write `x`.
- `--implib x.lib` and unknown inputs such as `foo.txt` are ignored silently.
- Code generated in std for a thread is reported at the std line, not at the `spawn` call of the program.

## Files changed
- tests/run/linux_x64/qa_linux_x64.py
- tests/run/linux_x64/qa_linux_x64.test
- tests/ui/linux_target/qa_refused.py
- tests/ui/linux_target/qa_refused.test

Must fix: F1 (stack alignment at a freestanding `@entry`; own test fails), F2 (`--stack-protector`/`--hardened` crash),
F3 (`ExitProcess` hijacked), F4 (`--format bin`), F5 (`.o`/`.so` ignored), F6 (`@at` let message), F7 (evidence).

VERDICT: FAIL round=0

## Round 1

Compiler: `build-snap-T651b/build/axiomc2.exe`, sha256 `f1f765598199e1de...`, HEAD 975dcb80 plus the change set.
`pregate-build.log`: FIXED-POINT (O1) OK, STAGE0-GUARD OK (built by the orchestrator, not by me).

### Findings of round 0

| | Result |
|---|---|
| F1 | Fixed. `freestanding.test` and the `f32x4` entry pass; `-> i32` and `-> u32` entries end with their value (42, 77); `--profile kernel` works; a `@naked` entry is bound directly (`e_entry` = `go`, exit 9). AXS-ELFS-004 and -038 say so. |
| F2 | Fixed by refusal. `--hardened --stack-protector none`, the advice of the message, builds and runs; the reverse order is refused with the same advice. |
| F3 | Fixed. See "names" below. |
| F4 | Fixed. A raw image is written; hosted `--format bin` is still refused. In my sample the image differs from the one without `--target` only in where the panic trap lies, so the report's "byte-identical" holds only for some programs. |
| F5 | Fixed. Also refused: `x.O`, `x.So`, `libc.so.6`, `a/b.dll`, `x.LIB`. `lib.so.d/p.ax` and `-o out.so` still build. |
| F6 | Fixed. Place and advice also for a binding without a value, in a generic function and in a closure; a function held by a struct static, an `extern` table or `[f; 2]`. Ordinary `n as *mut T` casts are not refused, and `@at` in a freestanding image works. |
| F7 | The implementer's results table is empty and `round1-gate.log` is not valid. Replaced by my gate: `round1-qa-gate.log` and `.json`. |

**Names (F3).** Same result as expected on Linux at -O0 and -O1: function pointer, recursion, generic, closure, `extern "C"`,
static and static mut, `@no_mangle ExitProcess` and `_start`, two modules that each define `ax_main`, and a program
function `axiom_panic` next to a real panic (101, message intact). `--low-memory` gives the same bytes.
`@no_mangle ax_main` is a duplicate-symbol error, as on Windows.

### Task gate
`python tools/taskgate.py --task T651b --compiler build/axiomc2.exe --build-dir build --exclude-requires axiom0-internal -j 2`
-> `TASKGATE T651b exit=0`: 227 ids (own 19, affected 187, smoke 37; overlapping), `TOTAL 337 PASS 335 FAIL 0 SKIP 2`,
0 cached, BASELINE OK, archcheck 0 violations, MEMGATE PASS (5 workloads, heap_peak at most +0.8 %), WEAK-NATIVE 0 in the
task's tests. SKIP: `selfhost/drop/drop_oracle.test`, `unit/diag/diag_unit.test`. Affected set: the tool's derivation from the
changed files; 42 heavy selfhost ids are deferred to the periodic full run.

### Other checks

| Check | Result |
|---|---|
| Windows bytes against the cached compiler of exactly this HEAD: 73 programs x 4 modes | 280 identical, 0 different, 12 refused identically |
| Existing run/std tests built for Linux, 300 picked, seed 404 | 245 OK, 52 refused, 2 without `main`, 1 bad (`process_memory`, known, T651e) |
| The same, seed 23 | 232 OK, 64 refused, 3 without `main`, 1 bad (the same) |
| `taskctl changes T651b` | no REFUSED |

Test added: case `user_panic_name` in `qa_linux_x64.py`. The gate ran the file without it; run alone with the final compiler: PASS 5 cases.

### Not checked
A full build of my own, Linux without WSL, the 42 deferred ids, `extern "interrupt"` handlers.

### Follow-ups (older or minor)
- Windows: a program function named `axiom_panic` makes a later panic crash (0xC0000005), and one named `ax_main` is a
  duplicate-symbol error. Same class as F3; the renaming could serve Windows too.
- A project directory whose name ends in `.a` or contains `.so.` (`v.so.1`) is refused as a library; `.a` fails on Windows too.
- A std function only named in a table or `[f; n]` is not emitted on any target (also in the implementer's report).
- The follow-ups of round 0 stay open. The logs of T524, T557, T577 and T790 in the artifacts directory do not belong to this task.

VERDICT: PASS round=1
