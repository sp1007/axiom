#!/usr/bin/env python3
"""Scenario driver for tools/reachcheck.py (T798d).

Each scenario builds a tiny repository in a temporary directory and runs the
real checker against it.  No compiler runs.
"""

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CHECK = ROOT / "tools" / "reachcheck.py"

BASE = {
    "compiler/obj_link_driver/main.ax": (
        "module compiler.obj_link_driver.main\n"
        "use compiler.used.helper\n"
        "pub fn main() -> i32 { helper() }\n"
    ),
    "compiler/used/mod.ax": (
        "module compiler.used\n"
        "pub fn helper() -> i32 { 1 }\n"
        "pub fn nobody_calls_me() -> i32 { 2 }\n"
    ),
    "compiler/unused/mod.ax": "module compiler.unused\npub fn unused() -> i32 { 3 }\n",
    "_workspaces/tasks/todo/T900-open.md": "---\nid: T900\nstatus: todo\n---\n",
    "_workspaces/tasks/doing/T901-doing.md": "---\nid: T901\nstatus: doing\n---\n",
    "_workspaces/tasks/done/T902-done.md": "---\nid: T902\nstatus: done\n---\n",
    "tools/reachcheck.allow": "compiler/unused/mod.ax T900  # connect it\n",
}


class Failure(Exception):
    pass


def expect(cond, what):
    if not cond:
        raise Failure(what)


def write(root, rel, text):
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make(root, changes):
    files = dict(BASE)
    for rel, text in changes.items():
        if text is None:
            files.pop(rel, None)
        else:
            files[rel] = text
    for rel, text in files.items():
        write(root, rel, text)
    # The board directories must exist even when a scenario removes a task.
    for name in ("todo", "doing", "done"):
        (root / "_workspaces" / "tasks" / name).mkdir(parents=True, exist_ok=True)


def run(root, *args):
    env = dict(os.environ)
    env["PYTHONUTF8"] = "1"
    result = subprocess.run(
        [sys.executable, str(CHECK), "--root", str(root), *args],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        env=env,
    )
    return (
        result.returncode,
        result.stdout.decode("utf-8", "replace"),
        result.stderr.decode("utf-8", "replace"),
    )


def healthy(root):
    rc, out, err = run(root, "--entrypoints")
    expect(rc == 0, "healthy tree must pass: %s %s" % (out, err))
    expect("reachcheck: OK" in out, out)
    expect("entrypoint compiler/used/mod.ax nobody_calls_me" in out, out)
    expect("entrypoint compiler/used/mod.ax helper" not in out, out)


def unused_module(root):
    write(root, "compiler/extra/mod.ax", "module compiler.extra\npub fn extra() -> i32 { 4 }\n")
    rc, out, err = run(root)
    expect(rc == 1, "unused module must fail: %s %s" % (out, err))
    expect("compiler/extra/mod.ax" in err and "not reached" in err, err)


def finished_task(root):
    write(root, "tools/reachcheck.allow", "compiler/unused/mod.ax T902\n")
    rc, out, err = run(root)
    expect(rc == 1, "finished-task entry must fail: %s %s" % (out, err))
    expect("finished task T902" in err, err)


def unknown_task(root):
    write(root, "tools/reachcheck.allow", "compiler/unused/mod.ax T999\n")
    rc, out, err = run(root)
    expect(rc == 1 and "unknown task T999" in err, "%s %s" % (out, err))


def stale_entry(root):
    write(
        root,
        "tools/reachcheck.allow",
        "compiler/unused/mod.ax T900\ncompiler/used/mod.ax T900\n",
    )
    rc, out, err = run(root)
    expect(rc == 1 and "stale allowlist entry" in err, "%s %s" % (out, err))


def duplicate_and_malformed(root):
    write(
        root,
        "tools/reachcheck.allow",
        "compiler/unused/mod.ax T900\ncompiler/unused/mod.ax T901\nnonsense\n",
    )
    rc, out, err = run(root)
    expect(rc == 1, "%s %s" % (out, err))
    expect("duplicate allowlist entry" in err, err)
    expect("expected '<compiler/path.ax> <task-id>'" in err, err)


def unresolved_import(root):
    write(
        root,
        "compiler/unused/mod.ax",
        "module compiler.unused\nuse compiler.missing.thing\npub fn unused() -> i32 { 3 }\n",
    )
    rc, out, err = run(root)
    expect(rc == 1 and "unresolved compiler import" in err, "%s %s" % (out, err))


SCENARIOS = {
    "healthy": healthy,
    "unused_module": unused_module,
    "finished_task": finished_task,
    "unknown_task": unknown_task,
    "stale_entry": stale_entry,
    "duplicate_and_malformed": duplicate_and_malformed,
    "unresolved_import": unresolved_import,
}


def main(argv):
    if len(argv) != 2 or argv[1] not in SCENARIOS:
        print("usage: driver.py <%s>" % "|".join(sorted(SCENARIOS)), file=sys.stderr)
        return 2
    name = argv[1]
    try:
        with tempfile.TemporaryDirectory(prefix="reachcheck-") as tmp:
            root = Path(tmp) / "repo"
            root.mkdir()
            make(root, {})
            SCENARIOS[name](root)
    except Failure as exc:
        print("FAIL %s: %s" % (name, exc), file=sys.stderr)
        return 1
    print("OK %s" % name)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(newline="\n")  # exact stdout also on Windows
    raise SystemExit(main(sys.argv))
