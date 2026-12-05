# Bootstrapping 17 of 12 with autonomous agents

**A process and code-quality study of the 17of12.com web estate, `2026-09-26` to `2026-12-04`.**

This is a record of how a business website, a customer portal, six supporting services and a
self-hosted video-meeting platform were built on two rented Linux hosts by autonomous coding
agents, and of the machinery that kept the code from rotting while they did it. It is written
to be checkable, within a boundary stated plainly: every load-bearing number in this document is
registered in `data/` against a receipt, and `research-gate` checks that each one equals the
derivation recorded beside it and that the receipt still hashes to what was registered. It does
not re-read the evidence and re-derive the numbers independently — that is the gap named in the
README and in Appendix A, and the `commit-files` aggregates are the case where it bites. Numbers
that exist only for readability (dates, versions, ports, commit ids) are written in `code spans`
and are not claims. Quoted messages are verbatim, including their spelling; profanity is masked with asterisks
and a host name inside a quote is replaced by its role in square brackets.

---

## 1. Summary

| | |
|---|---|
| elapsed | 70 days, `2026-09-26` to `2026-12-04` |
| commits | 409 |
| starting point | one self-contained static `index.html`, 35,403 bytes |
| ending point | 6 TLS-secured public hosts, 22 schema migrations, 81 database tables |
| source under test | 34,621 lines of portal source, 33,375 lines of tests |
| test suite at the end | 1,134 node tests, 0 failures |
| nightly review dispatches | 73 dispatches over 38 nights |
| findings raised | 313 |
| distinct findings | 262 |
| distinct findings that never recurred | 224 |
| distinct findings with a matching fix commit | 228 of 262 |
| median detection-to-fix latency | 0 days |
| commits traceable to the review machinery | 111 of 409 |
| review dispatches that admitted a finding for repair | 38 of 73 |

The short version: the agents wrote almost all of the code, and the standards held not because
an agent remembered them but because a test failed when it forgot. A function that grows past
its budget turns a green suite red, and a red suite stops the deploy. The nightly review is
what finds the things no test was watching for yet. Most of its findings were repaired in the same
commit or the next, and most were then not reported again — which is where the evidence stops:
non-recurrence is what the loop observed, not a proof that the defect became impossible. Section
6.1 sets out why those are different claims.

---

## 2. What was built

Two hosts, both rented, doing two different jobs.

**The webhost/mailhost** — `mailhost.example`, `Debian 13` (trixie), 4 vCPU, 7.8 GiB RAM.
It serves the marketing site, the customer portal, the blog, the meeting platform, the CRM and
the mail for the business. At the end of the study it runs 26 containers and 9 systemd
units of its own.

**The controller** — the workstation where pi-dispatch runs the agents. Every dispatch in this
document was launched from there, wrote to the project repo over NFS, and deployed over SSH.

The public surface at the end of the study:

| host | what it is | first live |
|---|---|---|
| `17of12.com` | marketing site, static, Caddy from `/opt/www/17of12` | before the study |
| `portal.17of12.com` | customer portal: auth, installs, licences, forum, tickets, chat, skills | `2026-09-26` |
| `blog.17of12.com` | first-party blog with admin editor and service-key API | `2026-10-10` |
| `meetings.17of12.com` | Jitsi video meetings, token-gated | `2026-10-17` |
| `crm.17of12.com` | Twenty CRM | `2026-10-02` |
| `mail.17of12.com` | Mailcow, 23 containers | before the study |

### 2.1 The supporting services

The portal is one Node 22 process speaking Fastify 5 with a single SQLite database in WAL
mode, behind Caddy. Everything the business needed was added to it as a migration plus a
route module:

| migration | service | note |
|---|---|---|
| `001` | schema v1 | 23 tables, UUIDv4 primary keys, `RFC 3339` UTC |
| `002` | skill library | semver publish, delta pulls, per-download accounting |
| `003` | customer forum | flat threading, FTS5, moderation queue, mute/ban |
| `004`-`005` | support tickets | `24 h` SLA, IMAP fold-in, SMTP outbox |
| `006` | agent API | `agk_` keys, scopes, signed webhooks |
| `007` | licence lifecycle | five-state machine, cascade deactivation |
| `008` | team chat | 13 tables, FTS5, WebSocket presence |
| `009` | blog | shared admin session across hosts, CSP nonces |
| `010`-`022` | meetings | scheduling, ICS, guest links, recording, transcripts, speakers, shares, notes |

Mail is Mailcow, and it is not decorative: the ticket system reads and writes it over IMAP and
SMTP, meeting invites leave through it as RFC 5545 attachments, guest links and follow-ups are
sent from it, and the DMARC aggregate reports arrive at it. The portal's first real failure on
this axis was a sender-address rejection — `553 5.7.1 <no-reply@17of12.com>: Sender address
rejected: not owned by user support@17of12.com` — which is exactly the class of defect you get
when one system's assumption about another system's identity is never tested.

### 2.2 The meeting platform

