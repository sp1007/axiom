#!/usr/bin/env python3
"""State of the public GitHub CI of the current branch (owner rule 2026-12-25: look at CI after every push).

    python ci_status.py            one summary line, then the failed step of a red run
    python ci_status.py --sha X    the run of commit X only
    python ci_status.py --branch B another branch than the current one

A branch without a finished run (new, or no pull request open yet) is judged by `main`.

Reads the public API without a login (60 requests an hour per address; one call here costs 1, a red run 1 more). It sends
nothing but the repository name of `origin`.

Nobody waits for a running CI: a red run whose fix is pushed (a `ci:` commit or an accepted task with `ci_fix: true`) and
still runs counts as "no result yet", and a running CI is red as soon as one of its jobs failed.

When the address has no requests left (a cloud machine shares its address), the state comes from the status badge of the
workflow, which GitHub serves without that limit: "passing" is green, "failing" is red (also while a fix runs), everything else
is "cannot be read". The badge speaks of the newest finished run of the branch and names no commit.

Exit codes: 0 green, 1 red, 3 no result yet (still running, cancelled by a newer push, fix on its way), 4 GitHub cannot be read,
5 `origin` is no GitHub repository (there is no CI). `taskctl accept` refuses on 1 and 4.
"""
import argparse
import glob
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com/repos/%s/%s"


def get(repo, path):
    req = urllib.request.Request(API % (repo, path), headers={"User-Agent": "ci-status", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def badge_state(svg):
    """0 green, 1 red, 4 unknown; the title of the badge reads `CI - passing`."""
    m = re.search(r"<title>CI - ([a-z ]+)</title>", svg)
    return {"passing": 0, "failing": 1}.get(m.group(1) if m else "", 4)


def from_badge(repo, branch):
    url = "https://github.com/%s/actions/workflows/ci.yml/badge.svg?branch=%s&event=push" % (repo, urllib.parse.quote(branch, safe=""))
    req = urllib.request.Request(url, headers={"User-Agent": "ci-status", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(req, timeout=20) as r:
        code = badge_state(r.read().decode("utf-8", "replace"))
    print("CI %s: branch %s, newest finished run (status badge; the API has no requests left for this address)"
          % ({0: "GREEN", 1: "RED"}.get(code, "UNKNOWN"), branch))
    return code


def line(run):
    title = run["display_title"].encode("ascii", "replace").decode()
    return "%s run=%s %s" % (run["head_sha"][:8], run["id"], title[:70])


def judge(runs):
    """(state, newest finished run, first red run after the last green one, last green run, newest pending run); newest first."""
    pending = next((r for r in runs if r["status"] != "completed"), None)
    done = [r for r in runs if r["status"] == "completed" and r["conclusion"] not in ("cancelled", "skipped")]
    if not done:
        return "none", None, None, None, pending
    if done[0]["conclusion"] == "success":
        return "green", done[0], None, done[0], pending
    first_red, green = done[0], None
    for r in done[1:]:
        if r["conclusion"] == "success":
            green = r
            break
        first_red = r
    return "red", done[0], first_red, green, pending


def is_fix(subject, done_dir):
    """A commit that repairs CI: subject `ci: ...`, or the accept commit of a task with `ci_fix: true`."""
    if subject.startswith("ci:"):
        return True
    m = re.match(r"(T\d+\w*): ", subject)
    for p in glob.glob(os.path.join(done_dir, m.group(1) + "-*.md")) if m else []:
        with open(p, encoding="utf-8") as f:
            if re.search(r"^ci_fix:\s*true\s*$", f.read().split("\n---", 1)[0], re.M | re.I):
                return True
    return False


def fix_pushed(red_sha, new_sha):
    root = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", ".."))
    r = subprocess.run(["git", "log", "--format=%s", "%s..%s" % (red_sha, new_sha)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    done = os.path.join(root, "_workspaces", "tasks", "done")
    return r.returncode == 0 and any(is_fix(s, done) for s in r.stdout.splitlines())


def main(argv=None):
    ap = argparse.ArgumentParser(description="State of the GitHub CI")
    ap.add_argument("--branch", help="default: the current branch")
    ap.add_argument("--sha", help="only the run of this commit (a prefix is enough)")
    args = ap.parse_args(argv)
    url = subprocess.run(["git", "remote", "get-url", "origin"], capture_output=True, text=True).stdout.strip()
    m = re.search(r"github\.com[:/](.+?)(?:\.git)?/?$", url)
    if not m:
        print("CI UNKNOWN: origin is not a GitHub repository")
        return 5
    try:
        here = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], capture_output=True, text=True).stdout.strip()
        branch = args.branch or (here if here not in ("", "HEAD") else "main")
        for b in dict.fromkeys((branch, "main")):
            runs = get(m.group(1), "actions/runs?branch=%s&per_page=50" % urllib.parse.quote(b, safe=""))["workflow_runs"]
            runs = [r for r in runs if r["name"] == "CI" and (not args.sha or r["head_sha"].startswith(args.sha))]
            state, last, first_red, green, pending = judge(runs)
            if state != "none" or pending and args.sha:
                break
        if b != "main":
            print("branch " + b)
        if pending and last and pending["id"] < last["id"]:
            pending = None
        failed_jobs = [j["name"] for j in get(m.group(1), "actions/runs/%d/jobs" % pending["id"])["jobs"]
                       if j["conclusion"] == "failure"] if pending else []
        if failed_jobs:
            state, last, pending = "red", pending, None
            first_red = first_red or last
        elif state == "red" and pending and fix_pushed(last["head_sha"], pending["head_sha"]):
            print("CI was red at %s; its fix is pushed and runs" % last["head_sha"][:8])
            state = "none"
        if state == "red":
            print("CI RED: " + line(last))
            print("  first red:  " + line(first_red))
            print("  last green: " + (line(green) if green else "not among the last %d runs" % len(runs)))
            for job in get(m.group(1), "actions/runs/%d/jobs" % last["id"])["jobs"]:
                for step in job["steps"]:
                    if step["conclusion"] == "failure":
                        print("  failed step: %s / %s" % (job["name"], step["name"]))
                if job["conclusion"] == "failure":
                    for note in get(m.group(1), "check-runs/%d/annotations" % job["id"]):
                        if note["annotation_level"] == "failure" and "exit code" not in note["message"]:
                            print("    " + note["message"].encode("ascii", "replace").decode()[:400])
        elif state == "green":
            print("CI GREEN: " + line(last))
        if pending:
            print("CI RUNNING: " + line(pending))
        if state == "none" and not pending:
            print("CI: no finished run")
    except urllib.error.HTTPError as e:
        if e.code in (403, 429) and not args.sha:
            try:
                return from_badge(m.group(1), b)
            except (OSError, ValueError) as e2:
                e = e2
        print("CI UNKNOWN: %s" % e)
        return 4
    except (OSError, ValueError, KeyError) as e:
        print("CI UNKNOWN: %s" % e)
        return 4
    return {"green": 0, "red": 1, "none": 3}[state]


if __name__ == "__main__":
    sys.exit(main())
