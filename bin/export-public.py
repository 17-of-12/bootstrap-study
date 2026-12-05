#!/usr/bin/env python3
"""Build the publishable tree for the bootstrap study.

Two jobs, in this order:

  1. SCRUB the receipted evidence in place. The study's receipts were captured from a live
     production host, so they carry the operator's private domain, his account name, the
     host's real address and — the reason this is not optional — three third-party mailbox
     addresses belonging to real customers and prospects. Substitution is deterministic and
     count-preserving: it changes names, never counts, so every measurement and every
     derivation in data/measurements.json still holds.

  2. EXPORT a fresh tree at dist/public/ with a licence, a single-commit git history and the
     hygiene layer enabled, then run research-gate against it and refuse to leave a tree
     behind if the gate fails.

Usage:
    python3 bin/export-public.py              # scrub + export + verify
    python3 bin/export-public.py --no-scrub   # export only (tree already scrubbed)
    python3 bin/export-public.py --check      # verify dist/public without rebuilding

The gate is the door: a failed check deletes dist/public rather than leaving an unsafe tree
for someone to push by hand.
"""

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # docs/bootstrap-study
# outside the publication root on purpose: a copy inside it would be picked up by the
# hygiene globs and reported as a leak of the very strings it is a clean copy of
PUB = ROOT.parent.parent / "dist" / "bootstrap-study"

# ---- substitutions ---------------------------------------------------------------
# The dictionary is applied in order and its author orders it longest-and-most-specific first:
# a host name has to be replaced before the account name inside it, or the later pass cannot
# match. Deterministic, so a re-run produces the same bytes, and count-preserving: nothing in
# the dictionary adds, removes or changes a number.
#: Where the substitution rules live. NOT in this repository: a rule list names the values it
#: replaces, so a published exporter carrying one publishes the very strings it removes. That
#: mistake shipped once (2026-12-04 review) and this indirection is the fix.
RULES_PATH = Path(os.environ.get(
    "BOOTSTRAP_STUDY_DISCLOSURE",
    Path.home() / ".config" / "17of12" / "bootstrap-study-disclosure.json"))


def load_rules() -> list[tuple[str, str, str]]:
    """Read the private substitution dictionary. Refuse rather than export unscrubbed."""
    if not RULES_PATH.exists():
        raise SystemExit(
            f"REFUSING: the private substitution dictionary is not at {RULES_PATH}.\n"
            "The exporter holds no literals by design, so without it nothing can be scrubbed.\n"
            "Restore the file, or set BOOTSTRAP_STUDY_DISCLOSURE to its location.")
    doc = json.loads(RULES_PATH.read_text())
    rules = doc.get("substitutions") if isinstance(doc, dict) else None
    if not isinstance(rules, list) or not rules:
        raise SystemExit(f"REFUSING: {RULES_PATH} holds no 'substitutions' list")
    out = []
    for entry in rules:
        try:
            out.append((entry["pattern"], entry["repl"], entry.get("why", "")))
        except (KeyError, TypeError):
            raise SystemExit(f"REFUSING: malformed substitution entry in {RULES_PATH}: {entry!r}")
    return out


RULES = load_rules()

TEXT_SUFFIXES = {".md", ".json", ".jsonl", ".txt", ".tsv", ".py", ".cff", ".yml", ".yaml"}

H = ("hygiene", "data/hygiene.json")


def scrub(path: Path, report: dict) -> None:
    if path.suffix not in TEXT_SUFFIXES:
        return
    try:
        text = path.read_text()
    except UnicodeDecodeError:
        return
    out = text
    for pattern, repl, why in RULES:
        out, n = re.subn(pattern, repl, out)
        if n:
            report.setdefault(why, 0)
            report[why] += n
    if out != text:
        path.write_text(out)


def scrub_tree(report: dict) -> None:
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT)
        if rel.parts[0] in {".git"}:
            continue
        # No file is skipped here any more. The substitution dictionary lives outside this tree,
        # so this script no longer contains the values it substitutes, and the registry no longer
        # names the values it forbids. Both are ordinary targets of the hygiene layer in the gate,
        # which now scans the registry itself -- a name-based skip here was the same blind spot in
        # a different file.
        if p.suffix not in TEXT_SUFFIXES:
            continue
        scrub(p, report)
    print("scrub:")
    for why, n in sorted(report.items(), key=lambda kv: -kv[1]):
        print(f"  {n:4d}  {why}")


