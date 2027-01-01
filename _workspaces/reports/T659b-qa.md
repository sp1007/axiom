# T659b QA round 2

Gate in snapshot `build-snap-T659b` (Linux, `-j 2`): taskgate 241/214 PASS/1 FAIL/26 SKIP, memgate PASS 5 workloads, archcheck 534 clean, smoke-check OK. The one FAIL, `e16_9_linux_x64_static/elf_structure` (multi-module vs `--low-memory` builds differ), is the overlapping T651q WIP in shared `compiler/driver/stages/build.ax`/`target_linux.ax` (snapshot includes it; `taskctl changes` refuses exactly those two files for that reason) — T659b's own change there is DT_SONAME for `--kind dll` only. Targeted `ui/linux_target e16_2_linux_elf_dyn run/linux_dyn e16_3_aarch64_linux a64_as_diff` 9/8 PASS/0 FAIL/1 SKIP windows-only `--no-cache`, WEAK-NATIVE 0; smoke 58/53/0/5; `axiom0_parse_check` OK; harness 3 pre-existing problems.

`ci_hosted.py --check --list-file tests/ci-hosted-linux.list`: CHECK OK, 4740 ids, predicted 18.0 min at -j2 (bound 60); dry-run contains all seven e16_2/e16_3/linux_dyn/a64_as_diff ids. Adversarial: script mentioning guarded `which("qemu-aarch64")` plus unguarded `wsl` reports mentioned {wsl,qemu}, guarded {qemu} — wsl stays unavailable/excluded; `objdump.exe` family keeps `.exe`, not a runner tool. Mutation: expected soname `libgreet.so`→`libgreetX.so` in shared_object.py FAILs, restored byte-identical.

Not verified: Windows leg / `axiom0 build` bundle, real ubuntu-latest CI job.

VERDICT: PASS round=2
