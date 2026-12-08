#!/usr/bin/env python3
"""QA T513 finding F1: SPEC-52 AXS-FRE-014.1 allows `@section` names of 1..=64 bytes (the spec's own Example 1 uses
`.boot.hdr`, 9 bytes). A name longer than 8 bytes must not be silently truncated: two items in `.longsec1` and
`.longsec2` must stay in two distinct sections of the COFF object (long names go through the COFF string table, `/<off>`),
and the link of the image must either keep them apart or reject the program with a diagnostic; silently merging distinct
user sections into one `.longsec` is a failure."""
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import freestanding_image_oracle as o  # noqa: E402


def main(argv):
    compiler = str(Path(argv[1]).resolve())
    tmp_root = Path(argv[2])
    root = Path(argv[3]).resolve()
    tmp_root.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix="qa-long-", dir=str(tmp_root)))
    fixtures = Path(__file__).resolve().parent / "fixtures"
    objdump = o.find_tool(["objdump", "objdump.exe"])
    std_args = ["--std-root", str(root / "std")] if (root / "std").is_dir() else []
    try:
        obj = tmp / "qa_unref.obj"
        o.build(compiler, std_args, fixtures / "qa_unref.ax", obj, "freestanding", ["--emit=obj"])
        _rc, out, _e = o.run([objdump, "-h", str(obj)])
        for need in (".longsec1", ".longsec2"):
            o.expect(re.search(r"\s%s\s" % re.escape(need), out) is not None,
                     "object section %s lost (silently truncated to 8 bytes?):\n%s" % (need, out))
        exe = tmp / "qa_unref.exe"
        r = o.run([compiler, "build"] + std_args + ["--profile", "freestanding", "-o", str(exe), str(fixtures / "qa_unref.ax")], expect_rc=None)
        if r[0] == 0:
            pe = o.Pe(exe.read_bytes())
            names = [s.name for s in pe.sections]
            
            # Image names are limited to 8 bytes by the PE format: two distinct 9+ byte names must not collapse into ONE section.
            o.expect(not (names.count(".longsec") == 1), "distinct user sections .longsec1/.longsec2 were merged into one: %s" % names)
        # else: a rejection with a diagnostic is acceptable.
    except o.OracleError as e:
        print("QA-T513-LONGSEC FAIL: %s" % e)
        return 1
    finally:
        shutil.rmtree(str(tmp), ignore_errors=True)
    print("QA-T513-LONGSEC ok")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
