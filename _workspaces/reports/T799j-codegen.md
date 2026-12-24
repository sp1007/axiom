# T799j — why small programs are slower than C, and what to change

## Tóm tắt
17 cặp chương trình nhỏ Axiom/C cho thấy mã `-O1` của Axiom chậm hơn gcc `-O1` khoảng 11 đến 13 lần (trung bình nhân); tệ nhất là nhân ma trận (55 đến 60 lần) và iterator (khoảng 40 lần). Kết quả tính của cả 17 cặp đều đúng.
Nguyên nhân chính: mọi biến nằm trong bộ nhớ chứ không ở thanh ghi, mọi điều kiện đi vòng qua một byte trong bộ nhớ, kiểm tra tràn số tính phép cộng hai lần, và không có inline. `-O2` cho ra file giống hệt `-O1`.
Ba thay đổi thử nghiệm (biến vào thanh ghi, nối so sánh với lệnh nhảy, dùng lệnh `mul`) đưa tỉ số trung bình từ 12,7 xuống 7,2 và file axiomc từ 12,98 MB xuống 9,45 MB.
Mục 8 có các bản nháp task theo thứ tự nên làm. Đã phát hiện một lỗi sai kết quả ở `-O1` với biến thread-local (T799k).

## 1. How it was measured
- `python tools/bench/vs_c/run.py --axiomc <axiomc> --std-root <std>`: 17 pairs, one thing each. All five programs of a pair must print the same text, otherwise the command fails.
  The interpreter gave the same results as C too (run separately, with fewer rounds).
- Compiler: HEAD plus the T799e patch, built at `-O1`. gcc of MSYS2 ucrt64, `-O1` and `-O2`. The C functions that match an Axiom function are `noinline`, so C pays for the same calls; helpers of one line are `static`.
- CPU time of the process, seven alternating runs, minimum. Every program is repeated until `-O1` and C take at least 0.4 s. **The machine was busy all the time** (a self-build and two other agents), so the slowest run
  is often twice the fastest ("spread"). Read the ratios as "about 20", not "21.3"; differences below 30 % mean nothing.
- `-O2` gives the same executable as `-O1`, byte for byte, for all 17 programs.

## 2. Results (ns per round, smaller is better)
| program | `-O0` | `-O1` | gcc `-O1` | gcc `-O2` | `-O1` / gcc `-O1` | `-O1` / gcc `-O2` | spread |
|---|---|---|---|---|---|---|---|
| matrix | 1640625 | 1035156 | 18921 | 18311 | **54.7** | 56.5 | 95 % |
| iter_chain | 43750 | 34375 | 854 | 879 | **40.2** | 39.1 | 39 % |
| generic_fn | 30469 | 19531 | 879 | 879 | **22.2** | 22.2 | 67 % |
| bounds_gather | 22656 | 10938 | 513 | 488 | **21.3** | 22.4 | 89 % |
| array_sum | 16016 | 8594 | 403 | 201 | **21.3** | 42.7 | 107 % |
| slice_sum | 17969 | 8789 | 415 | 452 | **21.2** | 19.5 | 82 % |
| sort_insert | 35156 | 17969 | 928 | 879 | **19.4** | 20.4 | 70 % |
| bytes_clear | 42188 | 20312 | 1221 | 39.7 | **16.6** | 512.0 | 104 % |
| closure_call | 21875 | 12891 | 854 | 854 | **15.1** | 15.1 | 45 % |
| div_shift | 641 | 250 | 18.1 | 16.6 | **13.8** | 15.1 | 53 % |
| vec_push_index | 73438 | 46875 | 5078 | 4883 | **9.2** | 9.6 | 55 % |
| hash_map | 1156250 | 552083 | 59896 | 62500 | **9.2** | 8.8 | 70 % |
| enum_match | 188 | 117 | 19.5 | 15.6 | **6.0** | 7.5 | 104 % |
| string_build | 109375 | 59896 | 12370 | 9440 | **4.8** | 6.3 | 105 % |
| fib_calls | 2213542 | 1302083 | 390625 | 268555 | **3.3** | 4.8 | 88 % |
| float_loop | 716 | 309 | 114 | 114 | **2.7** | 2.7 | 77 % |
| struct_pass | 40.6 | 19.5 | 16.0 | 12.5 | **1.2** | 1.6 | 100 % |

Geometric mean of the ratio to gcc `-O1`: **11**. Two programs are at or below 3 (struct passing, float loop), recursion is just above. `bytes_clear` against gcc `-O2` says nothing: gcc replaces the loop by `memset`.