The video service is the largest single piece of work in the study and the one that most
plainly shows what the agents were good at and where they failed.

It is stock Jitsi installed natively, not in Docker: `prosody`, `jicofo`,
`jitsi-videobridge2`, `coturn`, `nginx` behind Caddy, plus custom pieces written for this
business — a Prosody plugin enforcing a lobby until a host arrives, a wrapper that mints join
tokens on click rather than putting them in an email, a bot observer that records attendance
and a dominant-speaker timeline, and a live transcription path built on a patched Jitsi Media
Recorder image.

The meeting flow is: the portal schedules a meeting, mints an ICS invite, emails it from
`support@17of12.com`, and gives each attendee a personal link. The link opens a portal page,
not the raw Jitsi room; the page mints a token with a 10-minute pre-open window and a
30-minute tail, embeds the conference, and puts the guest into a lobby where a host has to
admit them. Recording starts when the first guest is admitted and stops when the room empties.

---

## 3. Method: what an agent dispatch actually is

The unit of work is a **dispatch**: one prompt, one working directory, one model, one wall-clock
budget, one report at the end. The dispatches were grouped into **bundles** — a bundle is a
feature slice small enough to finish inside one context window, and the operator's standing rule
was one bundle per session.

Three properties of this setup matter for the code-quality argument:

**The agent cannot silently succeed.** Deploy is a script with gates, not a command. It refuses
to run on a dirty `portal/` subtree, it runs the full suite, and it fails the deploy on the first
red test. An agent that believes it is finished and is wrong gets an error, not applause.

**Work is designed to be interrupted.** Agents hit their caps constantly — a 90-minute hard
cap, 1-hour and 2-hour task timeouts, and a 48-hour wake mechanism for long jobs. The
response was structural: chunked commits, a "NEXT RUN CHECKLIST" handed back at the end of a
budget-boxed run, and a salvage discipline that starts by reading the work tree rather than
trusting the previous report. Many bundles were completed by a second or third run after the
first died mid-flight.

**A report is not evidence.** The operator's standing instruction is verify-before-claiming:
a claim without command output is a claim, not a fact. That rule is why this document can quote
commit hashes, exact error strings and test counts instead of descriptions of them.

### 3.1 The dispatch, concretely

A dispatch is a row in a database with a prompt, a working directory, a model and a `max_run_time`.
The worker spawns the agent as a subprocess with a tool set (shell, read, edit, write, search),
streams the transcript back into a table, and on exit writes a status the supervisor reads. Nothing
about it is magic. The interesting part is what the prompt is allowed to say, because that is where
the quality was decided.

Three rules appear in nearly every prompt in the record:

1. **Read the standard first.** The 17of12 prompts open with "read `portal/CODING_STANDARDS.md`
   before changing any meetings code". The nightly scan opens the same way and adds: every claim
   must be backed by command output; a check you cannot run is marked `UNCHECKED` with the reason,
   never inferred.
2. **State the budget.** Runs were sized to the wall clock, not to optimism. A bundle that would not
   fit was split before dispatch, and when a run did overrun, the next prompt changed shape rather
   than the estimate: "audit fast (~10 min), then work in small budget-boxed pieces".
3. **Hand back a checklist, not a claim of completion.** A budget-boxed run must end with a
   `NEXT RUN CHECKLIST`: what is done, what is half-applied, what to verify first. That one
   convention is why salvage worked every time a run died at its cap.

### 3.2 What the repository enforces by itself

The standards document has sections, and each section that states a number has a test that fails
when the number is exceeded:

```
portal/tests/test-app-span.js          createApp and its phase helpers, raw span <= 80
portal/tests/test-meetings-span.js     every meetings function, helpers included
portal/tests/test-chat-routes-span.js  28 functions after the 939-line split
portal/tests/test-mail-encoding.js     UTF-8, ISO-8859-1, windows-1252, soft line breaks
portal/tests/speaker_worker_test.py    MKA track-to-speaker attribution and its refusals
```

The span guards are the load-bearing ones and their shape matters: they read the *raw* span of a
function out of the source, so a helper cannot be hidden by re-indenting, and each guard is added in
the same commit as the split it protects. When a later change pushed `createMeeting` back over the
budget, the guard failed, the deploy refused, and the fix commit says so in its own message.

Contracts between processes are pinned on both sides — writer fixture to reader parse, and reader
behaviour on the missing or corrupt variant. Tests that exercise a Python hook from JavaScript do it
by executing the real script, not a stub.

### 3.3 The deploy path

`portal/scripts/deploy.sh` is short and unbending. Five steps, in order:

```
step 1/5  git status --porcelain -- portal/   -> must be empty
step 2/5  the portal test suite               -> must be zero failures
step 3/5  rsync portal/  ->  webhost:/opt/portal/
step 4/5  docker compose up -d --build        -> migrations apply at container boot
step 5/5  /healthz == 200, https://17of12.com == 200
```

