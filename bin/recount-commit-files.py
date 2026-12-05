#!/usr/bin/env python3
"""Recompute the commit-attribution aggregates from `evidence/git-log.tsv`.

Why this exists: the `commit-files` block carried hardcoded counts (111 citing commits, 93 touching
tests, 58 services, 30 routes, 10 scripts) produced by a one-off script that was never shipped. A
number whose derivation lives only in someone's shell history is an assertion, not a measurement.

What it produces, and what it refuses to produce.

The attribution count needs nothing but the shipped evidence, so it is always computed, twice —
subjects alone, and subjects plus bodies:

    subjects only        110 citing commits   (published figure: 111)
    subjects and bodies  121 citing commits   (published figure: 111)

That spread is the finding, not a failure: the aggregate is rule-sensitive by about ten commits, and
the published 111 sits inside the range. Which is why those figures are marked *attested* in the
registry rather than derived.

The file-level breakdown (tests / services / routes) needs the production history, which the
publication does not carry. This script therefore checks that the checkout actually contains the
commits named in the evidence before it counts anything, and reports the breakdown as unavailable
rather than as zero when it does not. A fresh clone of this publication is a git repository with
none of the original commit objects, and the first version of this script printed confident zeroes
in exactly that situation — the same class of error as the aggregate whose derivation it exists to
replace.

Run it from the publication root:

    python3 bin/recount-commit-files.py
"""

from __future__ import annotations

import pathlib
import subprocess
import sys

#: A commit counts as review-driven when its subject or body names one of these. The exact keyword
#: set is the whole difference between the two counts above, which is why it is written down.
KEYWORDS = ("code-audit", "code-review", "nightly scan", "nightly 17of12")


def rows(root: pathlib.Path) -> list[list[str]]:
    path = root / "evidence" / "git-log.tsv"
    if not path.exists():
        sys.exit(f"recount: no {path}; this script reads the shipped evidence, not a git repo")
    return [r for r in (line.rstrip("\n").split("\t") for line in path.read_text().splitlines())
            if len(r) == 4]


def cites(text: str) -> bool:
    return any(k in text.lower() for k in KEYWORDS)


def git(*args: str) -> tuple[int, str]:
    proc = subprocess.run(["git", *args], capture_output=True, text=True)
    return proc.returncode, proc.stdout


def history_available(shas: list[str]) -> tuple[bool, int]:
    """Whether this checkout holds the commits the evidence names.

    Returns (all present, how many are). `git cat-file --batch-check` is the cheap way to ask: it
    answers for objects, so it distinguishes "not in this repository" from "touched no files",
    which a bare `git show` conflates by printing nothing on both.
    """
    if git("rev-parse", "--git-dir")[0] != 0:
        return False, 0
    out = subprocess.run(["git", "cat-file", "--batch-check"], input="\n".join(shas),
                         capture_output=True, text=True).stdout
    present = sum(1 for line in out.splitlines() if " missing" not in line and line.strip())
    return present == len(shas), present


def main() -> int:
    root = pathlib.Path.cwd()
    ev = rows(root)
    subject_only = [r for r in ev if cites(r[2])]
    with_body = [r for r in ev if cites(r[2] + " " + r[3])]
    print(f"commits in evidence            {len(ev)}")
    print(f"citing, subject keywords       {len(subject_only):>4}   (published figure: 111)")
    print(f"citing, subject and body       {len(with_body):>4}   (published figure: 111)")
    print()

    ok, present = history_available([r[0] for r in ev])
    if not ok:
        print(f"file-level breakdown           UNAVAILABLE: this checkout holds {present} of "
              f"{len(ev)} evidence commits.")
        print("  The publication carries the commit log, not the production history it describes.")
        print("  Run this in a checkout of the portal repository, or treat the file-level figures")
        print("  as attested rather than derived. Nothing is printed as zero.")
        return 0

    counts = {"tests": 0, "services": 0, "routes": 0}
    unreadable = 0
    for sha, *_ in with_body:
        code, out = git("show", "--pretty=format:", "--name-only", sha)
        if code != 0:
            unreadable += 1
            continue
        files = [f for f in out.splitlines() if f.strip()]
        counts["tests"] += any("test" in f.lower() for f in files)
        counts["services"] += any(f.startswith("portal/src/services") for f in files)
        counts["routes"] += any(f.startswith("portal/src/routes") for f in files)
    if unreadable:
        print(f"file-level breakdown           PARTIAL: {unreadable} commit(s) could not be read")
    print(f"of those, touching tests       {counts['tests']:>4}   (published figure: 93)")
    print(f"  ... portal/src/services      {counts['services']:>4}   (published figure: 58)")
    print(f"  ... portal/src/routes        {counts['routes']:>4}   (published figure: 30)")
    print("\nthe published 10-script figure is not reproduced by this rule and is not claimed")
    return 0 if not unreadable else 1


if __name__ == "__main__":
    sys.exit(main())
