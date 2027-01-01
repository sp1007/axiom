# Review of `muse` up to `e921f90b` (2027-01-01, third report)

18 tasks: T558o, T564, T564z, T678, T599k, T564y, T558x, T659, T678a, T663, T660, T663z, T663a, T664a, T664, T659a, T558y, T664b.

## New since `e053deae`
- **T558y: right for closures side by side.** Flags are found in an exact table (owner, projection chain); no hash, no limit on
  the symbol number. All 13 programs of the task and the older probes agree in interp, -O0 and -O1, and 480 random
  programs (nested members, two variables, repeated calls, `if`) agree with an independent model. **Open:** an outer closure
  that refills one member around an inner closure that refills another stops with `panic in a destructor during unwinding`
  (67 of 920 random nested programs; no double drop, no lost drop, no wrong output otherwise). The stop is the check of T590,
  which fails closed; `main` refused the nested programs that were compared. -> T558z (priority 0) with a random test.
- **T659a: right.** `puts` output arrives through a pipe, wrong symbols and libraries are build errors, an archive is linked
  statically, only `@export` names are visible. -> T659b for the text `m$sqrt` and `DT_SONAME`.
- **T664b: right.** 87 of 87 vector words and the forms of T663a agree with GNU `as`; the test fails for an encoder without a comparison.

## Repaired in the import (tests only)
- Seven tests that no CI list names failed on Windows: `a64_as_diff` and `run/linux_dyn` compared CRLF; the four of
  `e16_2_linux_elf_dyn` used MinGW `gcc`/`readelf` (they now run through WSL and pass); `e16_9_linux_x64_static/rejections`
  still demanded the refusal of `--kind dll` and of `@link`.
- Front matter of T564y, T564z and T663z completed.

## Checks
- Seeded build of the merged tree: FIXED POINT `0db91b5b89cfc568`. Build with `axiom0`: rc 0 (590 s, lowest free memory 3.7 GB).
- Broad pass on Windows: TOTAL 11087 PASS 11057 FAIL 6 SKIP 24. The 6 are among the seven tests above; all seven pass after the repair.
- archcheck 534 files, 0 violations; both CI list checks OK; CI of `muse` green at `e921f90b`.
- `full_stage1_parity` and `reduced_compiler`: PASS, run alone without cache.

## Tóm tắt
T558y, T659a và T664b đạt. Còn một lỗi khi closure lồng nhau gặp panic: chương trình dừng an toàn, không hỏng dữ liệu (T558z).
Bảy test chưa từng chạy đúng trên Windows được sửa khi nhập.