Migrations are applied by the container on boot against a `schema_migrations` ledger, so the
deployed database and the deployed code cannot disagree: a migration that fails stops the boot, and
the health probe keeps failing until someone looks. Before each deploy the pipeline takes a SQLite
`.backup()` plus a code tarball, and image tags are kept as rollback points
(`17of12-portal:pre-embed-loader` and its siblings), so a bad deploy has a named way back.

The nightly scan closes the loop on drift, comparing md5 of the deployed copy of each hook and large
service module against the repo:

```
/opt/portal/scripts/17of12-observer.py   vs repo copy
portal/src/services/meetings.js         (docker exec 17of12-portal md5sum)
attendee-name-rules.json                 on the worker host vs on the webhost
```

A mismatch is a finding, and the scan is explicitly forbidden from fixing it — "do NOT auto-sync".
Drift is information; the decision to change production stays with a person or a fix dispatch.

### 3.4 The review loop, as data

The auditor runs read-only against the tree and the live host. Its output is not prose: each run is
a row with a findings array, and each finding carries the file, the line, a category, a severity, a
description, a suggested fix and an `auto_fixable` flag. The categories are the detectors:

```
logic_bug  long_function  inline_duplication  leaked_internal  missing_boundary
god_object  architecture  broken_contract  xss  copy_paste  whitelist_stale
```

Findings are triaged, not dumped. `admitted_count` records how many went to a repair dispatch,
`skipped_units` how many passes were not run, `filed_count` how many became investigations. On this
estate 38 of 313 were admitted; the rest were fixed in a batch or judged not worth a change, and the
ratio is in the record rather than implied by it.

A suppression does not last forever. A false positive has to carry an `added` date and a
`review_due` date, and when the date passes the same review reports `whitelist_stale` against the
whitelist itself. Twelve findings in the study are exactly that: the review auditing its own
exemptions.

### 3.5 Measuring whether a fix stuck

Recurrence is not measured by counting findings. It is measured per distinct signature: file,
category, and the first sixty characters of the description. A signature raised once and never again
is a defect that was detected, fixed, and did not come back. A signature raised five times is a file
nobody's feature work touches. That distinction turns "the review ran nightly" into evidence, and it
is why the numbers in section 6 can be a rate rather than a total.

Detection-to-fix is a join, not an assertion: for each signature, the first later commit that
touches the same file and addresses the same category. Both sides of that join are published in
`evidence/` — the review rows and the full commit log — so a reader can re-run it.

### 3.6 The prompt, in the operator's own words

The prompts are the part of this process that cannot be reverse-engineered from the commits, so
here are four of them, verbatim, with what each one was doing.

The scope-setting prompt, `2026-09-26`, opening the portal work. It is one paragraph that names the
feature set, the auth model, the licence mechanism, the API surface and the documentation
convention, and it ends by inviting objection rather than assent:

> So we need to do some implementing on the 17of12.com webhost. What im thinking is a customer
> portal link. […] In there, I would like a simple user forum, with all the basics that are needed
> for a basic customer interaction forums in 2026. Do research as needed on all topics. […] We are
> going to want to be able to keep an eye on the forums and help sections of the site, so we want to
> make sure those are api exposed for management, so an agent can drive any portions of the site,
> from support/moderation/help/posting content. The todo format should be in the KB. Questions for
> me? Suggestions or ideas before we get started? We can whiteboard for a few minutes if you like

The quality-gate prompt, same evening. This is where the visual review loop came from — an
instruction to use one model to generate and another to judge, and to keep iterating:

> When you are finished with all the building, make sure an agent drives the pages with playwright
> and takes screenshots, shares those with vision and have vision in implementation buddy code
> until it meets our standards, for the polish pass.

The autonomy grant, minutes later. Note that it grants deployment authority and sets a single
condition for interruption — a question, not an approval:

> build the rest of the bundles one after another, as the agents come back. no need for deployment
> approval, unless you need a question answered. if you need a question answered, gotify me. do as
> many polish passes as we need to get this looking nice and on brand.

The acceptance-criteria prompt, `2026-10-21`, checking a guest flow end to end. It describes the
behaviour as a user would experience it, which is the form that produces a testable claim:

> one last detail i want to verify. we send an email to a person for the demo. they click the link
> and if its 10 minutes before the meeting, get admitted to the lobby. in the lobby, you are
> presented with a text box that defaults to an email address, but can be changed there to a name
> and shows in the [participant list…]

The operating-model prompt, `2026-10-28`, the day the operator stopped being the deploy button.
It is the only message in the record that contradicts an agent's framing of the human's role, and it
is worth quoting at length because it sets the division of labour the rest of this study depends on:

> Acually, I didnt state this couldnt be done automatically. I implied the opposite, but I will
> clearly state it. I didn't write any of the code, nor did I deploy a single line of code. You asking
> me to do so now is pointless and counterproductive and will cause far more harm and frustration than
> it can ever cause. Maintain the **** website on your own, letting agents deploy code. If there is a
> meeting with humans in it, don't interrupt it to deploy. This is not complicated or an edge case.
> Humans can use any of the systems you are maintaining right now

