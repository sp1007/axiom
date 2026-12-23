#!/usr/bin/env python3
"""T794: fast checks of the reduced stage-1 bundle mechanism (tools/bootstrap.py, tools/build_axiomc.py).

Usage: check_stub_mechanism.py <compiler> <tmp> <root>

1. A stubbed function that the program calls must stop it loudly (exit 97, marker on stderr); the same program with a
   stub list that names only an uncalled function behaves like the original. This is the detection the reduction
   relies on.
2. The committed stub list stubs only eligible modules, never `main`, and shrinks the real bundle.
3. `build_axiomc.run_with_stage1_fallback` retries a reduced-bundle failure with the complete bundle, and does not
   retry other failures.
"""

import io
import os
import subprocess
import sys

compiler, tmp, root = (os.path.abspath(p) for p in sys.argv[1:4])
sys.path.insert(0, os.path.join(root, "tools"))
import bootstrap  # noqa: E402
import build_axiomc  # noqa: E402


def expect(cond, what):
    if not cond:
        print("FAIL: %s" % what)
        sys.exit(1)


PROGRAM = """\
module m

fn used() -> i32 {
    40
}

fn unused() -> i32 {
    7
}

pub fn main() -> i32 {
    used() + 2
}
"""


# The host modules of the real bundle (intrinsics and their native providers): the stub helper writes and exits
# through them.
bundle = bootstrap.load_bundle_text(root)
PRELUDE = bundle[:bundle.index("\nmodule compiler.")] + "\n"


def build_and_run(text, name):
    src = os.path.join(tmp, name + ".ax")
    exe = os.path.join(tmp, name + ".exe")
    with open(src, "wb") as f:
        f.write((PRELUDE + text).encode("utf-8"))
    r = subprocess.run([compiler, "build", src, "-o", exe, "--std-root", os.path.join(root, "std")],
                       cwd=tmp, capture_output=True)
    expect(r.returncode == 0, "%s does not compile: %s" % (name, r.stderr.decode("utf-8", "replace")[-2000:]))
    return subprocess.run([exe], cwd=tmp, capture_output=True, timeout=60)


# 1. detection
text, stubbed = bootstrap.reduce_bundle(PROGRAM, {"m": {"unused", "main"}})
expect(stubbed == ["m.unused"], "main must never be stubbed, got %r" % stubbed)
r = build_and_run(text, "uncalled_stubbed")
expect(r.returncode == 42 and r.stderr == b"", "uncalled stub changed behaviour: rc=%d" % r.returncode)
text, stubbed = bootstrap.reduce_bundle(PROGRAM, {"m": {"used", "unused"}})
expect(stubbed == ["m.used", "m.unused"], "stub ids: %r" % stubbed)
r = build_and_run(text, "called_stubbed")
expect(r.returncode == bootstrap.STAGE1_STUB_EXIT, "called stub: exit %d, expected 97" % r.returncode)
expect(r.stderr == b"axiomc1: stage-1 stub reached #00000\n", "called stub: stderr %r" % r.stderr)
expect(bootstrap.reduce_bundle(PROGRAM, {}) == (PROGRAM, []), "an empty stub list must not change the bundle")

# 2. the committed list against the real bundle
stubs = bootstrap.load_stage1_stubs(root)
expect(stubs, "%s is missing or empty" % bootstrap.STAGE1_STUBS_REL)
bad = sorted(m for m in stubs if not any(m == p or m.startswith(p + ".") for p in bootstrap.STAGE1_STUB_ELIGIBLE))
expect(not bad, "stubbed modules outside STAGE1_STUB_ELIGIBLE: %s" % bad)
full = bundle
reduced, stubbed = bootstrap.reduce_bundle(full, stubs)
full_fns = bootstrap.scan_functions(full)
cut = set(stubbed)
cut_bytes = sum(f["close"] - f["open"] for f in full_fns if "%s.%s" % (f["module"], f["name"]) in cut)
total = sum(f["close"] - f["open"] for f in full_fns)
expect(len(stubbed) >= 1000 and cut_bytes * 100 >= total * 20,
       "stub list too stale: %d functions, %d of %d body bytes (need >= 20 %%); regenerate it"
       % (len(stubbed), cut_bytes, total))


# 3. fallback
def fallback_calls(fail_text, stubbed_count=1):
    calls = []
    real = bootstrap.main

    def fake(argv):
        calls.append(argv[argv.index("--stage1-bundle") + 1])
        bootstrap.stage1_stubbed_count = stubbed_count if calls[-1] == "reduced" else 0
        if calls[-1] == "reduced" and fail_text:
            sys.stderr.write(fail_text)
            return 1
        return 0

    bootstrap.main = fake
    real_stderr, real_stdout = sys.stderr, sys.stdout
    sys.stderr, sys.stdout = io.StringIO(), io.StringIO()
    try:
        rc = build_axiomc.run_with_stage1_fallback(["--stage1-bundle", "reduced"], False)
    finally:
        sys.stderr, sys.stdout = real_stderr, real_stdout
        bootstrap.main = real
    return rc, calls


for marker in ("bootstrap: FAIL stage1 (axiom0 -> axiomc1) rc=1\n",
               "bootstrap: FAIL stage2\naxiomc1: stage-1 stub reached #00012\n",
               "bootstrap: FAIL stage0-guard: axiomc1 failed to compile smoke program x (rc=97)\n"):
    expect(fallback_calls(marker) == (0, ["reduced", "full"]), "no fallback for %r" % marker)
expect(fallback_calls("bootstrap: FAIL fixed point\n") == (1, ["reduced"]), "unrelated failures must not be retried")
expect(fallback_calls("") == (0, ["reduced"]), "a successful reduced build must run once")
expect(fallback_calls("bootstrap: FAIL stage1 (axiom0 -> axiomc1) rc=1\n", 0) == (1, ["reduced"]),
       "nothing stubbed: the bundles are identical and must not be built twice")

print("T794 stub mechanism OK (%d functions stubbed, %d%% of body bytes)" % (len(stubbed), cut_bytes * 100 // total))