## 3. What the compiler really does at `-O1` and `-O2`
**MIR passes that `build` runs:** constant folding, dead code elimination, CFG simplification with block merging, and specialisation of calls with constant arguments. `-O2` sets the same flag as `-O1` (compiler/driver/opts.ax, about 2501).
**Back end at `-O1`:** instruction selection with address folding, constant folding and if-conversion, linear-scan register allocation, a peephole pass.
There is **no inlining, no scalar replacement, no loop pass, no common subexpression elimination and no bounds-check removal** in any build.

**What the register allocator holds:** only values computed and used inside one statement. Every variable of the program, and every temporary of MIR, has its own stack slot; each use is a load and each assignment a store.
The allocator never sees slots (LIR addresses them with `stack_addr`), so registers rbx, rsi, rdi and r12 to r15 are almost never used.

### Optimiser modules
19 modules in `compiler/opt/` besides the three passes above; about 67,600 lines. None is called by `build`.

| module | what it does | tests | input | could it run on MIR as it is? |
|---|---|---|---|---|
| optir | MIR to SSA form and back, dominators, MemorySSA | yes | MIR | yes: it is the bridge; `inspect` uses it |
| scalar | constant propagation, common subexpressions, dead code | yes | OptIR | yes, `scalar_optimize_mir_body` goes MIR, OptIR, MIR |
| memopt | store-to-load forwarding, dead stores | yes | OptIR | yes, `memopt_optimize_mir_body` |
| bce | bounds-check removal by ranges | yes | OptIR | yes, `bce_optimize_mir_body` |
| loops | loop discovery, canonical loops, induction variables | yes | OptIR | yes (`loops_simplify_mir_body`) |
| loop_xform | invariant code motion, unrolling, unswitching | yes | OptIR | yes, `loop_xform_optimize_mir_body` |
| vectorize, slp | loop and straight-line vectorisation | yes | OptIR | wrappers exist (`loop_vec_optimize_mir_body`, `slp_vec_optimize_mir_body`), but nothing calls the lowering of their vector instructions (`lir/vec_lower`) |
| escape | escape analysis, heap to stack | yes | OptIR and MIR | yes, `escape_optimize_mir_body` |
| sroa | splits aggregates into fields, copy removal | yes | MIR | yes, `sroa_optimize_mir_in_place` |
| inline | call graph, inliner | yes | MIR call graph | yes, but needs all bodies of the program at once; `build` lowers them one by one |
| ipa, devirt | specialisation, tail calls, direct calls | yes | MIR call graph | as `inline` |
| lto, pgo | whole-program pruning, profiles | yes | call graph | as `inline`; not needed for these programs |
| alias, effects, passmgr | analyses and bookkeeping for the others | yes | OptIR | no use alone |
| bisect | finds the pass that breaks a program | yes | list of passes | used by `axiomc test`; not an optimisation |

"Tests" means that tests/run/opt_* or tests/conformance/p15 use the module. Those tests call the module directly; **no test compiles a whole program through any of them**, so expect bugs at the first wiring.
What each module does is taken from its own header and entry points; I did not run them.

## 4. Causes, with machine code
### A. Variables live in memory (all 17 programs)
The loop counter of `array_sum`, `i += 1` without its overflow check:
```
mov  r11,[rbp-0x60]      ; load i
add  r11,0x1
mov  rcx,r11
mov  [rbp-0x60],rcx      ; store i
jmp  <loop head>         ; which starts with: mov rax,[rbp-0x60]
```
Store followed by load of the same address typically costs 4 to 5 cycles each time round, whatever else the loop does.

### B. Every condition goes through a byte in memory (all 17)
`while i < 1024`:
```
cmp  rax,0x400
setb al
and  rax,0x1
mov  rcx,rax
mov  BYTE PTR [rbp-0x80],cl
xor  rcx,rcx
mov  cl,BYTE PTR [rbp-0x80]
shl  rcx,0x38
shr  rcx,0x38
mov  r11,rcx
mov  r10,r11
cmp  r10,0x1
jne  <exit>
```
gcc: `cmp` and `jne`. The code that joins compare and branch exists (`isel_emit_cond_flags_for_branch`), but the forwarding before it (`isel_opt_pass3_aliases`) accepts only 8-byte values, and a `bool` has one byte.

### C. Overflow checks compute the sum twice and use two such bytes (nearly all)
`s += x` in `array_sum`:
```
add  rax,r10             ; first sum, for the check only
seto al
and  rax,0x1
  ... store byte, load byte, xor 1, store byte, load byte (17 instructions) ...
cmp  r11,0x1
je   ok
  ... call of the panic, in the middle of the loop ...
ok: mov r11,[rbp-0x40]
mov  r10,[rbp-0x90]
mov  rax,r11
mov  rcx,r10
add  rax,rcx             ; second sum, the result
```
One element of `array_sum` takes about 100 instructions; gcc `-O1` needs 5. Three checks (bounds, `s`, `i`) make up about three quarters of them.