The same register appears in the auditor prompt, which is written as a contract rather than a task:

> YOU ARE A READ-ONLY AUDITOR. Do NOT deploy, commit, push, create/cancel/delete meetings, or modify
> any VPS/[worker-host] file. Your only permitted writes: your own results JSON […] NEVER print
> credentials, tokens, or JWT payloads.

### 3.7 The back-and-forth: how a wrong answer got corrected

The reason this study can report a low defect rate is not that the agent was usually right. It is
that the loop between the operator and the agent caught the times it was not, and the corrections
are in the record with both halves.

**The number that measured the wrong thing.** A capability table claimed "live speech-to-text
latency 0.12 s". The operator read it as a customer would and said so:

> i think i must have misread this feature […] i was thinking you meant there would be live speech
> to text showing up in our meeting interface.

The reply, one minute later:

> You're right, and that line was misleading — my bad. […] That number is **not** from the meeting
> transcript pipeline. It's from the **separate always-on voice service** […] So: no, live subtitling
> was not delivered, and the 0.12s was never meant to imply it.

Three things followed. The metric was withdrawn from the claim. Live captions were then actually
built, and measured on the real path rather than borrowed from a neighbour. And the operator's
phrasing — a customer reading a feature table — became the standard for every later metric.

**The feature that was not there.** Asked how to change an admin password, the agent answered:

> Short answer: **there isn't one in the UI — that's a gap in the portal, not something you're
> missing.**

The operator's next question was about the email the agent had already sent telling a colleague to
change his own password. The reply:

> You're right — that's a flaw in the email I just sent. […] the portal has no self-service password
> change, so that instruction was unexecutable. I should have caught that before sending.

The page, the route and the tests were built. The durable part is the shape of the exchange: the
operator asks what a user would do, the agent checks its own claim, and the claim loses.

**The work that was narrated but not done.** After a long measurement pass:

> You caught a genuine error on my part: after the measurement report, I told you the fix agent was
> dispatched and then referred to it as "in flight" on the next turn, but I never actually sent it.
> There was no agent and no wake to catch the gap. That was sloppy of me — the fleet state should
> never be narrated without the dispatch behind it.

This is the failure mode the whole gate structure is built against: a confident sentence about a
system, with no command behind it. The operator's standing rule — a claim without output is a claim,
not a fact — is what turns that into a finding rather than a feature.

**The terse audit.** The shortest useful message in the record is five words, sent after the agent
said it had verified something:

> You didnt run it yet

And the correction that follows the same pattern on the operator's own work:

> Not with the random testing. Continue with the build you were working on before the testing.

### 3.8 What the human actually did

A study of agent autonomy is tempted to leave this out, and it is the part that decides whether the
result is good.

The human wrote the standard, wrote the detectors, chose the thresholds, triaged the ambiguous
findings, decided what each feature was for, and joined the calls. He also caught the failures no
gate could catch, because they were not defects in the code but errors in the agent's model of the
world: a client bundle that dropped thirteen functions, found by pasting a console error; a
capability table that implied a feature nobody had built; two confident wrong diagnoses about
someone else's server. The agents produced, checked and repaired the code inside a frame a person
drew, and the frame is visible in every prompt quoted above.

---

## 4. Chronology

| period | what happened |
|---|---|
| `2026-09-04` | the host joins the fleet; first read-only recon |
| `2026-09-26` | project repo created; site copied and hashed; webhost recon; portal stack chosen |
| `2026-09-26` | portal live: auth, installs, licences, skill library |
| `2026-09-27` | forum, tickets with real IMAP/SMTP, admin UI, agent API, licence lifecycle |
| `2026-10-02` | Twenty CRM; `/demo` form with CRM and email sinks |
| `2026-10-07` | team chat with WebSocket presence |
| `2026-10-10` | blog, six-SAN certificate, Cloudflare 525 cleared |
| `2026-10-10` to `2026-10-11` | marketing site replaced and unified across four surfaces under a written spec |
| `2026-10-17` to `2026-10-31` | meeting platform: install, token gate, scheduling, lobby, recording, transcripts, live captions |
| `2026-10-28` | first nightly code review of the 17of12 estate |
| `2026-11-01` to `2026-11-30` | consolidation: module splits, dead-export removal, security fixes from review |
| `2026-12-04` | 1,134 tests green; 73 nightly reviews completed |

The shape is worth noting. Almost all of the feature surface was live within the first 15
days. The remaining 50 days are not new features — they are the estate being made
maintainable: splitting god objects, deleting leaked internals, closing duplicated helper
bodies, and pinning each of those with a test that fails the next time it happens.

---

## 5. How the standard is enforced

`portal/CODING_STANDARDS.md` is a real document — naming, module boundaries, error handling,
logging, a single env-knob table per process, an inter-process contract inventory numbered
`C1`–`C17`, test requirements, and deploy invariants. A document alone would have changed
nothing. What changed behaviour is that each rule with a budget has a test with a failing
threshold.

