# T799q report

## Summary
Cause confirmed: in `linux_check_object` every relocation against a symbol without a section searched all symbols twice
(`lx_is_defined`) and then all items (`lx_item_of_symbol`, formatting the `static` name on each walk).
`linux_prepare_object` searched all symbols for every undefined symbol it rewrote. No further cause in `compiler/link`
or `compiler/elf` showed up (`link_rest` 0.19 s on the cross build).

Fix, all in `compiler/driver/target_linux.ax`:
- `LxNames`: hash index, name -> first defined symbol (lowest index), built once per pass; `linux_prepare_object` adds
  the symbols it defines, so it finds what the linear search found.
- `linux_check_object` judges each undefined symbol once, at its first relocation, so the first error is unchanged.
- `LxItems`: name -> item index (item before members), built on first use; each `static` name is formatted once.
- The holder search stays linear; it runs only when an error is reported.

Test: shape `linux` in `tests/perf/typeck_scaling` (`obj_final`, `--target x86_64-linux`, one `static`, 1000 against
4000 functions, limit 8).

## Measurements (loaded machine)
Old compiler = the HEAD bundle compiled by the new compiler at -O1.

| | old | new |
|---|---|---|
| T799l program, `obj_final`, Linux | 45.3 s | 0.054 s |
| T799l program, `obj_final`, Windows | 0.032 s | 0.035 s |
| Linux cross build of the compiler, same bundle, wall / CPU | 230.7 / 229.7 s | 90.0 / 89.7 s |
| `obj_final` of that cross build | 146.6 s | 0.22 s |
| scaling shape `linux`, ratio 4000 / 1000 | 16.0, 16.3, 15.9 (FAIL) | 2.58 (OK) |

## Files changed
- compiler/driver/target_linux.ax
- tests/perf/typeck_scaling/typeck_scaling.py
- tests/perf/typeck_scaling/typeck_scaling.test
- _workspaces/reports/T799q-report.md

## Tests
All in `build-snap-T799q` (HEAD 8b64879 + this change).
- ELF of the compiler (same bundle) identical between old and new: sha256 prefix e9974ba2614c1179.
- 72 sources (the `.ax` ids of `tests/smoke.list`, `tests/ui/linux_target`, `tests/run/basic`, `tests/run/str`) built for
  Linux with both: exit code, stdout, stderr and image identical; 53 produced an image, 0 differences.
- Build: `FIXED-POINT (O1) OK`, `STAGE0-GUARD OK`. Second build with `--force` and an empty `--cache-dir`:
  `FIXED-POINT (O1) OK`, `BUILD-AXIOMC OK`, same sha256 fa515489f53e83d2.
- Task gate: exit 0, `TOTAL 241 PASS 241 FAIL 0`, baseline OK, archcheck clean, memgate PASS.
- After the gate the generator of the `linux` shape was changed (so the old compiler fails on the ratio and not on the
  240 s timeout). Re-run after that: `perf/typeck_scaling` 28/28, `ui/linux_target` 2/2.

## Spec deviations
none

## Follow-ups
none

STATUS: COMPLETE round=0