### D. Unsigned 64-bit multiplication: 25 instructions to detect overflow (matrix; every `usize` product)
`i * N` in `matrix`:
```
mov r8,rax ; shl r8,0x20 ; shr r8,0x20 ; mov r9,rax ; shr r9,0x20 ; mov r10,rdx ; shl r10,0x20 ; shr r10,0x20
mov r11,rdx ; shr r11,0x20 ; mov rax,r9 ; imul rax,r11 ; ... four imul and about 20 shifts and moves ...
```
The processor's one-operand `mul` sets the overflow flag itself: `mul r11 ; seto al`. The encoder already has it (used for `i128`). The inner loop of `matrix` runs this twice per step.
It also hits std: `len * size_of<T>()` when a `Vec` is freed.

### E. No inlining (iter_chain, vec_push_index, generic_fn, closure_call, hash_map, string_build)
`iter_chain` makes two calls per element and hands each `Option<i32>` back through memory; `generic_fn` calls `pick`, which calls `better`; `vec_push_index` calls `vec_len` and `vec_get_ptr` per element.
`vec_len` is 12 instructions for one load. In `closure_call` the closure is also called through a pointer although it is known. The end of `Range.next`, and what the caller does with the result:
```
mov  DWORD PTR [rbp-0x10],ecx   ; Some
...
mov  DWORD PTR [rax+0x4],ecx    ; the number, rax = rbp-0x10
mov  rax,QWORD PTR [rbp-0x10]   ; both halves read as one: waits for both stores
add  rsp,0xc0 ; pop rbp ; ret
mov  r11,rax ; mov rcx,r11 ; mov QWORD PTR [rbp-0x40],rcx ; mov ecx,DWORD PTR [rbp-0x40] ...
```

### F. Unsigned division by a variable is built from a signed one (div_shift; variable divisors only)
`isel_emit_udiv_urem` halves the number, uses `idiv` and corrects the result: about 25 instructions. The encoder has `div`. `x % d` in `div_shift`:
```
mov r8,r11 ; mov r9,r10 ; shr r10,0x3f ; mov r11,r10 ; sub r11,0x1 ; mov rax,r8 ; shr rax,1 ; and rax,r11 ; xor rdx,rdx
idiv r9
shl rax,1 ; shl rdx,1 ; xor r11,r11 ; sub r11,r10 ; or r11,0x1 ; and r8,r11 ; or rdx,r8 ; cmp rdx,r9 ; setae cl ; ...
```
Division by a constant is good (multiply and shift), but the checks remain:
`x % 200` still tests `1 == 1` (divisor not zero) and "divisor is -1 and the number is the minimum".

### G. Small things
- `mov reg, imm64` (10 bytes) for constants such as 0 and 1.
- `xor rcx,rcx; mov cl,[m]; shl; shr` instead of one `movzx`; the same for `movsxd`.
- Binary operations copy both operands to rax and rcx first.
- The panic call stands inside the loop instead of after the function.
- Floating-point values travel through rcx: `mov rcx,[m]; movq xmm0,rcx`.

## 5. Cause per program
| program | ratio | causes (section 4) | the main one |
|---|---|---|---|
| matrix | 55 | A, B, C, D | D and C: one inner step does `a[i*N+k] * b[k*N+j]` with 2 checked `usize` multiplications, 4 checked additions, 1 checked signed multiplication and 2 bounds checks, 383 instructions, 70 of them touch the stack frame; gcc `-O1` needs 7 |
| iter_chain | 40 | A, B, C, E | E: per number one call of `Range.next`, per odd number one of `Odds.next`; each returns an `Option<i32>` that is written to memory in two halves and read back whole, which processors usually cannot forward from the store buffer |
| generic_fn | 22 | A, B, C, E | E and C: two calls per element for one comparison |
| bounds_gather, array_sum, slice_sum | 21 | A, B, C | C: three checks per element |
| sort_insert | 19 | A, B, C | B: two bounds checks and the `&&` per step |
| bytes_clear | 17 | A, B, C | B: three conditions per byte |
| closure_call | 15 | A, B, C, E | C and E: a call through a pointer per element |
| div_shift | 14 | A, B, C, F | C; F only once per number, for `% d` |
| vec_push_index | 9 | A, B, C, E | E: `vec_push`, `vec_len`, `vec_get_ptr` are calls |
| hash_map | 9 | A, B, C, E | not separated; the C table is also simpler than the one of std, so part of the 9 is the library |
| enum_match | 6 | A, B | A: the value is copied again in the callee, and its tag is loaded, stored and loaded again for every arm |
| string_build | 5 | A, B, E | not separated: calls per character, loops and allocation in std |
| fib_calls | 3.3 | A, B, C | C: three checks per call |

