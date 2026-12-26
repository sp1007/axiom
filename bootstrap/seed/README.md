# The repository seed: the first compiler on Linux

`axiomc-x86_64-linux.xz` is the Axiom compiler for x86-64 Linux, compressed. `seed.json` records the commit it was built
from (`source_commit`), the SHA-256 and size of the unpacked file, and the build commands. A Linux machine has no `axiom0`,
so `tools/build_axiomc.py` starts from this file: it unpacks it into `build/seed/`, refuses it when the hash differs from
`seed.json`, and builds seed -> A -> B -> C, where B and C must be identical. A compiler cached by an earlier build and
`--seed <path>` come before this file.

## When it is renewed

Only when the old seed cannot compile the current source, or has a bug. Never per task: each renewal adds about 1.5 MB to
the repository history.

To renew it, on Windows, from a commit that is already on the branch:

```powershell
python tools/build_axiomc.py --refresh-seed
```

`--refresh-seed <commit>` uses another commit than `HEAD`. It writes both files anew; commit them together.

## How to verify it

On Windows (needs CMake, Ninja and Clang, as the normal build does):

```powershell
python tools/build_axiomc.py --verify-seed
```

This checks out `source_commit` in a temporary worktree, builds `axiom0`, then the compiler, then the Linux compiler, and
compares its hash with `seed.json`. Uncommitted files play no part.

## Without the seed

On Windows, build a Linux compiler from your own sources:

```powershell
python tools/build_axiomc.py --target x86_64-linux
```

Copy `build/linux/axiomc` to the Linux machine and pass it to the build:

```bash
python tools/build_axiomc.py --seed /path/to/axiomc
```
