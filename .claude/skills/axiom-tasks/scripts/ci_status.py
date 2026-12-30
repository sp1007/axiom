#!/usr/bin/env python3
"""State of the public GitHub CI of the current branch (owner rule 2026-12-25: look at CI after every push).

    python ci_status.py            one summary line, then the failed step of a red run
    python ci_status.py --sha X    the run of commit X only
    python ci_status.py --branch B another branch than the current one

A branch without a finished run (new, or no pull request open yet) is judged by `main`.

Reads the public API without a login (60 requests an hour per address; one call here costs 1, a red run 1 more). It sends
nothing but the repository name of `origin`.

Exit codes: 0 green, 1 red, 3 no result yet (still running, cancelled by a newer push), 4 GitHub cannot be read,
5 `origin` is no GitHub repository (there is no CI). `taskctl accept` refuses on 1 and 4.
"""
import argparse
import json
import re
import subprocess
import sys
import urllib.parse
import urllib.request

API = "https://api.github.com/repos/%s/%s"


def get(repo, path):
    req = urllib.request.Request(API % (repo, path), headers={"User-Agent": "ci-status", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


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
        if state == "red":
            print("CI RED: " + line(last))
            print("  first red:  " + line(first_red))
            print("  last green: " + (line(green) if green else "not among the last %d runs" % len(runs)))
            for job in get(m.group(1), "actions/runs/%d/jobs" % last["id"])["jobs"]:
                for step in job["steps"]:
                    if step["conclusion"] == "failure":
                        print("  failed step: %s / %s" % (job["name"], step["name"]))
        elif state == "green":
            print("CI GREEN: " + line(last))
        if pending:
            print("CI RUNNING: " + line(pending))
        elif state == "none":
            print("CI: no finished run")
    except (OSError, ValueError, KeyError) as e:
        print("CI UNKNOWN: %s" % e)
        return 4
    return {"green": 0, "red": 1, "none": 3}[state]


if __name__ == "__main__":
    sys.exit(main())