# NOTE: this literal IS the published README. README.md in the source tree is a different file
# that the exporter never reads, and an edit made only there does not reach the publication -- which
# is how the first version of the publication shipped a README claiming its numbers were re-derived
# on every check, months after that sentence had been corrected in the source copy. If you change
# one, change both.
PUBLIC_README = """# Bootstrapping 17 of 12 with autonomous agents

A process and code-quality study of a business web estate built by autonomous coding agents
over 70 days: six public hosts, 22 schema migrations, 81 database tables, 409 commits, and the
review machinery that kept the code from rotting while agents wrote it.

`STUDY.md` is the paper. This repository is also a
[research-gate](https://github.com/17-of-12/research-gate) publication: every load-bearing number
is registered against a receipt, each check recomputes its recorded derivation and confirms the
receipt still hashes to what was registered, and the tree is scanned for anything that should not
be published. What that does and does not establish is set out below rather than implied here.

```bash
research-gate check  .      # exit 0 = no blocking defect
research-gate report .      # per layer, with coverage
research-gate coverage .    # the items that need a human
```

Headline numbers, all receipted under `evidence/`:

| | |
|---|---|
| commits | 409, of which 111 cite the review machinery |
| nightly reviews | 73 dispatches over 38 nights, median 5.3 minutes |
| findings | 313 raised, 262 distinct, 224 never recurred |
| detection to fix | median 0 days |

## What the gate establishes, and what it does not

| capability | supported |
|---|---|
| the receipt still hashes to its recorded sha256 | yes |
| the derivation equals the stored `raw` | yes |
| `raw` was re-derived from the receipt by the gate | **no** |
| a stated sentence means what its numbers say | no -- a human reads that |

A transcription error between evidence and `raw` is invisible to the gate. Three aggregates in the
commit-attribution block are weaker still: they were counted once by a script that is not in this
tree, so they are marked **attested** rather than derived, and `bin/recount-commit-files.py` shows
why -- the published rule returns two different counts depending on whether commit bodies are
included, and neither reproduces the attested figure exactly.

Section 8 of the study is the failure catalogue. A study that reports only the wins is
marketing.

## Layout

| path | what it is |
|---|---|
| `STUDY.md` | the paper |
| `data/` | receipts, measurements, claims and the prose bindings |
| `evidence/` | the captured records the numbers derive from |
| `bin/` | the registry builder, the public exporter, and the re-count rule for the commit aggregates |
| `README.md` | this file |

## Evidence and privacy

The receipts were captured from a live production host and then scrubbed before publication:
addresses, hostnames, account names and third-party mailbox addresses were substituted by
`bin/export-public.py`, which is in this repository so the substitution is auditable rather than
asserted. Substitution is count-preserving, so no measurement changed. The `hygiene` layer in
`data/hygiene.json` fails the build if any of those patterns reappears.

`evidence/` is what the study was written against, not a live feed. If production changes
tomorrow these numbers do not move with it, which is the point of a receipt.

## Licence

Apache-2.0. See `LICENSE`.
"""

CITATION = """cff-version: 1.2.0
message: "If you use this study, cite it as below."
title: "Bootstrapping 17 of 12 with autonomous agents: a process and code-quality study"
abstract: >-
  A gated record of a business web estate built by autonomous coding agents over 70 days, and of
  the mechanical gates that held its code quality: nightly review dispatches, detector taxonomy,
  detection-to-fix latency, and the failure catalogue.
authors:
  - name: "17 of 12"
    alias: "17-of-12"
date-released: 2026-12-04
license: Apache-2.0
version: 1
type: report
"""


def export() -> None:
    if PUB.exists():
        shutil.rmtree(PUB)
    (PUB / "bin").mkdir(parents=True)
    (PUB / "data").mkdir(parents=True)

    # the paper and its supporting files
    for name in ("STUDY.md", "build-registries.py"):
        src, dst = ROOT / name, PUB / ("bin/build-registries.py" if name.endswith(".py") else name)
        dst.write_text(src.read_text())
    (PUB / "bin" / "export-public.py").write_text((ROOT / "bin" / "export-public.py").read_text())
    shutil.copytree(ROOT / "evidence", PUB / "evidence")

    # licence, readme, citation
    # The rule behind the commit-attribution aggregates. Without it in the tree those numbers are
    # assertions; with it they are a measurement whose sensitivity a reader can check.
    shutil.copy2(ROOT / "bin" / "recount-commit-files.py", PUB / "bin" / "recount-commit-files.py")
    # The correction record. This repository is a living publication: a tag marks the text a reader
    # looked at, and the changelog says what moved since.
    shutil.copy2(ROOT / "CHANGELOG.md", PUB / "CHANGELOG.md")
    shutil.copy2(ROOT / "LICENSE", PUB / "LICENSE")
    shutil.copy2(ROOT / "NOTICE", PUB / "NOTICE")
    (PUB / "README.md").write_text(PUBLIC_README)
    (PUB / "CITATION.cff").write_text(CITATION)
    shutil.copy2(ROOT / "data" / "hygiene.json", PUB / "data" / "hygiene.json")

    # rebuild the registries inside the export so the digests follow the scrubbed evidence;
    # build-registries.py also writes the hygiene registry and declares the layer
    subprocess.run([sys.executable, str(PUB / "bin" / "build-registries.py")], cwd=PUB,
                   check=True, capture_output=True)

    print(f"exported {sum(1 for p in PUB.rglob('*') if p.is_file())} files to {PUB}")


def check() -> int:
    # research-gate is located through PYTHONPATH (or an existing install), not a hard-coded
    # checkout: a published exporter that names an internal path leaks the layout it protects.
    env = dict(os.environ)
    extra = os.environ.get("RESEARCH_GATE_PATH")
    if extra:
        env["PYTHONPATH"] = extra + (":" + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    r = subprocess.run(["python3", "-m", "research_gate.cli", "check", str(PUB)],
                       capture_output=True, text=True, env=env)
    if r.returncode == 2 or (r.returncode and not r.stdout.strip()):
        print("the gate could not run (exit", r.returncode, "):")
        print((r.stderr or r.stdout).strip()[:2000])
        return r.returncode
    out = r.stdout.strip().splitlines()
    for line in out:
        if any(k in line for k in ("FAILED", "UNBOUND", "coverage")):
            print(line)
    print(f"exit {r.returncode}")
    return r.returncode


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-scrub", action="store_true")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()

    if not a.no_scrub and not a.check:
        report = {}
        scrub_tree(report)
        if not report:
            print("scrub: nothing to substitute (tree already scrubbed)")
    if not a.check:
        export()
    rc = check()
    if rc != 0:
        print(f"REFUSING: the gate failed, removing {PUB} so it cannot be pushed by hand")
        shutil.rmtree(PUB, ignore_errors=True)
    return rc


if __name__ == "__main__":
    sys.exit(main())
