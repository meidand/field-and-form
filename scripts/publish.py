#!/usr/bin/env python3
"""Commit the store's product files and push them, so GitHub Pages republishes the site.

  python3 scripts/publish.py "message"

Used by the admin's Approve button. Pushing needs command-line git to be signed in to
GitHub once (see README, "One-time setup: publishing from the admin").
"""
import os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# only the store's content is published from the admin
PATHS = ["products.js", "images", "data/product_edits.json"]


def git(*args, timeout=60):
    env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}   # never hang waiting for a password
    return subprocess.run(["git", *args], cwd=ROOT, env=env, capture_output=True, text=True, timeout=timeout)


def publish(message):
    """Returns {"ok": bool, "message": str}."""
    try:
        paths = [p for p in PATHS if os.path.exists(os.path.join(ROOT, p))]
        git("add", "-A", "--", *paths)
        if git("diff", "--cached", "--quiet").returncode != 0:
            r = git("commit", "-m", message, "-m", "Published from the store admin.", "--", *paths)
            if r.returncode != 0:
                return {"ok": False, "message": "Couldn't save the change in git: " + (r.stderr or r.stdout).strip()[:300]}
        ahead = git("rev-list", "--count", "@{u}..HEAD").stdout.strip()
        if ahead == "0":
            return {"ok": True, "message": "Already published."}
        r = git("push", timeout=90)
        if r.returncode == 0:
            return {"ok": True, "message": "Published. The live site updates in about a minute."}
        err = (r.stderr or "").strip()
        if "could not read Username" in err or "Authentication failed" in err or "403" in err:
            return {"ok": False, "message": "Saved, but not published: command-line git isn't signed in to GitHub yet. "
                                            "Push in GitHub Desktop, or do the one-time setup in the README."}
        if "rejected" in err or "fetch first" in err:
            return {"ok": False, "message": "Saved, but GitHub has changes this computer doesn't. Pull in GitHub Desktop, then push."}
        return {"ok": False, "message": "Saved, but the push failed: " + err[:300]}
    except subprocess.TimeoutExpired:
        return {"ok": False, "message": "Saved, but GitHub didn't answer in time. Push in GitHub Desktop or try Publish again."}


if __name__ == "__main__":
    print(publish(sys.argv[1] if len(sys.argv) > 1 else "Update store"))
