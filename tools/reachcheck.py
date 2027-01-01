#!/usr/bin/env python3
"""Check that every compiler module is reached by axiomc or owned by an open task.

The shipped compiler root is compiler/obj_link_driver/main.ax.  Reachability is
deliberately lexical and fail-closed: follow every top-level ``use compiler...``
(and ``pub use``) to the longest declared module prefix.  A file under
compiler/ that is not reached must be listed once in tools/reachcheck.allow
with a task id whose board status is not ``done``.  Stale, duplicate,
malformed, unknown-task and finished-task entries are errors, as are duplicate
module declarations and unresolved compiler imports.

Public functions in reached modules whose names occur nowhere else in reached
code are reported as information only (``--entrypoints`` lists them); a module
can be reached by ``use`` while some of its public entry points are still dead.
"""

import argparse
import collections
import os
import re
import sys
from pathlib import Path

ROOT_REL = Path("compiler/obj_link_driver/main.ax")
ALLOW_REL = Path("tools/reachcheck.allow")
TASK_DIRS = ("todo", "doing", "done")
MODULE_RE = re.compile(r"(?m)^module\s+([A-Za-z_][\w]*(?:\.[A-Za-z_][\w]*)*)\s*$")
USE_RE = re.compile(r"(?m)^[ \t]*(?:pub[ \t]+)?use[ \t]+(compiler(?:\.[A-Za-z_][\w]*)+)[ \t]*$")
PUB_FN_RE = re.compile(
    r"(?m)^pub[ \t]+(?:unsafe[ \t]+)?fn[ \t]+([A-Za-z_][\w]*)[ \t]*\("
)
WORD_RE = re.compile(r"\b[A-Za-z_][\w]*\b")
TASK_ID_RE = re.compile(r"^T\d+[a-z]?$")
FRONT_ID_RE = re.compile(r"(?m)^id:[ \t]*(\S+)[ \t]*$")
FRONT_STATUS_RE = re.compile(r"(?m)^status:[ \t]*(\S+)[ \t]*$")


def strip_comments_and_strings(text):
    """Blank comments and string literals while preserving line structure."""
    out = []
    i = 0
    n = len(text)
    block_depth = 0
    while i < n:
        if block_depth:
            if text.startswith("/*", i):
                block_depth += 1
                out.extend("  ")
                i += 2
            elif text.startswith("*/", i):
                block_depth -= 1
                out.extend("  ")
                i += 2
            else:
                out.append("\n" if text[i] == "\n" else " ")
                i += 1
            continue
        if text.startswith("//", i):
            while i < n and text[i] != "\n":
                out.append(" ")
                i += 1
            continue
        if text.startswith("/*", i):
            block_depth = 1
            out.extend("  ")
            i += 2
            continue
        if text[i] == '"':
            out.append('"')
            i += 1
            while i < n and text[i] != "\n":
                if text[i] == "\\" and i + 1 < n and text[i + 1] != "\n":
                    out.extend("  ")
                    i += 2
                    continue
                closing = text[i] == '"'
                out.append('"' if closing else " ")
                i += 1
                if closing:
                    break
            continue
        out.append(text[i])
        i += 1
    return "".join(out)


def line_count(text):
    if not text:
        return 0
    return text.count("\n") + (0 if text.endswith("\n") else 1)


def rel(root, path):
    return path.relative_to(root).as_posix()


