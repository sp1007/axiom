"""T793 QA edges of the B6 gate. usage: check_b6_qa.py <repo_root> <tmp_dir>. No compiler is ever executed."""

import copy
import json
import subprocess
import sys
from pathlib import Path

B5, B6 = "b5_selfbuild_O1", "b6_selfbuild_low_memory"


def expect(cond, msg):
    if not cond:
        sys.exit("b6-qa: " + msg)


def log_line(stage, mb):
    return "%s (O1) OK: x [dir=x] (1 bytes, sha256=a, wall=10.00s, peak_ws=%.1fMB, peak_commit=%.1fMB)\n" % (stage, mb, mb)


def main():
    root, tmp = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    tmp.mkdir(parents=True, exist_ok=True)
    mem = root / "tests" / "perf" / "memory"
    base = json.loads((mem / "baseline.json").read_text(encoding="utf-8"))
    b5_base, b6_base = base["workloads"][B5]["rss_mb"], base["workloads"][B6]["rss_mb"]
    # T651r: on a platform host memgate reads platforms.<host>.workloads and a missing entry is a
    # first recording (never a raise). Seed B5/B6 there so the ratchet cases below decide on every
    # host exactly as they do on Windows.
    for plat in base.get("platforms", {}).values():
        plat.setdefault("workloads", {}).update({B5: {"rss_mb": b5_base}, B6: {"rss_mb": b6_base}})

    def gate(b5_text, b6_text, base_doc=None, args=()):
        (tmp / "b5.log").write_text(b5_text, encoding="utf-8")
        (tmp / "base.json").write_text(json.dumps(base_doc or base), encoding="utf-8")
        cmd = [sys.executable, str(root / "tools" / "memgate.py"), "--root", str(root), "--corpus", "full",
               "--only", B5, B6, "--baseline", str(tmp / "base.json"), "--build-log", str(tmp / "b5.log")]
        if b6_text is not None:
            (tmp / "b6.log").write_text(b6_text, encoding="utf-8")
            cmd += ["--build-log-low-memory", str(tmp / "b6.log")]
        r = subprocess.run(cmd + list(args), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        return r.returncode, r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")

    b5 = log_line("STAGE2", b5_base)

    # --update-baseline must not raise a regressed B6
    rc, out = gate(b5, log_line("STAGE2", b6_base * 1.2), args=("--update-baseline",))
    after = json.loads((tmp / "base.json").read_text(encoding="utf-8"))["workloads"][B6]["rss_mb"]
    expect(rc == 1 and after == b6_base, "update-baseline raised or passed a regression: %s %s" % (after, out))

    # cap boundary (baseline high enough that only the cap decides)
    high = copy.deepcopy(base)
    high["workloads"][B6]["rss_mb"] = 512.0
    for plat in high.get("platforms", {}).values():
        plat["workloads"][B6]["rss_mb"] = 512.0
    rc, out = gate(b5, log_line("STAGE2", 512.0), base_doc=high)
    expect(rc == 0, "512.0 MB is within the cap: " + out)
    rc, out = gate(b5, log_line("STAGE2", 512.1), base_doc=high)
    expect(rc == 1 and "cap 512.0" in out, "512.1 MB is over the cap: " + out)

    # no baseline entry
    none = copy.deepcopy(base)
    del none["workloads"][B6]
    for plat in none.get("platforms", {}).values():
        del plat["workloads"][B6]
    rc, out = gate(b5, log_line("STAGE2", b6_base), base_doc=none)
    expect(rc == 1 and "MEMGATE FAIL %s" % B6 in out, "missing baseline entry must fail: " + out)

    # a default build log is never read as B6; no bundle next to the compiler => FAIL
    empty = tmp / "nobundle"
    empty.mkdir(exist_ok=True)
    (empty / "axiomc2.exe").write_bytes(b"")
    rc, out = gate(b5, None, args=("--compiler", str(empty / "axiomc2.exe")))
    expect(rc == 1 and "no axiomc bundle" in out, "default log used for B6: " + out)

    # an explicit --bundle that does not exist is not replaced by the default one
    have = tmp / "withbundle"
    (have / "dir_stage3_O1").mkdir(parents=True, exist_ok=True)
    (have / "dir_stage3_O1" / "axiomc_bundle.ax").write_bytes(b"x")
    (have / "axiomc2.exe").write_bytes(b"")
    rc, out = gate(b5, None, args=("--compiler", str(have / "axiomc2.exe"), "--bundle", str(tmp / "absent.ax")))
    expect(rc == 1 and "no axiomc bundle" in out and "absent.ax" in out, "absent --bundle: " + out)

    # a reused (zero-peak) stage is skipped, a compiled one in the same log counts
    rc, out = gate(log_line("STAGE2", 0.0) + log_line("STAGE3", b5_base), log_line("STAGE2", b6_base))
    expect(rc == 0 and "MEMGATE PASS" in out, "mixed reused/compiled stages: " + out)
    print("b6-qa checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
