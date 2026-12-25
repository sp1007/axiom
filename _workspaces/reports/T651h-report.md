# T651h report

## Progress
- Step 1 done: bootstrap/seed/{axiomc-x86_64-linux.xz,seed.json} from 8b64879b (unpacked sha256 138d4af5..., equal to the WSL B=C and the Windows cross build); no local paths or user names in the binary. build_axiomc.py has --verify-seed / --refresh-seed (the unpack and hash check before the first run already exist in bootstrap.py, T651a).
- Step 2 done: README "Ubuntu" section (and the Windows-only statements corrected), bootstrap/seed/README.md, *.xz binary.
- Step 3 done (below).

## Fresh clone trial (WSL Ubuntu-26.04, ~/t651h/axiom)
`git clone` of the local repository from /mnt/d (HEAD 8b64879b, not from GitHub), then bootstrap/seed/, tools/build_axiomc.py, README.md and .gitattributes copied over (not committed yet). `python3` was used instead of `python` (no `python` command, no packages installed); tests that call `python` did not show a failure in run/basic. Nothing from an earlier build was used except the unpacked repository seed: the first trial run was stopped by the harness for low system memory during stage B and was started again, and A, B and C were all rebuilt (13 min 5 s).

```
 M .gitattributes
 M README.md
 M tools/build_axiomc.py
?? bootstrap/seed/
SEED: hit /home/sp/t651h/axiom/build/seed/axiomc-seed (repository seed bootstrap/seed/axiomc-x86_64-linux.xz, sha256=138d4af5945a17ff)
real	13m5.147s
+ build/axiomc2 version
+ printf 'module main\npub fn main() -> i32 { print("Xin chào thế giới\\n"); 0 }\n'
+ build/axiomc2 build hello.ax
axiom0: build needs an output file (-o)
+ ./hello
+ build/axiomc2 run hello.ax
+ ./hello
+ od -An -tx1
+ sha256sum build/axiomc2
+ python3 tools/axtest.py --compiler build/axiomc2 --build-dir build -j 2 run/basic
real	0m2.896s
+ echo TRIAL-DONE rc=0
FIXED-POINT (O1) OK: sha256(axiomc2_O1) == sha256(axiomc3_O1) == 138d4af5945a17ff11875646ca534b8b85b4234cf4a713e1b93de3fd6957754c (11302032 bytes, built in /home/sp/t651h/axiom/build/dir_stage2_O1 and /home/sp/t651h/axiom/build/dir_stage3_O1) [seeded B==C]
BUILD-AXIOMC OK: /home/sp/t651h/axiom/build/axiomc2 (also /home/sp/t651h/axiom/build/axiomc) size=11302032 sha256=138d4af5945a17ff11875646ca534b8b85b4234cf4a713e1b93de3fd6957754c
axiom0 0.1.0 (stage0)
Xin chào thế giới
WEAK-NATIVE 10
TOTAL 47 PASS 47 FAIL 0 SKIP 0 XFAIL 0
TRIAL-DONE rc=0
```

The first script used `build hello.ax`, which fails without `-o`. README corrected; the README's first-program block, run again as written:

```
+ build/axiomc2 build -o hello hello.ax
+ ./hello
Xin chào thế giới
+ build/axiomc2 run hello.ax
Xin chào thế giới
+ ./hello
+ od -An -tx1
 58 69 6e 20 63 68 c3 a0 6f 20 74 68 e1 ba bf 20
 67 69 e1 bb 9b 69 0a
+ file hello
hello: ELF 64-bit LSB executable, x86-64, version 1 (SYSV), statically linked, not stripped
```

## Seed checks
- `--verify-seed` on Windows (real run): `VERIFY-SEED OK: commit 8b64879bc6146e5c8529db8c5db7d5e8a960effd builds the repository seed (sha256=138d4af5945a17ff11875646ca534b8b85b4234cf4a713e1b93de3fd6957754c)`; the temporary worktree was removed. An earlier run was stopped by the harness for low memory; its worktree was removed by hand.
- Privacy: no user name, home, mount or project path in the unpacked binary (one `X:\` byte pattern is machine code); seed.json holds only hashes, sizes, the commit and placeholder commands.
- `--refresh-seed` was not run for real (it would rewrite the same bytes after a 15 minute build); covered by the unit tests with the build replaced. The files were written by the same `write_seed_files` from the WSL B=C binary.
- Refusals (changed byte in the `.xz`, changed unpacked content, wrong build result, local paths, non-Windows host): tools/tests/build_axiomc/test_t651h.py. All build_axiomc self-tests: 101 run, 0 failures, 5 skipped.

## Task gate (build-snap-T651h)
- Snapshot build: B = C = d02a8aea21fb3804..., STAGE0-GUARD OK, no warning lines in the build log.
- `taskgate --task T651h`: exit 0, `TOTAL 68 PASS 68 FAIL 0 SKIP 0 XFAIL 0`, BASELINE OK, tool self-tests `tools/tests/build_axiomc` 101 tests 0 failures, archcheck 292 files 0 violations, WEAK-NATIVE 0 in the task's own tests (1 in the run); memgate not run (no change under compiler/ or std/).
- WSL directories ~/t651g, ~/t651g-qa and ~/t651h were removed afterwards.

## Notes for review
- The unpack and the hash check before the first run were already in tools/bootstrap.py (T651a, not a path of this task); build_axiomc.py uses them.
- `.gitattributes`: `*.xz binary`. seed.json's `xz -9e` line describes the packing; the file is packed by Python's lzma with preset 9 extreme, and the checked hash is that of the unpacked file.

## Follow-ups (not fixed here)
- ADR-0068 D6 says `axiomc build x.ax` writes `x` / `x.exe`; the compiler asks for `-o` ("axiom0: build needs an output file (-o)"). The README uses `-o`.
- `axiomc2 version` prints `axiom0 0.1.0 (stage0)` and error messages start with `axiom0:`, which misleads a new user.
- `run/basic` on Ubuntu: 47 PASS, but WEAK-NATIVE 10. The whole suite on Ubuntu is T651i.

## Files changed
- .gitattributes
- README.md
- bootstrap/seed/README.md
- bootstrap/seed/axiomc-x86_64-linux.xz
- bootstrap/seed/seed.json
- tools/build_axiomc.py
- tools/tests/build_axiomc/test_t651h.py
- _workspaces/reports/T651h-report.md

STATUS: COMPLETE round=0