"Main one" is my reading of the machine code, except where section 7 measures it.

## 6. Ranking
Number of the 17 programs in which the cause is in the hot loop:

| rank | cause | programs | draft |
|---|---|---|---|
| 1 | A: variables in memory | 17 | 1 (T799l) |
| 2 | B: conditions through a byte in memory | 17 | 2 |
| 3 | C: overflow check computed apart from the result, panic inside the loop | nearly all | 4 |
| 4 | E: no inlining | 6 | 5 |
| 5 | G: long instructions, needless copies | 17, small effect each | 6 |
| 6 | D: multiplication check | 1 here, every `a[i * n + j]` and `Vec` in real programs | 3 |
| 7 | F: unsigned division | 1 | 3 |

## 7. Prototypes and their numbers
Three changes, each on top of the one before, in a private copy of the compiler (HEAD plus the T799e patch): **slots** (draft 1 with the thread-local fix), **bool** (draft 2), **mul** (the multiplication half of draft 3).
Nanoseconds per round, `-O1`, all versions run alternately, minimum of seven:

| program | before | + slots | + bool | + mul | gcc `-O1` | ratio before | + slots | + bool | + mul | spread |
|---|---|---|---|---|---|---|---|---|---|---|
| matrix | 1621094 | 1230469 | 781250 | 625000 | 26855 | 60.4 | 45.8 | 29.1 | 23.3 | 40 % |
| iter_chain | 43750 | 34375 | 25000 | 25000 | 1050 | 41.7 | 32.7 | 23.8 | 23.8 | 31 % |
| slice_sum | 15820 | 11719 | 8594 | 7812 | 525 | 30.1 | 22.3 | 16.4 | 14.9 | 22 % |
| generic_fn | 21875 | 19531 | 17969 | 17969 | 928 | 23.6 | 21.1 | 19.4 | 19.4 | 61 % |
| bounds_gather | 14844 | 8984 | 6641 | 6641 | 635 | 23.4 | 14.2 | 10.5 | 10.5 | 71 % |
| sort_insert | 31250 | 23438 | 14062 | 14844 | 1367 | 22.9 | 17.1 | 10.3 | 10.9 | 50 % |
| array_sum | 9375 | 6641 | 6250 | 5859 | 464 | 20.2 | 14.3 | 13.5 | 12.6 | 79 % |
| bytes_clear | 30469 | 21875 | 13281 | 14062 | 1807 | 16.9 | 12.1 | 7.4 | 7.8 | 59 % |
| closure_call | 12109 | 8984 | 7422 | 6641 | 854 | 14.2 | 10.5 | 8.7 | 7.8 | 71 % |
| div_shift | 219 | 164 | 117 | 141 | 16.6 | 13.2 | 9.9 | 7.1 | 8.5 | 87 % |
| vec_push_index | 84375 | 73438 | 64063 | 71875 | 7227 | 11.7 | 10.2 | 8.9 | 9.9 | 24 % |
| hash_map | 937500 | 697917 | 572917 | 583333 | 80729 | 11.6 | 8.6 | 7.1 | 7.2 | 24 % |
| enum_match | 141 | 105 | 85.9 | 82.0 | 21.0 | 6.7 | 5.0 | 4.1 | 3.9 | 77 % |
| string_build | 108073 | 82031 | 62500 | 50781 | 18880 | 5.7 | 4.3 | 3.3 | 2.7 | 62 % |
| fib_calls | 1432292 | 1171875 | 911458 | 846354 | 439453 | 3.3 | 2.7 | 2.1 | 1.9 | 64 % |
| float_loop | 342 | 277 | 228 | 244 | 122 | 2.8 | 2.3 | 1.9 | 2.0 | 86 % |
| struct_pass | 34.4 | 25.8 | 19.5 | 18.8 | 16.8 | 2.0 | 1.5 | 1.2 | 1.1 | 42 % |
| **geometric mean** | | | | | | **12.7** | **9.7** | **7.4** | **7.2** | |

The gcc column was measured again in the same runs, hence the differences from section 2. "Spread" is the slowest run against the fastest, for the worst column: the machine was busy.
The `mul` step does not change the code of `array_sum`, and its two times differ by 6 %: read differences of that size as noise.

Instructions in the innermost loop (panic calls not counted) and, in brackets, how many of them use the stack frame:

| loop | before | + slots | + bool | + mul | gcc `-O1` |
|---|---|---|---|---|---|
| matrix, inner | 383 (70) | 333 (4) | 265 (4) | 173 (4) | 7 |
| array_sum | 101 (26) | 85 (2) | 65 (2) | 65 (2) | 5 |
| iter_chain, `for` body without the calls | 134 (32) | 109 (3) | 84 (3) | 84 (3) | |

