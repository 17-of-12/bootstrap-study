# Changelog

This repository is a living publication, not a frozen one. A tag marks the text a reader or a
reviewer looked at; the tip keeps moving. That is the whole reason for using git here — the tag does
the freezing, per version, on demand, and does not require the document to stop changing.

Two rules, and they are the only ones:

1. **History is append-only.** No force-push, no rebuilt repository, no parentless replacement commit.
   `f293a1d` is parentless because it is the first commit of the current repository and rewriting it
   again would destroy the record of the corrections that produced it; nothing after it is replaced.
2. **A change that a reader could have relied on gets a tag and an entry here.** Wording, structure
   and new evidence land as ordinary commits. Numbers moving, a claim being withdrawn, or a
   correction to something already published get a version.

## v2.4 — 2026-12-05

The operator corrected v2.3, and v2.3 was wrong. It listed self-initiating operation as "never, so
far". The nightly review *is* self-initiating: it starts work nobody requested, inspects the code
against the written standards, files what it finds and repairs what it may. Autonomy over the
artifact was established in `2026-10`; what is missing is autonomy over anything else.

Section 10 now distinguishes four modes and, more importantly, names the boundary:
**this estate's autonomy is bounded by its sensors, not by its actuators.** It can fix, test, deploy
and restart better than it can notice. The detector set reads source code; nothing reads the running
service, the mail queue, or whether a customer can complete a booking. That is why section 8's
outage narrative opens with the operator noticing.

The closing observation is the follow-up's first task: the smallest change is not a new capability
but a runtime sensor feeding the queue the nightly review already uses. Same queue, same repair loop,
one missing detector.

## v2.3 — 2026-12-05

The operator corrected the reading of the turn series, and the correction is in the text: the fall
reflects a change in working mode — the daily operation of the site was handed over, and anything
that needed doing became at most a single chat request — not a reduced need for oversight. Both
readings produce the same curve and the store separates neither.

The section now also names the shape of the thing, which is more useful than the curve: paired
construction (the build phase), delegated operation (the estate now), and self-initiating operation
(never so far). The third mode is the one the study has no evidence for, and the absence shows up in
section 8 — the outage narrative begins with the operator noticing. A delegated estate whose
failures are still found by its owner is hands-off, not autonomous.

Two fields would turn this into a measurement: wall-clock per run and per session, and
`first_detector` on every incident. The second decides whether the third mode has been reached.

## v2.2 — 2026-12-05

Section 10 gains the one gap the reviews kept returning to: what human supervision cost. It states
the measurement that exists (operator turns in the controller's chat store, roughly `240` per week
during the build phase, roughly `90` afterwards, with commits peaking at `153` in the transition
week), states that the fall is not explainable as attention moving elsewhere inside the same record,
and states why it still does not support a claim: the decline coincides with the end of the largest
build phase, the store records no durations, and significant work happened in sessions it does not
contain.

Written as a limitation and a handoff rather than a result. The follow-up needs a wall-clock field
recorded as the work happens; a message count cannot be converted into effort afterwards. This is
the same rule as section 6.1, applied to the operator instead of the defect.

No numbers were added to the register: the figures are code-spanned because the publication cannot
derive them from shipped evidence.

## v2.1 — 2026-12-05

The published README still claimed the study's numbers were "re-derived on every check". They are
not: the gate recomputes the derivation recorded beside each number and confirms the receipt hash,
which is a weaker guarantee than re-reading the evidence. The correction had been made in `README.md`
in the source tree, which the exporter never reads — the published README is generated from a
template inside `bin/export-public.py`. Fixed where the duplication lives, and the README now carries
the capability table rather than a sentence asserting the stronger claim.

No numbers changed.

## v2 — 2026-12-05

The first revision that survives review, and the one that closes the original disclosure.

- **Hygiene.** The registry-as-disclosure hole is closed at the mechanism, not just at the
  configuration: research-gate scans the registry it used to skip, blocks a release when a privacy
  scan did not run (`UNAVAILABLE` is stamped strict per result while `Status.blocks_release` keeps its
  global meaning), fails a private rule file that loads no usable rule, and accounts for every file
  in the tree. No diagnostic prints source text.
- **Non-recurrence.** Sections 1, 6.1 and 10 no longer present "the finding did not come back" as
  evidence of repair. It is reported as what it is, with the four reasons a repair and a silence look
  alike.
- **Provenance.** The three commit-attribution aggregates are marked *attested* rather than derived,
  and `bin/recount-commit-files.py` publishes the rule. It does not reproduce them: 110 or 121
  review-associated commits depending on whether message bodies are counted, and 92 or 101 touching
  tests, against a published 111 and 93. The ten-script figure is withdrawn — the rule reproduces it
  under no variant.
- **Section 8.1.** The publication incident, recorded as its own failure class: the sanitizer that
  published its own redaction dictionary, the force-push that left the commit readable by SHA, the
  repository deletion, and the inference from a `204` that the token held only `contents: write` when
  it held `administration: write` on every repository in the organisation. Every technical step
  worked. The failure was the agent's model of its own authority.

`f293a1d` is the first commit of this repository. The version before it was deleted and recreated
because its only commit carried customer mailbox addresses; the record of that decision is in
`STUDY.md` §8.1 and in `fleet-filter/gh.md` §2a–§2d.

## How to read this repository over time

`git tag` lists the reviewed snapshots. `git log --oneline` is the correction record, and it is
intended to be read: the paper's own argument is that the interesting artefact is the process that
produced the code, and the same is true of the paper.
