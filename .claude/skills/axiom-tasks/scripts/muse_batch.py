#!/usr/bin/env python3
"""muse_batch — hand a batch of tasks over between Muse (writes on branch `muse`) and Claude (reviews, merges into main).

Muse:    python3 muse_batch.py ready T601 T602 [--note TEXT]   waits for the CI of the pushed HEAD, then commit + push of the
                                                                hand-over file: 0 handed over, 1 CI is red (fix first),
                                                                3 CI has no result yet (run `ready` again)
         python3 muse_batch.py wait [--minutes 50]              wait for the result: 0 merged (start the next batch),
                                                                10 returned (read the printed review file, fix, `ready`
                                                                again), 3 no result yet (run `wait` again)
Claude:  python muse_batch.py status                            0 a batch waits for review, 3 nothing to do
         python muse_batch.py returned REVIEW_FILE              on branch muse: commit + push the review; Muse sees 10
         (approved = `muse` merged into main; nothing else to record)

The state is `_workspaces/muse-batch.json` on branch muse; both sides read it from origin, so no pull request, no API token
and no person in between is needed. `status` also lists commits that brought product files in without `taskctl accept`: the
commit hook does not run on a machine whose core.hooksPath is overridden.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import commit_guard  # noqa: E402

FILE = "_workspaces/muse-batch.json"
BRANCH, MAIN = "origin/muse", "origin/main"


def git(*a, check=True):
    r = subprocess.run(["git", *a], capture_output=True, text=True, encoding="utf-8", errors="replace")
    if check and r.returncode != 0:
        sys.exit("git %s failed: %s" % (" ".join(a[:3]), r.stderr.strip()[-500:]))
    return r


def fetch():
    return git("fetch", "-q", "origin", check=False).returncode == 0


def merged():
    return git("merge-base", "--is-ancestor", BRANCH, MAIN, check=False).returncode == 0


def state():
    r = git("show", "%s:%s" % (BRANCH, FILE), check=False)
    try:
        return json.loads(r.stdout) if r.returncode == 0 else {}
    except ValueError:
        return {}


def unchecked_commits():
    """Commits of the batch that carry product files but come neither from taskctl nor from a direct ci:/harness: fix."""
    out = []
    for line in git("log", "--no-merges", "--format=%h %s", "%s..%s" % (MAIN, BRANCH)).stdout.splitlines():
        sha, subject = line.split(" ", 1)
        if re.match(r"T\d+\w*: ", subject):
            continue
        files = git("show", "--format=", "--name-only", sha).stdout.split("\n")
        if commit_guard.judge(subject, [f for f in files if f], {}):
            out.append(line)
    return out


def ci_of_head(minutes, every):
    """ci_status.py for the pushed HEAD of muse: 0 green, 1 red, anything else = no result in time."""
    if not fetch() or git("rev-parse", "HEAD").stdout != git("rev-parse", BRANCH).stdout:
        sys.exit("HEAD is not what origin/muse has: git push origin muse first")
    sha = git("rev-parse", "HEAD").stdout.strip()
    end = time.time() + minutes * 60
    while True:
        r = subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "ci_status.py"),
                            "--branch", "muse", "--sha", sha[:12]], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode in (0, 1) or time.time() >= end:
            print(r.stdout.strip())
            return r.returncode
        time.sleep(min(every, max(1, end - time.time())))


def write_and_push(data, extra, subject):
    root = git("rev-parse", "--show-toplevel").stdout.strip()
    if git("rev-parse", "--abbrev-ref", "HEAD").stdout.strip() != "muse":
        sys.exit("not on branch muse")
    with open(os.path.join(root, FILE), "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    files = [os.path.join(root, FILE)] + extra
    git("add", "--", *files)
    git("commit", "-q", "-m", subject, "--", *files)
    git("push", "-q", "origin", "HEAD:muse")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("ready")
    p.add_argument("tasks", nargs="+")
    p.add_argument("--note", default="")
    p.add_argument("--minutes", type=float, default=50)
    p.add_argument("--every", type=float, default=240)
    p = sub.add_parser("wait")
    p.add_argument("--minutes", type=float, default=50)
    p.add_argument("--every", type=float, default=180, help="seconds between two looks")
    sub.add_parser("status")
    p = sub.add_parser("returned")
    p.add_argument("review")
    args = ap.parse_args()

    if args.cmd == "ready":
        rc = ci_of_head(args.minutes, args.every)
        if rc == 1:
            print("NOT READY: CI is red; fix it on this branch, push, run `ready` again")
            return 1
        if rc != 0:
            print("NOT READY: CI has no result yet; run `ready` again")
            return 3
        write_and_push({"state": "ready", "tasks": args.tasks, "note": args.note}, [], "board: batch ready for review")
        print("READY: %s - now run `muse_batch.py wait`" % " ".join(args.tasks))
        return 0
    if args.cmd == "returned":
        fetch()
        data = dict(state(), state="returned", review=args.review.replace("\\", "/"))
        write_and_push(data, [args.review], "board: batch returned after review")
        print("RETURNED: " + args.review)
        return 0
    if args.cmd == "status":
        if not fetch():
            print("cannot read origin")
            return 4
        if merged():
            print("nothing to review: muse is in main")
            return 3
        s = state()
        print("%s: %s %s" % (s.get("state", "no hand-over file"), " ".join(s.get("tasks", [])), s.get("note", "")))
        print(git("log", "--no-merges", "--format=  %h %s", "%s..%s" % (MAIN, BRANCH)).stdout.rstrip())
        for c in unchecked_commits():
            print("UNCHECKED COMMIT: " + c)
        return 0 if s.get("state") == "ready" else 3
    end = time.time() + args.minutes * 60
    while True:
        if fetch():
            if merged():
                print("MERGED: git switch muse && git merge --ff-only origin/main, then start the next batch")
                return 0
            s = state()
            if s.get("state") == "returned":
                print("RETURNED: git pull --ff-only, read %s, fix every finding, then `ready` again" % s.get("review"))
                return 10
        if time.time() >= end:
            print("no result yet: run `wait` again")
            return 3
        time.sleep(min(args.every, max(1, end - time.time())))


if __name__ == "__main__":
    sys.exit(main())