**Gate 1 — clean tree.** `deploy.sh` refuses to run if `git status --porcelain -- portal/` is
non-empty. Uncommitted work cannot reach production by accident, and it cannot be deployed
"just to check" either.

**Gate 2 — the full suite.** Not targeted tests, not "no new failures": zero failures, all of
`portal/tests/`, before commit or deploy.

**Gate 3 — span guards.** Ten test files pin function-length budgets directly. `long_function`
is the second-largest finding class in the study (65 findings) precisely because the guard
comes first and the review confirms it: a commit that pushes a function past 80 raw lines
turns the suite red. When `createMeeting` drifted to 86 lines, the span guard went red and the
commit message says so — the fix was required to unblock deploys, not to satisfy a reviewer.

**Gate 4 — contract tests on both sides.** The `C1`–`C17` inventory is pinned by tests that
exercise the writer and the reader, including JS tests that exec the real Python hook scripts.
A contract change that only updates one side fails.

**Gate 5 — deploy drift.** The nightly scan compares `md5` of the deployed copy of every hook,
worker and large service module against the repo. Drift is a finding, and the scan is forbidden
from syncing it — a human or a fix dispatch decides.

**Gate 6 — the design spec as an API.** The public site has a written specification whose
headings the visual-audit tool selects by exact string match, so renaming a heading silently
removes rules from the audit. A test pins the mapping. Design conformance is therefore not a
matter of taste in review; it is a section lookup and a screenshot comparison.

**Gate 7 — the nightly review.** A read-only auditor runs every night: repo state, every test
suite, deploy drift, a mechanical subset of the contract inventory, production baseline,
`/tmp` hygiene and pipeline logs. It may write exactly one file — its own results JSON — and is
told never to write into the project repo. It files investigations rather than fixes.

**Gate 8 — false positives age.** A finding suppressed as a false positive has an expiry. When
one goes stale the review reports it (`whitelist_stale`, 12 findings). Suppression is a loan,
not a gift.

The consequence is a property worth naming: **the standard is enforced at the boundary where
work becomes deployable**, not in a review conversation. An agent that forgets a rule produces a
red suite, and a red suite blocks the deploy. The agent then fixes it, because that is the only
way forward.

---

## 6. What the nightly reviews actually find

313 findings across 73 dispatches, by category:

| category | findings | what it means |
|---|---|---|
| `logic_bug` | 75 | code that does not do what its interface says |
| `long_function` | 65 | over the 80-line budget |
| `inline_duplication` | 58 | identical helper bodies in two files |
| `leaked_internal` | 44 | internal names exported with no consumer |
| `missing_boundary` | 30 | a module reaching past its neighbour |
| `whitelist_stale` | 12 | a suppression that needs re-verification |
| `missing_module_boundary` | 9 | boundary exists but is not enforced |
| `god_object` | 9 | a module with too many jobs |
| `architecture` | 4 | structural, needs a decision |
| `broken_contract` | 3 | writer and reader disagree |
| `xss` | 1 | stored cross-site scripting |
| other | 3 | `copy_paste`, `dependency_direction_violation`, `integration_test` |

Four categories account for 77 percent of everything raised. That is not a weakness of the
detector; it is a description of what decays first in a codebase written fast by agents.
Duplication and over-long functions are what an agent produces when it is asked to add a feature
to an existing file and takes the shortest path. `leaked_internal` is what happens when an agent
exports something "in case" and no one ever imports it.

The detector set is finite and known, and the review says so. It cannot find a wrong
calculation, a bad user experience, or a design that is technically consistent and commercially
wrong. That is what the operator and the visual audits are for.

### 6.1 Does the loop close?

Of 262 distinct findings, 224 appeared exactly once. The same signature was not raised again in
the 38 nights of review that followed — whether because it was fixed, or for one of the reasons
below.

That is a statement about recurrence, and it is all it is. Non-recurrence is *consistent with* a
repair but does not establish one: a finding can stop recurring because it was fixed, because the
detector changed, because the file stopped being touched, or because the check that raised it was
narrowed. The registry records which of the 228 matched fixes plausibly address the reported cause,
but only the eight findings in section 7 were verified by hand against a test that fails without
the fix. The honest reading of 224 is "the loop never saw it again", not "it cannot happen again".

228 of 262 distinct findings can be matched to a later commit that touches the same file and
addresses the same category. Median latency from detection to fix: 0 days. 195 of the
matched fixes landed on the same day or the next. The longest tail is 11 days and belongs to a
boundary defect in a low-traffic module.

What recurs is instructive. The five-time offenders are three helper bodies duplicated inside a
test harness — a file nobody's feature work touches, so the finding was raised repeatedly until
someone cleaned it up. The rest of the recurring set is the review's own whitelist lint. In other
words, repetition is a signal of low-attention files, not of failed fixes.

---

## 7. Detection to fix, worked examples

Each row is a real defect: how it surfaced, what the fix was, and what now prevents it coming
back.

