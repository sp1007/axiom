"""T782 QA (adversarial): poisoned per-function arena resets on the artifact paths the engineer's test does not reach.

usage: qa_poison_artifacts.py <compiler> <repo root> <tmp dir>

Every build is done twice, without and with `AXIOM_DEBUG_POISON_ARENA=1`, and every output file must be byte-identical:
  1. `qa_poison_mix.ax` (string literals, panic sites with messages, closures, functions sharing custom `@section`s)
     at -O0 and -O1; the poisoned executable is run: exit 101, exact stdout, the last panic message on stderr.
  2. a DLL (`--kind dll`) with `@export`, a renamed `@export("...")` (`.drectve` export built from per-function names),
     an `@entry` function (DLL entry alias built from the per-function `fn_ty`) and closures: `.dll` and `.lib`.
  3. freestanding images with `@entry` in a custom section (`--profile freestanding` and `--profile kernel`), as `.exe`
     and as `--emit=obj` (the object path keeps the per-function symbols local/global by name).
"""

import hashlib
import os
import subprocess
import sys

COMPILER = sys.argv[1]
ROOT = sys.argv[2]
TMP = sys.argv[3]
STD = ["--std-root", os.path.join(ROOT, "std")]

DLL_SRC = """\
module qa_poison_dll

fn __ax_resolve_module_bindings() -> bool {
    true
}

fn helper_closure(n: i32) -> i32 {
    let f = |x: i32| x * n + 1;
    f(3)
}

@entry
fn qa_dll_entry(hinst: usize, reason: u32, reserved: *const u8) -> bool {
    let _ = reserved;
    if reason == 1u32 {
        return hinst != 0;
    }
    true
}

@export
pub fn qa_add(a: i32, b: i32) -> i32 {
    a + b + helper_closure(0) - 1
}

@export("qa_renamed_mul")
pub fn qa_mul_impl(a: i32, b: i32) -> i32 {
    a * b
}

@export("qa_renamed_sub")
pub fn qa_sub_impl(a: i32, b: i32) -> i32 {
    print("qa-poison-dll-literal\\n");
    a - b
}
"""


def fail(msg):
    sys.stderr.write("FAIL: %s\n" % msg)
    sys.exit(1)


def sha(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def compile_twice(tag, args_for, outputs_for):
    """args_for(variant) -> compiler args; outputs_for(variant) -> list of output files to compare."""
    outs = []
    for variant in ("plain", "poison"):
        env = dict(os.environ)
        env.pop("AXIOM_DEBUG_POISON_ARENA", None)
        if variant == "poison":
            env["AXIOM_DEBUG_POISON_ARENA"] = "1"
        args = args_for(variant)
        r = subprocess.run([COMPILER] + args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
        if r.returncode != 0:
            fail("%s (%s): `%s` exited %d; stderr=%r" % (tag, variant, " ".join(args), r.returncode, r.stderr[:600]))
        files = outputs_for(variant)
        for p in files:
            if not os.path.isfile(p) or os.path.getsize(p) == 0:
                fail("%s (%s): missing or empty output %s" % (tag, variant, p))
        outs.append([sha(p) for p in files])
    if outs[0] != outs[1]:
        fail("%s: output differs when the per-function arena is poisoned (%s vs %s)" % (tag, outs[0], outs[1]))
    return len(outs[0])


def out(name):
    return os.path.join(TMP, name)


def check_mix():
    src = os.path.join(ROOT, "tests", "perf", "memory", "fn_arena", "qa_poison_mix.ax")
    n = 0
    for opt in ("O0", "O1"):
        n += compile_twice(
            "qa_poison_mix -" + opt,
            lambda v, opt=opt: ["build"] + STD + ["-" + opt, "-o", out("mix_%s_%s.exe" % (opt, v)), src],
            lambda v, opt=opt: [out("mix_%s_%s.exe" % (opt, v))],
        )
        r = subprocess.run([out("mix_%s_poison.exe" % opt)], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        if r.returncode != 101:
            fail("qa_poison_mix -%s: exit %d, expected 101" % (opt, r.returncode))
        if r.stdout != b"qa-poison: alpha-literal\nqa-poison: beta-literal-longer\nqa-poison: 61\n":
            fail("qa_poison_mix -%s: stdout %r" % (opt, r.stdout))
        if b"qa-poison: last panic message" not in r.stderr:
            fail("qa_poison_mix -%s: panic message missing from stderr %r" % (opt, r.stderr[:300]))
    return n


def check_dll():
    src = out("qa_poison_dll.ax")
    with open(src, "w", encoding="utf-8", newline="\n") as f:
        f.write(DLL_SRC)
    n = 0
    for v in ("plain", "poison"):
        os.makedirs(out("dll_" + v), exist_ok=True)
    n += compile_twice(
        "qa_poison_dll",
        lambda v: ["build"] + STD + ["--kind", "dll", "-o", os.path.join(out("dll_" + v), "qa_poison_dll.dll"), src],
        lambda v: [os.path.join(out("dll_" + v), "qa_poison_dll.dll"), os.path.join(out("dll_" + v), "qa_poison_dll.lib")],
    )
    with open(os.path.join(out("dll_poison"), "qa_poison_dll.dll"), "rb") as f:
        data = f.read()
    for name in (b"qa_add", b"qa_renamed_mul", b"qa_renamed_sub"):
        if name not in data:
            fail("qa_poison_dll: export %r missing from the poisoned DLL" % name)
    return n


def check_freestanding():
    fx = os.path.join(ROOT, "tests", "link", "freestanding", "fixtures")
    n = 0
    for fixture, profile in (("qa_entry_sec.ax", "freestanding"), ("fs_full.ax", "freestanding"),
                             ("fs_min.ax", "kernel"), ("fs_panic_handler.ax", "freestanding")):
        src = os.path.join(fx, fixture)
        base = os.path.splitext(fixture)[0]
        n += compile_twice(
            "%s --profile %s" % (fixture, profile),
            lambda v, b=base, p=profile, s=src: ["build"] + STD + ["--profile", p, "-o", out("%s_%s_%s.exe" % (b, p, v)), s],
            lambda v, b=base, p=profile: [out("%s_%s_%s.exe" % (b, p, v))],
        )
        n += compile_twice(
            "%s --profile %s --emit=obj" % (fixture, profile),
            lambda v, b=base, p=profile, s=src: ["build"] + STD + ["--profile", p, "--emit=obj", "-o", out("%s_%s_%s.obj" % (b, p, v)), s],
            lambda v, b=base, p=profile: [out("%s_%s_%s.obj" % (b, p, v))],
        )
    return n


total = check_mix() + check_dll() + check_freestanding()
print("qa poison artifacts: %d output files byte-identical with poisoning" % total)
print("qa-poison-artifacts ok")