def load_compiler(root, errors):
    compiler = root / "compiler"
    if not compiler.is_dir():
        errors.append("compiler/ directory is missing")
        return {}, {}, {}
    files = sorted(compiler.rglob("*.ax"))
    sources = {}
    code = {}
    modules = {}
    by_module = {}
    for path in files:
        name = rel(root, path)
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            errors.append("%s: cannot read as UTF-8: %s" % (name, exc))
            continue
        sources[name] = text
        stripped = strip_comments_and_strings(text)
        code[name] = stripped
        match = MODULE_RE.search(stripped)
        if not match:
            errors.append("%s: no module declaration" % name)
            continue
        module = match.group(1)
        modules[name] = module
        if module in by_module:
            errors.append(
                "%s: module %s is also declared by %s" % (name, module, by_module[module])
            )
        else:
            by_module[module] = name
        # A few facade files declare compiler.<name>.mod while imports use
        # compiler.<name>.  Accept the path-derived spelling as an alias, but
        # never let it hide a second declaration of that module.
        alias = name[:-3].replace("/", ".")
        if alias.endswith(".mod"):
            alias = alias[:-4]
        if alias != module:
            if alias in by_module and by_module[alias] != name:
                errors.append(
                    "%s: path alias %s collides with %s" % (name, alias, by_module[alias])
                )
            else:
                by_module.setdefault(alias, name)
    return sources, code, modules, by_module


def resolve_use(use, by_module):
    parts = use.split(".")
    while parts:
        candidate = ".".join(parts)
        if candidate in by_module:
            return by_module[candidate]
        parts.pop()
    return None


def reachable(root, code, by_module, errors):
    root_name = ROOT_REL.as_posix()
    if root_name not in code:
        errors.append("%s: axiomc root is missing" % root_name)
        return set()
    seen = {root_name}
    stack = [root_name]
    # Validate imports in every compiler file, not only reached ones: an
    # allowlisted module with a dangling compiler import is not connectable
    # as-is and must not pass silently.
    deps = {}
    for name in sorted(code):
        found = []
        for use in USE_RE.findall(code[name]):
            target = resolve_use(use, by_module)
            if target is None:
                errors.append("%s: unresolved compiler import %s" % (name, use))
            elif target != name:
                found.append(target)
        deps[name] = found
    while stack:
        name = stack.pop()
        for target in deps.get(name, ()):  # root is in code, checked above
            if target not in seen:
                seen.add(target)
                stack.append(target)
    return seen


def load_tasks(root, errors):
    tasks = {}
    base = root / "_workspaces" / "tasks"
    for dirname in TASK_DIRS:
        directory = base / dirname
        if not directory.is_dir():
            errors.append("_workspaces/tasks/%s: directory is missing" % dirname)
            continue
        for path in sorted(directory.glob("*.md")):
            try:
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError) as exc:
                errors.append("%s: cannot read task: %s" % (rel(root, path), exc))
                continue
            id_match = FRONT_ID_RE.search(text)
            status_match = FRONT_STATUS_RE.search(text)
            if not id_match or not status_match:
                errors.append("%s: task has no id/status front matter" % rel(root, path))
                continue
            task_id = id_match.group(1)
            status = status_match.group(1)
            if task_id in tasks:
                errors.append(
                    "task %s is duplicated: %s and %s"
                    % (task_id, tasks[task_id][1], rel(root, path))
                )
            tasks[task_id] = (status, rel(root, path))
            expected = "done" if dirname == "done" else None
            if expected and status != expected:
                errors.append("%s: status %s in done/" % (rel(root, path), status))
            if dirname == "doing" and status != "doing":
                errors.append("%s: status %s in doing/" % (rel(root, path), status))
    return tasks


