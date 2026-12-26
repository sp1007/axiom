# T651h QA

## Round 0

Reviewer: axiom-architect. Snapshot `build-snap-T651h` (HEAD 8b64879b + the change set); WSL Ubuntu-26.04, own directory
`~/t651h-qa` (removed afterwards). `taskctl changes T651h`: no REFUSED line.

### Checks

1. **Refusals, through the real `tools/build_axiomc.py` on Linux.** Every case: exit 1 and one clear `bootstrap: error:` line.
   - Flipped byte in the middle and in the header of the `.xz`, truncated, empty: `cannot unpack ...`.
   - Changed hash in `seed.json`: `wrong hash, refused: ...` with both hashes.
   - Missing `.xz`: `no seed compiler ...`, with the command that builds one on Windows.
   - `seed.json` missing, without `sha256`, or not JSON: `cannot read the "sha256" of ...`.
   - *Never executed*: the `.xz` was replaced by a stand-in script that writes a marker file. Right hash (control): marker
     written. Wrong hash, truncated, missing: no marker, also when the executable of an earlier good run was still in
     `build/seed/`. (The marker of my first run was broken, `touch` was not on its PATH; the control showed it and the
     cases were repeated with a shell builtin.)
   - The hash is of the unpacked bytes. Unpacking goes to `axiomc-seed.unverified` without the execute bit; the final name
     and mode come only after the comparison, and every use of the repository seed unpacks and checks again. A planted half
     file under the final name, and one under the temporary name, were both replaced by the verified bytes.
2. **Fresh start following the README** (`git clone` of the local repository at 8b64879b + the uncommitted files, `python3`
   for `python`, no compiler cache and no `build/`): `SEED` from the repository, A, B, C built, B = C =
   `138d4af5945a17ff...` (the recorded hash), exit 0, 15 min 54 s, peak 794 MB, no warning. The README's first-program block
   as written prints `Xin chào thế giới` from `./hello` and from `run`; bytes checked with `od`. README test command:
   47 PASS, 0 FAIL. "About 15 minutes and 1 GB" is correct. The section is short, ordered and can be followed by a beginner.
   Not tried: the `apt` line (no installs allowed) and the clone from GitHub.
3. **Unit tests are live.** With the hash comparison in `unpack_repo_seed` replaced by `False`,
   `test_changed_byte_in_the_unpacked_content_is_refused` fails (1 of 8); restored, all pass.
4. **Windows build.** `build_axiomc.py --out build --stage 3`: exit 0, B = C = `d02a8aea21fb3804...`, no warning. All stages
   were REUSED from the snapshot's earlier build, so this run shows the reuse path only. The diff of `build_axiomc.py` is
   additive (two new options that return before the old code; nothing old is edited) and `bootstrap.py` is not touched.
5. **`--refresh-seed`.** The engineer's unit tests replace both git and the build, so the worktree code was untested for it. I
   added `test_t651h_qa.py`: a real git repository and real `git worktree`, only the compiler build is a stub. It covers
   uncommitted files ignored, recorded commit and not HEAD used, wrong commit refused, a failed build / unknown commit /
   commit of another branch writes nothing, and no worktree left behind. With the real `--verify-seed` run, which uses the same
   `build_seed_from_commit`, this is enough; no real refresh is needed.
6. `taskgate --task T651h -j 2` with my test: exit 0, 67 PASS / 0 FAIL, BASELINE OK, tool self-tests 106 / 0 failures,
   archcheck 292 files / 0 violations. `harness_check.py`: HARNESS OK. No change under `bootstrap/axiom0`.

### Acceptance

- Fresh clone, B = C, hello without options: **met** (check 2). `build` needs `-o`; see follow-up 1.
- `--verify-seed` reproduces the hash on Windows: **met, on the engineer's run**; I did not repeat this long build. My evidence is
  indirect: the Linux B = C of the same commit gives the same hash, but it starts from the seed.
- Changed byte in the `.xz` or in the unpacked file is refused: **met**. A changed unpacked file is overwritten with verified bytes
  before use, which is as safe as a refusal.
- Task gate, warnings, archcheck, report: **met**.

### Findings

No blocking finding.

### Follow-ups (not blocking)

1. `axiomc build x.ax` without `-o` fails, although the report cites ADR-0068 D6 for a default output name. An obvious command
   that fails is against REQ-OWNER-014; it needs a compiler task.
2. `axiomc2 version` prints `axiom0 0.1.0 (stage0)` and errors start with `axiom0:`. On Linux there is no axiom0, so a beginner
   will think the wrong program was built.
3. `--refresh-seed <commit of another branch>` is refused with an empty reason (`git merge-base failed: `). Say "not on this branch".
4. After the merge, repeat the clone once from GitHub, or let CI do it (T066a).

## Files changed
- tools/tests/build_axiomc/test_t651h_qa.py
- _workspaces/reports/T651h-qa.md

VERDICT: PASS round=0
