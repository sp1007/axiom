"""T799b (ADR-0064 D3, SPEC-76 AXS-MEM-004): the project arena is released after the source stage.

usage: check_std_index_release.py <compiler> <repo root> <tmp dir>

The std index keeps the text of every std file it reads for module headers, loaded or not, in
`ctx.proj.arena`; at HEAD that was 2.29 MB of the 13.75 MB `b2_json_fmt_O1` arena peak and made the
number grow with std and with the length of the root path. The arena is now released at the first
stage boundary past the source stage (only display/module paths, and disk paths/texts a dep file or
`--low-memory` still needs, are copied out). Verifies:

1. `proj` > 0 at stage `source` and == 0 at every later stage of a `build -O1 --mem-report` of
   examples/json_fmt, and the peak arena total is at most the pre-raise baseline 13644037.
2. A much larger unused std module costs (almost) nothing: the same program compiled against a std
   root with an extra ~400 KB unused module stays within 8192 arena bytes of the peak without it.
3. The peak does not depend on the root path length: the same std tree under a short and a long
   `--std-root` path gives the identical peak arena total.
4. `--dep-file` still lists the loaded std files with content hashes (disk paths/texts are copied
   out before the release when a dep file is requested).
5. `AXIOM_DEBUG_POISON_ARENA=1` produces a byte-identical executable.
"""

import hashlib
import os
import re
import shutil
import subprocess
import sys

COMPILER = sys.argv[1]
ROOT = sys.argv[2]
TMP = sys.argv[3]
JSON_FMT = os.path.join(ROOT, "examples", "json_fmt", "main.ax")
STD = os.path.join(ROOT, "std")
PRE_RAISE_BASELINE = 13644037
UNUSED_BOUND = 8192

LINE_RE = re.compile(
    r"^mem: (?P<name>[a-z_.]+) arenas=(?P<arenas>\d+)"
    r" lex=(?P<lex>\d+) parse=(?P<parse>\d+) resolve=(?P<resolve>\d+) hir=(?P<hir>\d+)"
    r" mir=(?P<mir>\d+) backend=(?P<backend>\d+) thir=(?P<thir>\d+) sess=(?P<sess>\d+)"
    r" proj=(?P<proj>\d+) heap_live=(?P<heap_live>\d+) heap_peak=(?P<heap_peak>\d+)"
)


def fail(msg):
    sys.stderr.write("FAIL: %s\n" % msg)
    sys.exit(1)


def run_compiler(args, poison=False):
    env = dict(os.environ)
    env.pop("AXIOM_DEBUG_POISON_ARENA", None)
    if poison:
        env["AXIOM_DEBUG_POISON_ARENA"] = "1"
    r = subprocess.run([COMPILER] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    if r.returncode != 0:
        fail("`%s` (poison=%s) exited %d; stderr=%r"
             % (" ".join(args), poison, r.returncode, r.stderr[:600]))
    return r


def parse_mem(out):
    rows = {}
    for ln in out.decode("utf-8").splitlines():
        m = LINE_RE.match(ln)
        if m:
            d = m.groupdict()
            rows[d["name"]] = {k: int(v) for k, v in d.items() if k != "name"}
    return rows


def peak_arenas(rows):
    return max(r["arenas"] for r in rows.values())


def build_mem(exe, extra=()):
    r = run_compiler(["build", "-O1", "--mem-report", "-o", exe] + list(extra) + [JSON_FMT])
    rows = parse_mem(r.stdout)
    if "total" not in rows:
        fail("no mem lines in build output: %r" % r.stdout[:400])
    return rows


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def main():
    os.makedirs(TMP, exist_ok=True)

    # 1. proj released after source; peak back under the pre-raise baseline.
    exe = os.path.join(TMP, "json_fmt.exe")
    rows = build_mem(exe)
    if rows["source"]["proj"] <= 0:
        fail("expected proj > 0 at stage source, got %d" % rows["source"]["proj"])
    for st, row in rows.items():
        if st != "source" and row["proj"] != 0:
            fail("stage %s: expected proj == 0 after release, got %d" % (st, row["proj"]))
    peak = peak_arenas(rows)
    if peak > PRE_RAISE_BASELINE:
        fail("b2 peak arenas %d above pre-raise baseline %d" % (peak, PRE_RAISE_BASELINE))
    print("proj release: source proj=%d, peak arenas=%d (baseline %d)"
          % (rows["source"]["proj"], peak, PRE_RAISE_BASELINE))

    # 2+3. Unused std module cost and root-path-length independence, on copies of the std tree.
    short_root = os.path.join(TMP, "s")
    long_root = os.path.join(TMP, "a-much-longer-std-root-path-for-t799b")
    for dst in (short_root, long_root):
        if os.path.exists(dst):
            shutil.rmtree(dst)
        shutil.copytree(STD, dst)
    huge = os.path.join(short_root, "zz_unused_huge.ax")
    with open(huge, "w") as f:
        f.write("module std.zz_unused_huge\n\n")
        for i in range(6000):
            f.write("pub fn zz_unused_%d() -> u32 { %du32 }\n" % (i, i))
    shutil.copyfile(huge, os.path.join(long_root, "zz_unused_huge.ax"))

    peak_huge_short = peak_arenas(build_mem(os.path.join(TMP, "huge_short.exe"),
                                             ["--std-root", short_root]))
    peak_huge_long = peak_arenas(build_mem(os.path.join(TMP, "huge_long.exe"),
                                            ["--std-root", long_root]))
    os.remove(huge)
    peak_plain_short = peak_arenas(build_mem(os.path.join(TMP, "plain_short.exe"),
                                              ["--std-root", short_root]))
    if peak_huge_short - peak_plain_short > UNUSED_BOUND:
        fail("unused std module cost %d arena bytes, bound %d"
             % (peak_huge_short - peak_plain_short, UNUSED_BOUND))
    if peak_huge_long != peak_huge_short:
        fail("peak arenas depend on root path length: short %d, long %d"
             % (peak_huge_short, peak_huge_long))
    print("unused module: +%d arena bytes (bound %d); root path length: peak %d == %d"
          % (peak_huge_short - peak_plain_short, UNUSED_BOUND, peak_huge_short, peak_huge_long))

    # 4. Dep file still hashes the loaded std files.
    dep = os.path.join(TMP, "json_fmt.dep")
    run_compiler(["build", "-O1", "--dep-file", dep, "-o", os.path.join(TMP, "dep.exe"), JSON_FMT])
    with open(dep) as f:
        dep_text = f.read()
    fs_lines = [ln for ln in dep_text.splitlines() if ln.split(" ")[0].endswith("std/fs/fs.ax")]
    if not fs_lines or fs_lines[0].split(" ")[1] in ("-", "dir"):
        fail("dep file does not hash std/fs/fs.ax: %r" % fs_lines)
    print("dep file: %s" % fs_lines[0])

    # 5. Poisoning the released arena changes nothing.
    exe_poison = os.path.join(TMP, "json_fmt_poison.exe")
    run_compiler(["build", "-O1", "-o", exe_poison, JSON_FMT], poison=True)
    if sha(exe) != sha(exe_poison):
        fail("json_fmt differs with AXIOM_DEBUG_POISON_ARENA=1")
    print("poison: byte-identical")
    print("std-index-release checks passed")


if __name__ == "__main__":
    main()
