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

## Tóm tắt
Nhập T674 + T674a, T559b, T658, T662a. Sửa khi nhập: tràn ngăn xếp khi tìm thân vòng lặp lớn (WASM) và chỉ số đoán sai
trong bảng lệnh x86-64. Hai ghi chú của T658 đã thành tiêu chí của T659.
