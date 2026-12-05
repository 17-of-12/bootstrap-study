# Bootstrapping 17 of 12 with autonomous agents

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
