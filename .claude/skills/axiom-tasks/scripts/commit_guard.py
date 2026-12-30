#!/usr/bin/env python3
"""commit_guard — git hook `commit-msg` (.githooks/commit-msg): unfinished task work never enters a commit.

Commit e490493d ("arch: open T588y") was a plain `git commit` that also took 12 unfinished files of T563 along and broke
both CI bootstraps. Rules for the staged files (owner decision 2026-12-30):
    - planning files (_workspaces/, spec/, .claude/, .githooks/, *.md in the root) may be in any commit;
    - every other file (compiler/, std/, tests/, tools/, bootstrap/, .github/ ...) only in a commit made by
      `taskctl accept|commit|commit-report`, which checks the change set, or in a small direct fix whose subject starts with
      `ci:` or `harness:`, and then no file under the paths/locks of a task in doing/.
Merges and `git revert` pass. Exit 0 ok, 1 refused.
"""
import os
import re
import subprocess
import sys

PLANNING = ("_workspaces/", "spec/", ".claude/", ".githooks/")
DIRECT = ("ci:", "harness:")
VIA_TASKCTL = "AXIOM_COMMIT_VIA_TASKCTL"


def is_planning(f):
    return f.startswith(PLANNING) or ("/" not in f and f.endswith(".md"))


def doing_paths(root):
    out = {}
    d = os.path.join(root, "_workspaces", "tasks", "doing")
    for name in sorted(os.listdir(d)) if os.path.isdir(d) else []:
        if not name.endswith(".md"):
            continue
        with open(os.path.join(d, name), encoding="utf-8") as fh:
            head = fh.read().split("\n---", 1)[0]
        paths = []
        for m in re.finditer(r"^(?:paths|locks):\s*\[(.*?)\]", head, re.M):
            paths += [p.strip().strip("'\"").rstrip("/") for p in m.group(1).split(",") if p.strip()]
        out[name.split("-", 1)[0]] = paths
    return out


def judge(subject, files, doing):
    """List of reasons to refuse; empty = the commit is fine."""
    product = [f for f in files if not is_planning(f)]
    if not product:
        return []
    if not subject.startswith(DIRECT):
        return ["%s: not a planning file" % f for f in product]
    return ["%s: belongs to running task %s" % (f, t) for f in product for t, paths in sorted(doing.items())
            if any(f == p or f.startswith(p + "/") for p in paths)]


def main(argv):
    if os.environ.get(VIA_TASKCTL):
        return 0

    def git(*a):
        return subprocess.run(["git", *a], capture_output=True, text=True, encoding="utf-8").stdout
    root = git("rev-parse", "--show-toplevel").strip()
    if os.path.exists(os.path.join(root, git("rev-parse", "--git-path", "MERGE_HEAD").strip())):
        return 0
    with open(argv[0], encoding="utf-8") as fh:
        subject = next((x.strip() for x in fh if x.strip() and not x.startswith("#")), "")
    if subject.startswith('Revert "'):
        return 0
    files = [f for f in git("diff", "--cached", "--name-only", "--no-renames", "-z").split("\0") if f]
    bad = judge(subject, files, doing_paths(root))
    if not bad:
        return 0
    print("COMMIT REFUSED (%s): this commit would carry work that no gate has checked:" % subject[:60], file=sys.stderr)
    for b in bad[:20]:
        print("  " + b, file=sys.stderr)
    if len(bad) > 20:
        print("  ... %d more" % (len(bad) - 20), file=sys.stderr)
    print("Take them out: git restore --staged -- <file>  (the files stay on disk).\n"
          "Finished task: python .claude/skills/axiom-tasks/scripts/taskctl.py accept <ID>.\n"
          "Direct CI or harness fix: subject `ci: ...` or `harness: ...`, only the files of the fix.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