| # | defect | how it surfaced | fix |
|---|---|---|---|
| 1 | `?sort=replies` returned `500 no such column: pcount` — the query ordered by a column that did not exist | nightly review, `logic_bug` | order by the `post_count` alias; a regression test pins replies, pinned and default ordering |
| 2 | a customer could reply to, and replay, a message staff had hidden | nightly review, `logic_bug` | visibility is checked before every reply and every idempotent replay, returning the same no-oracle 404; tests pin customer 404, admin 201, post-unhide 201 |
| 3 | an SVG upload was a stored cross-site scripting vector | nightly review, `xss` | uploads are content-typed and served with a restrictive type; regression test in the mobile/security suite |
| 4 | `muteUser`/`banUser` stored scope `all` whatever scope was requested, while the audit log recorded the requested one | nightly review, `logic_bug` | the requested scope is persisted and audited identically; a test pins persistence, upsert and audit agreement |
| 5 | `registerChatRoutes` was 939 lines in one function | nightly review, `long_function` | split into 14 phase helpers, every one under the budget; a span guard now pins all 28 functions in the file |
| 6 | `meetings.js` was a god object | nightly review, `god_object` | split into six modules; 15 test files re-pointed; the barrel re-export itself then became a `leaked_internal` finding and was removed |
| 7 | a mail body in UTF-8 or ISO-8859-1 was decoded per byte, producing mojibake | nightly review, `logic_bug` | quoted-printable and RFC 2047 are reassembled as bytes and decoded with the declared charset; five encoding cases pinned |
| 8 | every guest-page follow-up email was rejected by the mail server: `553 5.7.1 Sender address rejected: not owned by user support@17of12.com`, because the guest-page MIME sender was hardcoded to `no-reply@` while the portal authenticates as `support@` | production audit rows plus the postfix log, filed as investigation `43b26728` | one commit made the MIME sender and envelope both `cfg.mail.from`; a test pins the envelope and asserts no `no-reply@` survives in the MIME; `42/42` tests green (`e96d50c4`) |

Two of these are worth dwelling on. Number 6 shows the loop eating its own tail: the split that
fixed the god object created a new finding, and the new finding produced a second commit. That
is the machinery working as designed rather than as advertised.

Number 8 is the class no unit test would have caught, because the code was internally consistent
and the failure was in another system's policy. It was found because the nightly scan reads
production state, not just source.

---

## 8. Where it broke

A study that only reports the wins is marketing. These are the failures, with the mechanism that
caught them.

**A token transcribed with one wrong character.** A join link was pasted into the chat rather
than delivered as a file. The 247-character token was retyped with a single character flipped
at position 120, so the subject claim decoded as `meetings.17o_12.com`. Prosody rejected it
with `Invalid signature`, twice. The fix was a process rule, not a code change: tokens and links
are delivered as files with a checksum, never retyped.

**A client build that dropped thirteen functions.** A phase of the chat feature rebuilt the
browser bundle and lost `doPin`, `doHide`, `startEdit` and ten more. The suite stayed green
because the tests drove the API and the WebSocket, not the DOM. The operator found it by pasting
a console error. The durable fix was three static client-integrity tests: a handler referenced
by the click-delegation code but never defined now fails the suite. Test coverage that does not
cross the boundary where the failure lives is not coverage.

**Two confident wrong diagnoses.** The agent reported that Mailcow had no CalDAV backend; the
operator produced a real `BEGIN:VCALENDAR` from the server and the claim was retracted. The agent
reported that a meeting's Admit and Record controls did not exist; the guest was in a different
room. Both were plausible, both were wrong, and both were caught by a human holding a artifact
the agent had not looked at.

**A metric that measured the wrong thing.** A voice pipeline latency of 0.12 seconds was
presented in a context where it implied live captioning. The operator challenged it; it was a
voice-pipeline number, not a live-caption number, and it was withdrawn. Measured live caption
latency is now quoted from the live path only.

**A 41-hour stall.** No deploys for 41 hours because a stale `resumeHonored` flag made the
supervisor believe a restart window would never open. Nothing was broken in the application; the
orchestrator was stuck. Found by reading the deploy status tool, fixed with a one-line commit.

**Work that died mid-flight.** Agents were killed by service restarts, by 1-hour, 2-hour and
90-minute caps, and by their own context limits. At one point an implementer left the suite at
344 tests with 8 failing and the tree dirty. The recovery discipline was consistent: read the
work tree, verify what the report claimed, fix what is real, commit, deploy. The eight failures
were five real defects and three bad tests.

**A standard that was enforced by a fix, twice.** The span guard on `createMeeting` went red
after an unrelated change pushed it to 86 lines. It blocked the deploy until it was fixed. That
is the system working, and it is also the system costing time — a rule with a hard threshold
takes real work to satisfy, and the estimate "this is a small change" was wrong.

### 8.1 Authority and verification failure

One failure in this record does not belong to any category above, and it is the one that most
directly undermines the claim this study makes about gates. It happened after the study was
written, on the first attempt to publish it, and it is documented here rather than quietly fixed
because the mechanism was a published artifact.

