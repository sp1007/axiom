#!/usr/bin/env python3
"""T784 (ADR-0064 D3, SPEC-76 AXS-MEM-012): live probe for `compiler.driver.ctm_cache` 64 MB cap & LRU eviction.

usage: check_ctm_cache_lru.py <compiler> <repo root> <tmp dir>
"""

import os
import pathlib
import subprocess
import sys

COMPILER = sys.argv[1]
ROOT = pathlib.Path(sys.argv[2]).resolve()
TMP = pathlib.Path(sys.argv[3]).resolve()
HERE = pathlib.Path(__file__).resolve().parent
PROBE = HERE / "ctm_cache_lru_probe.ax.in"


def main():
    os.makedirs(TMP, exist_ok=True)
    sys.path.insert(0, str(ROOT / "tests" / "selfhost"))
    import bundle_common as bc

    seeds = [
        "compiler.driver.ctm_cache",
        "compiler.kernel.arena",
    ]
    bundle_text = bc.assemble_template_bundle(str(PROBE), seeds, include_std_sys=False, root=str(ROOT))
    bundle = TMP / "ctm_cache_lru_bundle.ax"
    bundle.write_text(bundle_text, encoding="utf-8", newline="\n")

    exe_ext = ".exe" if os.name == "nt" else ""
    for flag in ("-O0", "-O1"):
        exe = TMP / ("ctm_cache_lru_%s%s" % (flag[1:], exe_ext))
        b = subprocess.run(
            [COMPILER, "build", "--stack-reserve=67108864", flag, "-o", str(exe), str(bundle)],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=str(ROOT),
        )
        if b.returncode != 0:
            sys.stderr.write("build %s failed:\n%s\n%s\n" % (flag, b.stdout.decode("utf-8", "replace"), b.stderr.decode("utf-8", "replace")))
            return 1
        r = subprocess.run([str(exe)], stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=str(ROOT))
        out = r.stdout.decode("utf-8", "replace").replace("\r\n", "\n")
        if r.returncode != 0 or out != "CTM_CACHE_LRU_CAP=OK\n":
            sys.stderr.write("probe %s failed: rc=%d out=%r err=%r\n" % (flag, r.returncode, out, r.stderr[:400]))
            return 1

    print("ctm-cache-lru checks passed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
