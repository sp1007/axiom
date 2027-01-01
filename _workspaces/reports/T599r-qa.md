# T599r QA round 4

Gate in snapshot `build-snap-T599r` (Linux, `-j 2`): full `run/ ui/ conformance/` TOTAL 9074 PASS 8266 FAIL 4 SKIP 804 windows-only, WEAK-NATIVE 126; taskgate exit 0 (TOTAL 1233 PASS 1129 FAIL 0 SKIP 104, BASELINE OK), memgate PASS 5 workloads; smoke 59/54 PASS/0 FAIL/5 skip; p15 194/178 PASS/0 FAIL/16 skip; archcheck 534 files clean; `axiom0_parse_check` OK; harness 3 pre-existing problems.

Full-suite failures are not this task: `static_err`, `float_bootstrap`, `float_unsupported` are axiom0-internal (3 PASS/3 SKIP with `--exclude-requires axiom0-internal`) and `e16_9 elf_structure` sits in driver WIP of T659b/c/d in the shared snapshot. Targeted `--no-cache` 28/28 PASS (borrowed_place, form_destructure/form_try + err, atomic_ok, return_missing_value, exhaustiveness, enum_eq golden re-blessed in round 4).

Adversarial: closure destructuring captured `W` Copy-only twice plus `let W { a, .. } = view(w)` printed `4 5 1 e d1 d2` — drop exactly once, as modelled. Mutation: expected stdout `1 e`→`9 e` on a copy of borrowed_place gave FAIL 3/3; original byte-identical (sha256 unchanged).

Accept note: `taskctl changes T599r` flags files inside running T563d's paths and unlisted shared files — accept sequentially with `--allow-unlisted`, do not sweep T563d/T659b/c/d WIP.

Not verified: Windows leg, `axiom0 build` on the bundle (CI decides), native unwind windows-only.

VERDICT: PASS round=4