def load_allow(root, allow_path, errors):
    entries = {}
    if not allow_path.is_file():
        errors.append("%s: allowlist is missing" % rel(root, allow_path))
        return entries
    try:
        lines = allow_path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        errors.append("%s: cannot read allowlist: %s" % (rel(root, allow_path), exc))
        return entries
    for number, raw in enumerate(lines, 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        body, sep, _comment = line.partition("#")
        fields = body.split()
        where = "%s:%d" % (rel(root, allow_path), number)
        if len(fields) != 2:
            errors.append("%s: expected '<compiler/path.ax> <task-id>'" % where)
            continue
        path, task_id = fields
        if not path.startswith("compiler/") or not path.endswith(".ax") or ".." in Path(path).parts:
            errors.append("%s: not a compiler module path: %s" % (where, path))
            continue
        if not TASK_ID_RE.match(task_id):
            errors.append("%s: malformed task id: %s" % (where, task_id))
            continue
        if path in entries:
            errors.append("%s: duplicate allowlist entry for %s" % (where, path))
            continue
        entries[path] = (task_id, number)
    return entries


def public_entrypoints(code, reached):
    words = collections.Counter()
    for name in reached:
        words.update(WORD_RE.findall(code[name]))
    dead = []
    for name in sorted(reached):
        for fn in PUB_FN_RE.findall(code[name]):
            if fn != "main" and words[fn] == 1:
                dead.append((name, fn))
    return dead


def check(root, allow_path):
    errors = []
    sources, code, modules, by_module = load_compiler(root, errors)
    reached = reachable(root, code, by_module, errors)
    tasks = load_tasks(root, errors)
    allow = load_allow(root, allow_path, errors)

    all_files = set(sources)
    unreached = sorted(all_files - reached)
    for name in unreached:
        if name not in allow:
            errors.append(
                "%s (%s): not reached by use from %s and not in %s"
                % (name, modules.get(name, "?"), ROOT_REL.as_posix(), ALLOW_REL.as_posix())
            )
    for name, (task_id, number) in sorted(allow.items()):
        where = "%s:%d" % (ALLOW_REL.as_posix(), number)
        if name not in all_files:
            errors.append("%s: allowlisted module does not exist: %s" % (where, name))
        elif name in reached:
            errors.append("%s: stale allowlist entry, module is reached: %s" % (where, name))
        if task_id not in tasks:
            errors.append("%s: %s names unknown task %s" % (where, name, task_id))
        elif tasks[task_id][0] == "done":
            errors.append(
                "%s: %s is owned by finished task %s (%s)"
                % (where, name, task_id, tasks[task_id][1])
            )

    stats = {
        "files": len(all_files),
        "lines": sum(line_count(sources[name]) for name in all_files),
        "reached_files": len(reached & all_files),
        "reached_lines": sum(line_count(sources[name]) for name in reached & all_files),
        "unreached_files": len(unreached),
        "unreached_lines": sum(line_count(sources[name]) for name in unreached),
        "allow_entries": len(allow),
    }
    return errors, stats, public_entrypoints(code, reached & all_files), unreached, modules, allow


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--root",
        default=str(Path(__file__).resolve().parents[1]),
        help="repository root (default: parent of tools/)",
    )
    parser.add_argument(
        "--allow",
        default=None,
        help="allowlist path (default: <root>/tools/reachcheck.allow)",
    )
    parser.add_argument(
        "--entrypoints",
        action="store_true",
        help="also list public functions in reached modules that nothing names",
    )
    parser.add_argument(
        "--list-unreached",
        action="store_true",
        help="list every unreached module with its allowlist task",
    )
    args = parser.parse_args(argv)
    root = Path(args.root).resolve()
    allow_path = Path(args.allow).resolve() if args.allow else root / ALLOW_REL
    errors, stats, dead, unreached, modules, allow = check(root, allow_path)

    print(
        "reachcheck: %(reached_files)d/%(files)d compiler files reached by use "
        "(%(reached_lines)d/%(lines)d lines); %(unreached_files)d unreached "
        "(%(unreached_lines)d lines), %(allow_entries)d allowlist entries"
        % stats
    )
    print(
        "reachcheck: %d public entry points in reached modules are named nowhere else"
        " (information only)" % len(dead)
    )
    if args.list_unreached:
        for name in unreached:
            task = allow.get(name, ("-", 0))[0]
            print("  unreached %s %s %s" % (name, modules.get(name, "?"), task))
    if args.entrypoints:
        for name, fn in dead:
            print("  entrypoint %s %s" % (name, fn))
    for error in errors:
        print("reachcheck: ERROR %s" % error, file=sys.stderr)
    if errors:
        print("reachcheck: FAIL (%d error(s))" % len(errors), file=sys.stderr)
        return 1
    print("reachcheck: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