Size of axiomc.exe, built by the compiler of that step: 12.98 MB before, 10.78 + slots, 9.50 + bool, 9.45 + mul. At every step the compiler reached its fixed point (the compiler built by itself builds the same file again).
Peak commit of a self-build: 922 MB before, 917 with slots, 917 with bool, 917 with mul. So the memory of register allocation holds for the largest function of the compiler; its number of blocks and registers was not counted (T799l).

**Self-build time: no gain claimed.** Single runs, under changing load, sources of about the same size: 196 s CPU before, 108 s with slots, 143 s with bool, 154 s with mul. T799l measures this alternately.

**Checked against the interpreter, at `-O0` and `-O1`:**
- slots: 17 tests of tests/run/basic and 389 others (drop, SIMD, `i128`, panic, enum, closure, slice, 21 async, 68 numeric, ...): `-O0` and `-O1` agree in all of them, and with the interpreter except in tests written for the interpreter only
  (its undefined-behaviour checks, step and depth limits). The list of differences is the same as with the compiler before the change;
- all three steps together: the other 1227 programs of tests/run: 1158 give the same output and exit code in the interpreter, at `-O0` and at `-O1`. The 68 that differ are all marked `modes: interp` (undefined behaviour, polling a cancelled future, step limit), and one was skipped.
  The run was stopped once and continued with one job at a time;
- random programs (`tools/bench/vs_c/fuzz_native.py`): 60 (seeds 1 to 60) and 150 (seeds 1000 to 1149) with slots, the 150 again with bool and with mul: no difference. The generator has not been shown to find a planted error yet; T799l should break one clobber mask and see it fail;
- the thread-local reproducer prints 1015 at `-O1` (7 before); 2^32 * (2^32 - 1) and the overflow of 2^32 * 2^32 behave as in the interpreter.

Tests marked `modes: native` (21 in all of tests/run) were compared without the interpreter. The comparison looks at output and exit code only; other directives of the tests (stderr, expected files) were not evaluated.

**Not checked:** the full test suite (tests/selfhost, tests/ui and others), tests/std, the Linux target. Tests with `--panic unwind` ran, but slots and bool do not apply to them.

## 8. Draft tasks, in order
Common to all: **the interpreter, `-O0` and `-O1` give the same output and exit code** for every run test of the task, for `tools/bench/vs_c` and for `tools/bench/vs_c/fuzz_native.py` (seeds 1 to 60 and 1000 to 1149, plus 200 new ones);
the compiler built by itself reaches its fixed point (B == C); peak memory of the self-build grows by less than 5 %. Ratios are `-O1` against gcc `-O1`.

### Draft 0 — thread-local access clobbers rax and rcx (on the board: T799k)
Wrong result at `-O1` today. Part of `slot_to_vreg.patch` (the three `X64_MI_TLS_ADDR` changes in frame.ax). It must be in before draft 1, or with it.

### Draft 1 — scalar variables in registers (on the board: T799l)
- **Goal:** a slot that is only loaded and stored as a whole becomes a virtual register, so that the linear scan sees it.
- **Files:** compiler/target/x64/isel.ax, compiler/target/x64/frame.ax; tests/run/slot_regs/.
- **Patch:** `_workspaces/parked/T799j/slot_to_vreg.patch` (the measured version). Applied to HEAD without changes.
- **Acceptance:** `array_sum`, `slice_sum`, `bounds_gather`, `sort_insert` at least 1.25 times faster than before; axiomc at least 10 % smaller. The self-build time is measured alternately with the compiler before; the block and register counts of the largest function are reported.
- **Traps, and what I know about each:**

| trap | state |
|---|---|
| slot read before every path has written it | The register is then live from the function entry; liveness handles it. Covered by the random programs (variables assigned in both arms) and trap/t1; the language itself rejects reads of unset variables |
| narrow types | The register may hold garbage above the value. Every load of the slot extends again, every store writes the whole register. Random programs cover all widths |
| values live across calls | Allocator uses rbx, rsi, rdi, r12 to r15 or spills. Before this change such values were rare, so **every clobber mask of an instruction matters now**. TLS_ADDR was wrong; I compared the others with their expansion by reading only |
| panics, `drop` | With `--panic unwind` the compiler lowers every function without optimisation (compiler/lir/builder.ax:8942, T523), so nothing is promoted there. With abort, a drop flag is a normal `bool`; the drop tests and the random programs with dropped values pass |
| async frames | 21 of 84 async tests ran and passed; state lives in the future, not in slots |
| i128, SIMD | Never promoted (only sizes 1, 2, 4, 8). Tests pass |
| f64, f32 | Promoted into xmm registers; tests and random programs pass (f32 by one test only) |
| inline asm | Operands use the address, so such slots stay in memory; everything else is spilled round it. Only two native tests exist: write more |
| two slots that share memory | LIR has no shared slots at this point; frame lowering shares later, and promoted slots take no frame space |
| debug info | The compiler writes no variable locations (no DWARF or CodeView for locals), so nothing can name a slot. When debug info for locals comes, it must take the register |
| slot 0 (return value) | Not promoted in the patch; later step |