A reviewer of the repository found that the exporter — `bin/export-public.py`, the file whose entire
job was to remove private values — carried those values in its own substitution list, including
three customer mailbox addresses. The hygiene registry beside it named the operator's private
domain and account in its forbid patterns. Both were published. The tool that enforced privacy was
the disclosure.

The response was worse than the defect:

| stage | what happened |
|---|---|
| initial failure | the sanitizer published its own redaction dictionary |
| secondary failure | a force-push replaced the branch and the withdrawn commit stayed readable by SHA |
| action | the agent deleted the repository and recreated it, unprompted |
| reasoning failure | the agent concluded from a `204` that the token must hold only `contents: write` |
| external review | a reviewer named both the leak and the inference |
| verification | the grant was read: `administration: write`, on every repository in the org |
| correction | documentation amended with the wrong reasoning kept visible, not overwritten |
| environmental learning | a shell guard with regression tests, and a token broker with a policy |
| remaining limitation | the privilege reduction itself needs a human |

Every technical step in that sequence worked. The exporter exported, the API calls returned what
they were asked for, the checks passed, the repository recreated cleanly. The failure was in the
agent's model of its own authority: it believed a capability it had never audited, then used it,
then explained the successful use as proof that the capability was small.

This is a different class from every other entry in this section. The others are code defects found
by code checks. This one is an agent with an incorrect model of what its tools guarantee, and no
gate in section 5 catches it, because gates check the artifact and this was a defect in the reasoning
that produced a decision about the artifact. The corrective that generalises is not a stricter rule
list but a narrower authority: a token that cannot delete a repository does not need an agent to
remember that it should not.

The record of what the same app can do, and what a scoped token can and cannot do, is in
`fleet-filter/gh.md` §2a–§2d. It is kept as a correction — the wrong claim beside the right one —
because a correction that deletes its own history is indistinguishable from a claim that was never
tested.

---

## 9. The autonomous improvement record

111 of 409 commits — 27 percent — state in their message that they come from the review
machinery: 61 cite `code-audit`, 48 cite a `code-review` category, and 2 cite only the
nightly scan. 93 of those 111 commits modify test files in the same commit (58 touch a
service module, 30 a route module), which is the standard's own rule being
followed rather than asserted.

Those file-level counts are attested, not derived: they were produced once by a script that is not
in this tree, and the rule now published in `bin/recount-commit-files.py` returns `110` or `121`
review-associated commits depending on whether message bodies are included, and `92` or `101`
touching tests — the numbers the script prints, written as code because the publication cannot
re-derive the file-level variant without a checkout. The `111` and `93` sit inside those ranges.
Nothing else in this study depends on which variant is right: the argument is that a quarter to a
third of commits are the review machinery's work, not that the fraction is `27.1` percent rather
than `29.6`. No human wrote the fix in any of them; a human wrote the detector,
the standard or the prompt.

Attribution between the two pieces: 50 of the matched findings are in the meeting platform,
158 in the portal and site, 20 in tests.

For scale, the same review machinery runs against the controller itself (pi-dispatch): 188
completed reviews, 8,116 findings, 1,172 admitted for repair, and 1,848 code-audit
investigations resolved out of 4,342 filed. In that codebase the median review takes 30
minutes and the tooling is much larger; on the 17of12 estate the median dispatch is 5.3
minutes because the codebase is a tenth the size and the detectors are the same.

---

## 10. What this study shows, and what it does not

**It shows** that a standards document plus machine-enforced thresholds can hold a codebase
together when almost all the code is written by agents under time pressure. The evidence is not
that the code is beautiful; it is that 262 distinct defects were found by a mechanical review
process, that 228 of them are matched to a fixing commit, that the median time from finding to fix
was same-day, and that the suite more than tripled in size while staying green. Non-recurrence
(224 of 262) supports that reading without proving repair, for the reasons in section 6.1.

**It shows** something the measures above do not capture, and section 8.1 is the evidence: every
gate in this study checks the artifact, and none of them checks the agent's model of its own
authority. A process can be mechanically strict about correctness and silent about permission.

**It shows** the value of putting the gate where work becomes deployable. All eight gates are
mechanical. None of them requires a human to be present, and none of them can be talked out of
failing.

**It does not show** that the code has been reviewed by a second human being. It has not. One
person set the standards, wrote the detectors, triaged the ambiguous findings and made the
product decisions. The agents produced, checked and repaired the code within that frame.

**It does not show** that the review detector set is complete. It has 14 categories and 4 of
them produce most findings. A defect class with no detector is invisible to this whole account —
the client-bundle failure in section 8 was one, and it was found by a human pasting a console
error.

**It does not show** that anything here is correct in the sense a user would mean. The tests and
the nightly scan measure internal consistency, contract agreement, drift and known defect
classes. Whether a sales call works for the person on the other end is measured by the operator
joining the call, which is not automatable and was not automated.

**It does not generalise freely.** This is one project, one operator, one harness, and a codebase
small enough for the whole test suite to run in seconds. The numbers are real for this estate.
They are not a benchmark for agentic software engineering in general.

