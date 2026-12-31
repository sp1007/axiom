# Review of `muse`: T674 + T674a, T559b, T658, T662a

Imported up to `7919666c`, with two fixes made on import.

## Previous import (`2971f115`)
- `full_stage1_parity` (930 s) and `reduced_compiler` (124 s): PASS, run alone on the compiler of that import.
- CI of `main` was red for that push (a generated test in the CI list, my edit); green at `7347ea62`.

## T674 + T674a: accepted after one fix
T674 alone jumped to the wrong block in 36069 of 70041 small graphs; T674a rewrote the structuring.
- Own probe: 6000 random graphs of 3 to 32 blocks (switches up to 8 arms, nested loops), the printed plans read by a
  separate Python program with its own dominance test: no wrong jump, no reducible graph refused.
- **Fixed on import**: the search for a loop body queued a block once per edge on a 32-entry stack, so a large loop
  stopped the compiler with `index out of bounds`. New case `dense-loop` in `wasm32_exhaust` (the old code panics).
- A graph with an unreachable block is refused as BAD_CFG: T675 has to drop such blocks first.
- The 32-block limit is an error, not a wrong plan, but real functions are larger: T675 has to remove it.

## T559b: accepted
Own probe on Windows, -O0 and -O1 with equal output: nested tuples with `Drop` elements (clone, partial move, field
assignment, `Default`), every value dropped once; NaN order; `<` and `>=` on tuples still work.

## T658: accepted after a test fix, two notes for T659
- The emitted `.so` was loaded by the real Linux loader: exported symbol found, absent symbol not found. With the test
  image made executable, its PLT stub called `puts`.
- `.gnu.hash` with 40 symbols, 7 buckets, 4 bloom words, read by an independent lookup: 40 of 40 found, 0 of 500 absent
  names found.
- **Fixed on import** (test only): `.got` stood 8 bytes too late in the test image, which shifted `.got.plt` and every
  section name; the oracle ran the Linux program on Windows itself where WSL exists. It uses WSL now, a `readelf` error or
  warning fails it, and it loads the image with `dlopen`.
- Notes: `textrel_check` answers OK for unlisted types (COPY, IRELATIVE, non-local PC32; AXS-ELFD-018); the PLT32
  relocation of the `__tls_get_addr` call is not returned by `pic_emit_tls_gd`.
  They are now acceptance points of T659.

## T662a: accepted after one fix
- Operation, acquire/release parts and operand changes agree with AXS-A64-034/035, read rule by rule.
- **Fixed on import**: 11 rows inserted in the middle of `ISA_TABLE` moved the x86-64 rows, and the index guess in
  `isa_lookup` missed for every opcode from 400 on (a full scan per checked instruction, no wrong result). The offset is
  a named constant now and `isa_table` checks it.

## Checks
- CI of `muse` at `7919666c`: green on Windows and Linux.
- The compiler built from the previous import's compiler reaches its fixed point (O1): `ca6a9ae5cecdc2b2`. The stage that
  starts from axiom0 was **not** run on this machine (3.4 GB, stopped for lack of memory); `axiom0_parse_check` is OK and
  the CI of `main` runs the full chain.
- Broad pass with that compiler: TOTAL 10917, PASS 10892, FAIL 1, SKIP 24. The failure is `obj/elf_dyn` before the test
  fix above; `obj/` and `mc/` pass after it.
- archcheck 525 files, 0 violations; both CI list checks OK.
- `full_stage1_parity` and `reduced_compiler` not run for this import: due when the machine has 4 GB free.

## For Muse
1. A fixed-size work list needs a test at its limit: the largest input with the most edges.
2. Before adding rows to a table, look for code that computes an index into it.

## Reviewed, not imported: T558o, T564 (`bca1b186`)
- CI of `muse` is red for them (Windows bootstrap; Muse has T564z for it).
- **T558o: refused.** A closure that refills two members of one captured variable drops a value twice when a later call
  panics; with `Vec` members the native program crashes. Task T558x (priority 0). Loops, two closures over one variable, an
  owner that refills, two separate variables and a swap of two captures are right.
- T564: adapters keep the right drop order with droppable items (own probe, all three modes). `flatten` over a generator of
  generators passes the type checker and then fails to link, and capturing closures are refused: task T564a (priority 100).

## Correction
`b044c2e8` was pushed while `obj/elf_dyn` still failed in the test runner on this machine (CR in its result line), and this
report said it passed. Fixed in `73c367e1`; `obj/` and `mc/` pass 63 of 63 there.

## Large tests of the import up to `7919666c`
`build/stage1_bundle/full_stage1_parity` PASS (410 s) and `reduced_compiler` PASS (72 s), `--no-cache`, run alone.

## Reviewed early, waiting behind T558x: T564z, T678, T599k
- T564z: explicit pointer types in `interp.ax`, no change of logic.
- T678 (RISC-V 64 plans, not wired into a build yet): five places differ from SPEC-87 (odd register before a variadic 16-byte
  value, `MIN % -1`, 32-bit add, float compares, frames over 2 KB). Task T678a (priority 10), to be done before T679.
- T599k: right for the forms it names, no right program of mine is refused. Three other growing types still hang the
  compiler: task T599q (priority 100).

## Tóm tắt
Nhập T674 + T674a, T559b, T658, T662a. Sửa khi nhập: tràn ngăn xếp khi tìm thân vòng lặp lớn (WASM) và chỉ số đoán sai
trong bảng lệnh x86-64. Hai ghi chú của T658 đã thành tiêu chí của T659.
T558o bị từ chối vì huỷ một giá trị hai lần khi panic (T558x); T564 chờ CI xanh, phần còn thiếu ở T564a.
T678 cần sửa năm chỗ (T678a) trước khi viết encoder; T599k đạt, ba dạng kiểu lớn vô hạn còn lại nằm ở T599q.