- **Risk:** medium. A wrong mask gives a wrong result without an error. Run the full suite.

### Draft 2 — join compare and branch: let `bool` be forwarded
- **Goal:** a condition no longer goes through a byte slot.
- **Files:** compiler/target/x64/isel.ax (`isel_opt_pass3_aliases`); tests/run/bool_forward/.
- **Patch:** 26 lines, below. A stored `bool` is used directly when its defining instruction leaves exactly 0 or 1 in the register (compare, overflow test, `not` of such a value, load). A `bool` returned by a call does not qualify: its upper bits are not defined.
- **Acceptance:** `while i < n` compiles to `cmp` and one conditional jump; `sort_insert` and `bytes_clear` at most 12; axiomc at least 8 % smaller than after draft 1.
- **Risk:** low. Trap: a new LIR instruction with a `bool` result must be added to the list only if it is normalised.
- Needs draft 1 only for the measured numbers, not to work.

### Draft 3 — overflow of unsigned multiplication with `mul`; unsigned division with `div`
- **Goal:** replace the 25-instruction sequences in `isel_emit_uoverflow` (64-bit case) and `isel_emit_udiv_urem`. Leave out the test for zero and for "-1 and minimum" when the divisor is a constant.
- **Files:** compiler/target/x64/isel.ax; tests/run/numeric_mul_div/ (limits: 0, 1, 2^32 - 1, 2^32, 2^63, 2^64 - 1 in all pairs, for `*`, `/`, `%`).
- **Patch for the multiplication:** below, tested; the division is not written yet.
- **Acceptance:** `matrix` at most 25; `div_shift` at most 7.
- **Risk:** low. `mul` and `div` write rdx; the masks know both of them for `mul`, check `div`.

### Draft 4 — overflow and bounds checks, above all in index expressions
- **Goal:** `add; jo panic` for a checked operation whose result is used next. Today the sum is made once for the check and once for the value, and the check still costs `seto; and; xor; cmp; je` after draft 2. `a[i * n + k]` has three checks, `matrix` has eight or more per inner step.
- **How:** (a) `X64_MI_ASSERT` gets a condition code (today it always tests "equal"); an overflow or bounds test that feeds only an assertion sets the flags directly. (b) The value of the checked operation is used instead of computing it again.
  The check ends a block and the plain operation stands in the next one, so either MIR gets one "checked add" or the result stays in a vreg across the block. (c) Panic calls go to the end of the function.
- **Files:** compiler/target/x64/isel.ax, frame.ax, compiler/backend/session.ax; perhaps compiler/lir/builder.ax.
- **Acceptance:** `array_sum`, `slice_sum`, `closure_call` at most 5; `matrix` at most 10; `fib_calls` at most 1.7; text and exit code of every panic unchanged.
- **Risk:** medium: nothing may change the flags between the operation and the jump (peephole and spill code run in between).
- Removing checks that can be proved (`bce_optimize_mir_body`) is a later step.

### Draft 5 — inline small functions; return `Option<i32>` in a register
- **Goal:** calls to functions of a few instructions (`vec_len`, `Range.next`, closures passed to a generic function) disappear; an aggregate of up to 8 bytes is not built in memory only to be read back whole.
- **How:** two steps. First the return value: slot 0 of 8 bytes or less, written field by field, is put together with shifts in a register (or its fields become separate slots). Then inlining: decide between `compiler/opt/inline` (exists, needs the MIR of all functions at once)
  and a small inliner for leaf functions during lowering. Measure compile time and memory: it is the first pass that makes programs bigger.
- **Files:** compiler/target/x64/isel.ax (first step); compiler/opt/, compiler/driver/pipeline.ax (second).
- **Acceptance:** `iter_chain` at most 18 after the first step, 8 after the second; `generic_fn` at most 6, `closure_call` at most 3, `vec_push_index` at most 4; peak memory of the self-build grows by less than 5 %.
- **Risk:** high: `drop` order, `@inline(never)`, target features, recursion, a panic inside inlined code. After 1 to 4.

### Draft 6 — shorter instructions
- **Goal:** `mov r32, imm32` and `xor` for small constants, `movzx`, `movsxd`, no copy through rax and rcx when the allocator can choose, no extension of a value that was just extended.
- **Files:** compiler/target/x64/isel.ax, frame.ax (peephole), encode.ax.
- **Acceptance:** axiomc at least 10 % smaller; no program of vs_c slower.
- **Risk:** low, but many small places; each new form is checked against GNU `as`.