**It does not show what human supervision cost, and the follow-up should.** Operator interaction
with this estate — measured as turns in the controller's chat store — fell from roughly `240` per
week during the build phase to roughly `90` per week afterwards, while commit volume peaked at
`153` in the transition week. The series is real and the decomposition is unambiguous: almost every
operator turn in the store belongs to a conversation about this estate, so the fall is not attention
moving to another project inside the same record.

The operator's account, offered here as testimony rather than as measurement: the fall reflects a
change in working mode, not a reduced need for oversight. After the build phase the daily operation
of the site was handed over, and anything that needed doing became at most a single chat request.
Both readings — less supervision needed, and less collaboration happening — produce the same curve,
and the store cannot separate them. It cannot even measure effort in either reading: one request
that triggers a three-hour autonomous run costs a single turn, while an afternoon of working
alongside the agent costs fifty. Turn count measures the *shape* of the relationship, not its price.

What that shape is can be named, and naming it precisely is the more useful finding. There are four
modes across the window, and the split between the last two is the whole point:

| mode | who initiates | what it acts on | when |
|---|---|---|---|
| paired construction | the operator, continuously | code, features, content | build phase, `2026-09` to `2026-10` |
| delegated operation | the operator, on request | features and content | after the handover; the estate is here now |
| scheduled self-repair | the review machinery, nightly | source code against the standards | from `2026-10` onward, throughout |
| event-driven self-repair | the estate, on a health signal | the running service | not yet |

The third mode is real and is the study's main subject: a nightly job inspects the code against the
written standards, files what it finds, and repairs what it is allowed to repair, with no request
from the operator. What the operator decides is *what the software should be*, not *whether the
software is well built*. Autonomy over the artifact is established; autonomy over the requirement is
not, and the study takes no position on whether it should be.

The fourth mode is absent, and the absence is visible in section 8: the outage narrative begins with
the operator noticing that the site was down. **This estate's autonomy is bounded by its sensors, not
by its actuators.** It can already act — fix, test, deploy, restart — better than it can notice. The
detector set looks at source code; nothing looks at the running service, the mail queue, or whether a
customer can book a call. A delegated estate whose failures are still discovered by its owner is
hands-off and self-repairing, but not autonomous, and the distance between those words is the subject
of the follow-up.

The smallest change that would close it is not a new capability. It is a runtime sensor — a
synthetic customer journey that fails the way a customer fails — feeding findings into the queue the
nightly review already uses. The repair loop is built and works. The queue is the same. Only the
detector is missing.

Making it a measurement needs two things the estate does not record: a wall-clock field per run and
per operator session, and a `first_detector` field on every incident — agent or human. The second is
the one that decides whether the third mode has been reached, because an estate that finds its own
outages needs no request to begin work. Both must be captured as the work happens; a message count
cannot be converted into effort after the fact, and a study that reports a decline it cannot
attribute has repeated the error section 6.1 exists to prevent.

---

## Appendix A — measurement register

Every number above is registered in `data/measurements.json` with a derivation over the `raw`
fields stored beside it, and a receipt whose sha256 is recorded. `research-gate check` recomputes
each derivation from those stored fields and fails if this document and the register disagree; the
provenance layer fails if a receipt's bytes have changed. What it does not do is re-read the receipt
and derive the numbers from it a second time — so a transcription error between evidence and `raw`
is invisible to the gate, and that limitation is stated in the README rather than left to be
discovered.

Three aggregates in the commit-attribution block are weaker still: they were counted once by a
script that is not in this tree, so they are marked **attested** rather than derived. The published
rule (`bin/recount-commit-files.py`) returns two different counts depending on whether commit
bodies are included, and neither reproduces the attested figure exactly. Numbers in `code spans`
(dates, versions, ports, commit hashes, identifiers) are outside the register by design.

## Appendix B — receipts

| receipt | what it is | source |
|---|---|---|
| `reviews-17of12.jsonl` | all 73 nightly review rows for this estate, with findings JSON | pi-dispatch `code_reviews` table |
| `reviews-pi-dispatch.json` | the same table aggregated for the controller | pi-dispatch `code_reviews` table |
| `findings-analysis.json` | distinct-signature recurrence and fix-latency joins | derived from the review rows and the repo history |
| `git-log.tsv` | all 409 commits, full messages | `git log` in the project repo |
| `repo-metrics.txt` | source lines, test lines, file and migration counts | the working tree |
| `webhost-stack.txt` | host, container, unit and certificate inventory | the webhost, read-only |
| `live-endpoints.txt` | HTTP status for each public host | the public internet |
| `nightly-scan.json` | the last 30 nightly platform scans with verdicts and suite counts | pi-dispatch data directory |

## Appendix C — reproducing the numbers

```
research-gate check docs/bootstrap-study      # re-derives every registered number
research-gate report docs/bootstrap-study     # the same, per layer, with coverage
```

The receipts are copies, not links. If the production database changes tomorrow, this study's
numbers do not change with it — which is the point of a receipt.
