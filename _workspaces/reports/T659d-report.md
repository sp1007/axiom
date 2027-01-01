# T659d report — Windows TLS across modules; relative source path

## What was wrong

1. **Cross-module `@thread_local` on Windows.** A TLS static is defined under
   `.Lconst_<id>_<name>` in its own module's object (`pipe_emit_one_tls_item`) and referenced by
   that name from other modules. The per-module object finalisation in
   `driver_emit_objmodel_filtered_ex` downgraded every defined `.L*` symbol to `SYM_LOCAL`
   (SPEC-27 §5.2, module-private temporaries), so the definition was static and the other
   module's reference stayed undefined: `AX_LINK_UNDEFINED_SYMBOL '.Lconst_27_TL'`. Linux built
   because it emits one object for the whole program (no per-module filter, no downgrade).
   Fix: a defined symbol in a `SEC_TLS` section keeps its global linkage — a TLS static is named
   storage, not a temporary.
2. **Std `@thread_local` defined nowhere in per-module objects.** Found while writing the
   per-thread test: `spawn` in a multi-module Windows program failed with
   `AX_LINK_UNDEFINED_SYMBOL '.Lconst_100_SPAWN_RUN_CLOSURE'`. The std TLS hand-off static is
   referenced by mono clones emitted into every per-module object, but
   `pipe_emit_tls_statics` only emitted TLS items whose file matched the user-file filter, and
   the axmeta weak-entry branch excluded TLS statics. Fix: emit std TLS statics in each object
   like std statics, with a weak axmeta `DEF` entry under the `.Lconst_` name so the link keeps
   one copy.
3. **Relative entry paths.** `find_src_package_root` only recognised `/src/` inside the path, so
   `src/main.ax` from the project folder and `main.ax` from inside `src` were treated as lone
   files and every `use` of a sibling module was unresolved. Fix: `src/...` is the package at
   `.` when `./axiom.toml` exists; a short relative path (at most one `/`) is the package at
   `..` when `../axiom.toml` exists and `../src/<input>` has the same bytes as the input, so a
   lone file in another folder of a project is not turned into that project's entry point. The
   one-slash bound also keeps a spurious `../axiom.toml` probe out of `--dep-file` lists for
   longer relative paths (the first version broke five `driver/dep_file` cases; fixed).

## Test added

`tests/driver/tls_cross_module/` — a three-module project (`a` defines
`@thread_local pub static mut TL`, `b` writes it through `use a.TL`, `main` writes it and
spawns a thread that writes its own copy) must print `12 99 12`. Both targets are built at
-O0 and -O1; the host target runs (on a Windows host the Linux program runs through WSL). The
entry is also given as `src/main.ax` from the project folder and `main.ax` from inside `src`.

## Verification (snapshot `build-snap-T659d`, Linux, `-j 2`)

- Compiler built from the snapshot: FIXED-POINT (O1) OK, sha256 `52fff5a1…`.
- Oracle directly: `tls-cross-module: OK` (windows+linux × -O0/-O1 builds, linux runs print
  `12 99 12`, both relative entries build and run).
- Targeted: `driver/tls_cross_module run/concurrency/tls driver/dep_file` — TOTAL 42 PASS 25
  FAIL 0 SKIP 17 (windows-only), WEAK-NATIVE 0, `--no-cache`.
- Smoke: TOTAL 61 PASS 56 FAIL 0 SKIP 5 (windows-only), WEAK-NATIVE 0.
- `tools/archcheck.py`: 534 files, 0 violations.
- `python3 tools/axiom0_parse_check.py --root build-snap-T659d`: AXIOM0-PARSE OK.
- `_workspaces/reports/T659c/low_memory_matrix.py … windows`: all 12 builds
  (plain/tls/no_mangle × -O0/-O1 × plain/`--low-memory`) succeed with the snapshot compiler.
  The script itself then tries to execute the Windows `.exe` and dies on this Linux host, so
  the "0 wrong" run is **not** verified here; it needs a Windows host.
- `taskctl changes T659d`: refused only because `compiler/driver/target_linux.ax` (another
  task's WIP under this task's paths) is not listed; accept must use `--allow-unlisted` and
  must not sweep it. Note `compiler/driver/stages/build.ax` also carries another task's
  (T659c) hunks below line ~2390; this task's hunks are the `SEC_TLS` import and the
  `.L*`-downgrade exemption near line 1904.

## Not verified

- Running the Windows-target program (no Windows host here): the link that used to fail is
  verified, execution is for Windows CI / the reviewer. The per-thread copy is verified by
  running the Linux target.
- `low_memory_matrix.py … windows` reporting 0 wrong (needs a Windows host, see above).
- `axiom0 build` on the bundle (Windows leg is CI's proof); `axiom0_parse_check` is OK.
- Full taskgate/memgate (QA stage).

No old tests were changed; no golden/baseline/threshold changes; no new windows-only entries
(the new test builds both targets on either host).

## Files changed
- compiler/driver/opts.ax
- compiler/driver/stages/build.ax
- compiler/driver/stages/objemit.ax
- tests/driver/tls_cross_module/check_tls_cross_module.py
- tests/driver/tls_cross_module/tls_cross_module.test
- _workspaces/reports/T659d-report.md

STATUS: COMPLETE round=0