### Draft 7 — optimise programs built with `--panic unwind`
- **Goal:** such programs get registers too. Today `lir_lower_ext_opt` switches optimisation off for all their functions (T523, compiler/lir/builder.ax:8942); a test confirms that the loops of `array_sum` have the same instruction counts at `-O0` and `-O1`.
- **How:** first step: functions without a landing pad (nothing to drop, no `catch_unwind`) are optimised as with abort. The unwinder must then restore the saved registers of the frames it passes, so check that the unwind data describes them; if it does not, that comes first.
- **Files:** compiler/lir/builder.ax, compiler/target/x64/frame.ax, the writer of the unwind data.
- **Acceptance:** `array_sum` with `--panic unwind` at most 1.1 times the time with abort; all panic and catch_unwind tests at `-O0` and `-O1`; a test in which a caller keeps values in every saved register across a caught panic.
- **Risk:** high: an error shows only after a caught panic. After draft 1.

**Order:** 0, 1, 2, 3, 4, 6, 5, 7. Then common subexpressions and bounds checks by calling `scalar_optimize_mir_body` and `bce_optimize_mir_body`, first for one function chosen by a switch: these passes have never compiled a whole program.
All drafts except the second step of 5 change isel.ax or frame.ax, so they cannot run in parallel. The target ratios are estimates from the instruction counts, except where section 7 already reaches them.

