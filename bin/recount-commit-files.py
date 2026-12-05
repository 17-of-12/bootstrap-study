#!/usr/bin/env python3
"""Recompute the commit-attribution aggregates from `evidence/git-log.tsv`.

Why this exists: the `commit-files` block in the published registries carried hardcoded counts
(111 citing commits, 93 touching tests, 58 services, 30 routes, 10 scripts) produced by a one-off
script that was never shipped. A reviewer was right to object — a number whose derivation lives only
in someone's shell history is an assertion, not a measurement.

This is a rule, not the rule: the original one is not recoverable, and the count turns out to be
sensitive to it. Over the same 409 commits, matching subject-only with the keyword set below gives
110 citing commits and 92 touching tests; matching subject *and* body gives 121 and 101. The
published figures are 111 and 93 — inside that range, which is why the published numbers are marked
as attested in the registry rather than derived from a receipt. The 10-script figure is not
reproduced by either variant and is not claimed anywhere.

What this script buys is the demonstration that the aggregate is rule-sensitive by about ten commits.
That is worth more than a single reproduced number: it says how much weight the figure can bear.

Run it from the publication root:

    python3 bin/recount-commit-files.py

Reading the numbers is the point, not the exit code: the two sets are close enough to be the same
measurement and different enough that printing one as if it were the other would be wrong.
"""

from __future__ import annotations

import pathlib
import subprocess
import sys

#: A commit counts as review-driven when its subject or body names one of these. The exact keyword
#: set is the whole difference between 110 and 111, which is why it is written down rather than
#: remembered.
KEYWORDS = ("code-audit", "code-review", "nightly scan", "nightly 17of12")


def commits(root: pathlib.Path) -> list[list[str]]:
    path = root / "evidence" / "git-log.tsv"
    if not path.exists():
        sys.exit(f"recount: no {path}; this script reads the shipped evidence, not a git repo")
    rows = [line.rstrip("\n").split("\t") for line in path.read_text().splitlines()]
    return [r for r in rows if len(r) == 4]


def cited(subject: str, body: str) -> bool:
    text = f"{subject} {body}".lower()
    return any(k in text for k in KEYWORDS)


def main() -> int:
    root = pathlib.Path.cwd()
    rows = commits(root)
    driving = [r for r in rows if cited(r[2], r[3])]
    print(f"commits in evidence        {len(rows)}")
    print(f"citing the review loop     {len(driving)}   (published figure: 111)")

    # File lists are not in the shipped evidence, so the path breakdown needs a checkout. Say so
    # rather than silently printing only the numbers that need no repository.
    have_git = subprocess.run(["git", "rev-parse", "--git-dir"],
                              capture_output=True, text=True).returncode == 0
    if not have_git:
        print("\nnot a git checkout: the tests/services/routes breakdown needs one")
        return 0

    counts = {"tests": 0, "services": 0, "routes": 0}
    for sha, *_ in driving:
        out = subprocess.run(["git", "show", "--pretty=format:", "--name-only", sha],
                             capture_output=True, text=True).stdout
        files = [f for f in out.splitlines() if f.strip()]
        counts["tests"] += any("test" in f.lower() for f in files)
        counts["services"] += any(f.startswith("portal/src/services") for f in files)
        counts["routes"] += any(f.startswith("portal/src/routes") for f in files)
    print(f"of those, touching tests   {counts['tests']}   (published figure: 93)")
    print(f"  ... portal/src/services  {counts['services']}   (published figure: 58)")
    print(f"  ... portal/src/routes    {counts['routes']}   (published figure: 30)")
    print("\nthe published 10-script figure is not reproduced by this rule and is not claimed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
