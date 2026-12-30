#!/usr/bin/env python3
"""muse_batch — what branch `muse` has that main does not: the start of a review (CLAUDE.md, "Người gác cổng").

    python muse_batch.py        exit 0 there is work to review, 3 nothing new, 4 origin cannot be read

Muse works freely on its branch; Claude reviews when the owner asks. The output names the newest commit whose CI is green (the
one to review and merge), the tasks in it, and every commit that brought product files in without `taskctl accept` (the commit
hook does not run on a machine whose core.hooksPath is overridden). Findings become priority-0 tasks on main; Muse merges
main before each task and so meets them first.
"""
import json
import os
import re
import subprocess
import sys
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ci_status  # noqa: E402
import commit_guard  # noqa: E402

MUSE, MAIN = "origin/muse", "origin/main"


def git(*a):
    r = subprocess.run(["git", *a], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print("git %s failed: %s" % (" ".join(a[:3]), r.stderr.strip()[-500:]))
        sys.exit(4)
    return r.stdout.strip()


def unchecked(log):
    """Commits with product files that come neither from taskctl nor from a direct ci:/harness: fix; log = [(sha, subject)]."""
    out = []
    for sha, subject in log:
        if not re.match(r"T\d+\w*: ", subject):
            files = git("show", "--format=", "--name-only", sha).split("\n")
            if commit_guard.judge(subject, [f for f in files if f], {}):
                out.append((sha, subject))
    return out


def newest_green():
    m = re.search(r"github\.com[:/](.+?)(?:\.git)?/?$", git("remote", "get-url", "origin"))
    runs = ci_status.get(m.group(1), "actions/runs?branch=muse&per_page=50")["workflow_runs"] if m else []
    return next((r["head_sha"] for r in runs if r["name"] == "CI" and r["conclusion"] == "success"), None)


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    git("fetch", "-q", "origin")
    log = [tuple(x.split(" ", 1)) for x in git("log", "--no-merges", "--format=%h %s", MAIN + ".." + MUSE).splitlines()]
    if not log:
        print("nothing to review")
        return 3
    print("%d commits on muse that main does not have:" % len(log))
    for sha, subject in log:
        print("  %s %s" % (sha, subject))
    for sha, subject in unchecked(log):
        print("UNCHECKED COMMIT: %s %s" % (sha, subject))
    try:
        green = newest_green()
        print("newest commit with green CI: %s" % (green[:8] if green else "none"))
        if green:
            print("  %s commits after it" % git("rev-list", "--count", green + ".." + MUSE))
    except (OSError, ValueError, KeyError, urllib.error.URLError, json.JSONDecodeError) as e:
        print("CI UNKNOWN: %s" % e)
    return 0


if __name__ == "__main__":
    sys.exit(main())