### Patch of draft 2
```diff
--- a/compiler/target/x64/isel.ax	2026-12-24 14:10:55.284406200 +0700
+++ b/compiler/target/x64/isel.ax	2026-12-24 14:57:56.851169200 +0700
@@ -8231,6 +8231,30 @@
     }
 }
 
+// True when `v` is a `bool` whose defining instruction leaves exactly 0 or 1 in the whole register, so that a load of a slot
+// that holds it may use the register directly. The result of a call or a narrowing conversion does not qualify.
+fn isel_bool_def_is_normal(ctx: view<IselOptCtx>, lir: view<LirBody>, interner: view<TypeInterner>, v: u32) -> bool {
+    let mut cur = v;
+    let mut steps: u32 = 0u32;
+    while steps < 4u32 {
+        if (cur as usize) >= ctx.vreg_count || !isel_vreg_is_bool(lir, interner, cur) {
+            return false;
+        }
+        let di = unsafe { *(((ctx.def_inst as usize) + ((cur as usize) << 3)) as *mut *mut LirInst) };
+        if (di as usize) == 0 {
+            return false;
+        }
+        let k = unsafe { (*di).kind };
+        if k != LIR_INST_NOT {
+            return k == LIR_INST_LOAD || (k >= LIR_INST_ICMP_EQ && k <= LIR_INST_ICMP_UGE) ||
+                (k >= LIR_INST_SADD_OVERFLOW && k <= LIR_INST_UREM_OVERFLOW);
+        }
+        cur = unsafe { (*di).operand.v };
+        steps = steps + 1u32;
+    }
+    false
+}
+
 fn isel_opt_pass3_aliases(
     arena: mut_view<Arena>,
     ctx: view<IselOptCtx>,
@@ -8322,7 +8346,9 @@
                         let ld_ty = unsafe { (*inst).ty };
                         let slot_ty = unsafe { (*lir_slot_at(lir.slots, s)).ty };
                         let d_sz = x64_cached_type_size(TypeId { v: d_ty.v }, interner);
-                        if d_sz == 8u32 && ld_ty.v == d_ty.v && slot_ty.v == d_ty.v &&
+                        let st_v0 = unsafe { *((st_val_base + (s << 2)) as *mut u32) };
+                        let fw_ok = d_sz == 8u32 || (d_sz == 1u32 && isel_bool_def_is_normal(ctx, lir, interner, st_v0));
+                        if fw_ok && ld_ty.v == d_ty.v && slot_ty.v == d_ty.v &&
                            i > 0 && (dv as usize) < vcnt &&
                            (unsafe { *((cross_bb_base + (dv as usize)) as *mut u8) }) == 0u8 {
                             let st_vv = unsafe { *((st_val_base + (s << 2)) as *mut u32) };
```
### Patch of draft 3 (multiplication)
```diff
--- a/compiler/target/x64/isel.ax	2026-12-24 14:57:56.851169200 +0700
+++ b/compiler/target/x64/isel.ax	2026-12-24 14:32:38.196737800 +0700
@@ -2508,43 +2508,11 @@
             isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_SUB, 0, 2);
             isel_mi_ir(mut_view(*mi), mut_view(*mbb), X64_MI_SETCC, CC_B as i64, 0);
         } else {
-            isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_MOV, REG_R8, 0);
-            isel_mi_ri(mut_view(*mi), mut_view(*mbb), X64_MI_SHL, REG_R8, 32i64);
-            isel_mi_ri(mut_view(*mi), mut_view(*mbb), X64_MI_SHR, REG_R8, 32i64);
-            isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_MOV, REG_R9, 0);
-            isel_mi_ri(mut_view(*mi), mut_view(*mbb), X64_MI_SHR, REG_R9, 32i64);
-            isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_MOV, REG_R10, 2);
-            isel_mi_ri(mut_view(*mi), mut_view(*mbb), X64_MI_SHL, REG_R10, 32i64);
-            isel_mi_ri(mut_view(*mi), mut_view(*mbb), X64_MI_SHR, REG_R10, 32i64);
-            isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_MOV, REG_R11, 2);
-            isel_mi_ri(mut_view(*mi), mut_view(*mbb), X64_MI_SHR, REG_R11, 32i64);
-
-            isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_MOV, 0, REG_R9);
-            isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_IMUL, 0, REG_R11);
-            isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_MOV, 1, REG_R9);
-            isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_IMUL, 1, REG_R10);
-            isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_MOV, 2, REG_R8);
-            isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_IMUL, 2, REG_R11);
-            isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_IMUL, REG_R8, REG_R10);
-
-            isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_MOV, REG_R9, 1);
-            isel_mi_ri(mut_view(*mi), mut_view(*mbb), X64_MI_SHR, REG_R9, 32i64);
-            isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_OR, 0, REG_R9);
-            isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_MOV, REG_R9, 2);
-            isel_mi_ri(mut_view(*mi), mut_view(*mbb), X64_MI_SHR, REG_R9, 32i64);
-            isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_OR, 0, REG_R9);
-
-            isel_mi_ri(mut_view(*mi), mut_view(*mbb), X64_MI_SHL, 1, 32i64);
-            isel_mi_ri(mut_view(*mi), mut_view(*mbb), X64_MI_SHR, 1, 32i64);
-            isel_mi_ri(mut_view(*mi), mut_view(*mbb), X64_MI_SHL, 2, 32i64);
-            isel_mi_ri(mut_view(*mi), mut_view(*mbb), X64_MI_SHR, 2, 32i64);
-            isel_mi_ri(mut_view(*mi), mut_view(*mbb), X64_MI_SHR, REG_R8, 32i64);
-            isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_ADD, 1, 2);
-            isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_ADD, 1, REG_R8);
-            isel_mi_ri(mut_view(*mi), mut_view(*mbb), X64_MI_SHR, 1, 32i64);
-            isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_OR, 0, 1);
-            isel_mi_ri(mut_view(*mi), mut_view(*mbb), X64_MI_CMP, 0, 0i64);
-            isel_mi_ir(mut_view(*mi), mut_view(*mbb), X64_MI_SETCC, CC_NE as i64, 0);
+            // One-operand `mul` sets OF and CF when the upper half of the 128-bit product is not zero.
+            isel_mi_rr(mut_view(*mi), mut_view(*mbb), X64_MI_MOV, REG_R11, REG_RDX);
+            let m = isel_mi_r(mut_view(*mi), mut_view(*mbb), X64_MI_MUL, REG_R11);
+            unsafe { (*m).msg_len = 1; }
+            isel_mi_ir(mut_view(*mi), mut_view(*mbb), X64_MI_SETCC, CC_O as i64, REG_RAX);
         }
     }
     isel_mi_ri(mut_view(*mi), mut_view(*mbb), X64_MI_AND, 0, 1i64);
```


## 9. Found on the way
- **Wrong result at `-O1`:** thread-local access destroys rax and rcx, and the peephole pass and the allocator do not know it (reported, T799k). No other wrong result was found.
- **`--panic unwind` switches off register allocation**, so such programs run as at `-O0`. Drafts 1, 2 and 4 to 6 do not help them until draft 7.
- `let x: i32` followed by `if c { x = 1 } else { x = 2 }` is rejected ("cannot assign twice to immutable variable"), although each path assigns once. The obvious spelling should work (REQ-OWNER-014).
- `print_int(if c { 1 } else { 0 })` is rejected: the literals inside the `if` become `i32` although `i64` is expected. `print_int(1)` works.
- `fn pick<T: Copy + Better>(a: T, b: T) -> T { if a.better(b) { a } else { b } }` is rejected as "use of moved value", although `T` is `Copy`. That looks like the subject of T558a (tests/ui/copy_generic); I did not try its compiler.
- An element of a `view<[N]T>` is written `(*a)[i]`, an element of a slice `a[i]`; and passing `b` where `view<Self>` is expected needs `view(b)`.
- `Vec` has no `v[i]`; the obvious loop needs `unsafe { *vec_get_ptr(view(v), k) }`.
