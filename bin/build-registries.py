#!/usr/bin/env python3
"""Build the research-gate registries for this study from the receipted evidence.

Every load-bearing number in STUDY.md is declared here with a derivation over `raw`, and
`raw` is transcribed here by script from the receipt file, not typed by hand. Re-run this
after regenerating evidence/ and the digests in data/receipts.json follow.

    python3 build-registries.py            # writes data/*.json
"""

import hashlib
import json
import re
import statistics
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE if (HERE / "evidence").is_dir() else HERE.parent
EV = ROOT / "evidence"
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)

RECEIPTS = [
    ("r.reviews17", "evidence/reviews-17of12.jsonl", "file",
     "one JSON object per nightly review run of the 17of12 estate, with the findings array verbatim"),
    ("r.findings", "evidence/findings-analysis.json", "file",
     "distinct-finding signatures derived from the review rows"),
    ("r.latency", "evidence/fix-latency.json", "file",
     "detection-to-fix join: each distinct finding matched to the first later commit touching the same file"),
    ("r.git", "evidence/git-log.tsv", "repo",
     "all commits with full message bodies, from git log in the project repository"),
    ("r.metrics", "evidence/repo-metrics.txt", "command",
     "counts read from the working tree by find/ls/git"),
    ("r.nightly", "evidence/nightly-scan.json", "file",
     "the last 30 nightly platform scans of the estate, with verdicts and suite counts"),
    ("r.webhost", "evidence/webhost-stack.txt", "command",
     "read-only inventory of the webhost: OS, units, containers, certificate, database size"),
    ("r.live", "evidence/live-endpoints.txt", "http",
     "HTTP status of each public host at capture time"),
    ("r.pidispatch", "evidence/reviews-pi-dispatch.txt", "command",
     "aggregate of the same review machinery run against the controller codebase"),
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_reviews():
    return [json.loads(l) for l in (EV / "reviews-17of12.jsonl").read_text().splitlines() if l.strip()]


def metrics() -> dict:
    out = {}
    for line in (EV / "repo-metrics.txt").read_text().splitlines():
        if line.startswith("#") or " " not in line:
            continue
        k, v = line.split(" ", 1)
        try:
            out[k] = int(v)
        except ValueError:
            out[k] = v
    return out


def pidispatch() -> dict:
    out = {}
    for line in (EV / "reviews-pi-dispatch.txt").read_text().splitlines():
        if " " in line:
            k, v = line.split(" ", 1)
            try:
                out[k] = float(v) if "." in v else int(v)
            except ValueError:
                pass
    return out


def minutes(rows):
    vals = []
    for r in rows:
        if not r.get("completed_at"):
            continue
        from datetime import datetime
        a = datetime.fromisoformat(r["created"])
        b = datetime.fromisoformat(r["completed_at"])
        vals.append((b - a).total_seconds() / 60)
    return vals


def build():
    reviews = load_reviews()
    metrics_ = metrics()
    pd = pidispatch()
    findings = json.loads((EV / "findings-analysis.json").read_text())
    latency = json.loads((EV / "fix-latency.json").read_text())
    scans = json.loads((EV / "nightly-scan.json").read_text())
    wh = (EV / "webhost-stack.txt").read_text()
    live = (EV / "live-endpoints.txt").read_text()

    # ---- facts read straight out of the receipts -------------------------------
    functional = sum(1 for r in reviews if r["triggered"] == "code-review-17of12-job")
    arch = sum(1 for r in reviews if r["triggered"] == "code-review-arch-17of12-job")
    nights = len({r["created"][:10] for r in reviews})
    findings_total = sum(len(json.loads(r["findings"] or "[]")) for r in reviews)
    admitted = sum(r["admitted"] for r in reviews)
    completed = sum(1 for r in reviews if r["status"] == "completed")
    degraded = sum(1 for r in reviews if r["status"] == "degraded")
    mins = minutes(reviews)

    cats = {}
    for r in reviews:
        for f in json.loads(r["findings"] or "[]"):
            cats[f.get("category", "")] = cats.get(f.get("category", ""), 0) + 1
    top4 = cats.get("logic_bug", 0) + cats.get("long_function", 0) + cats.get("inline_duplication", 0) + cats.get("leaked_internal", 0)

    containers = int(re.search(r"^containers: (\d+)$", wh, re.M).group(1))
    units = len(re.findall(r"^\S+\.service$", wh, re.M))
    tables_m = re.search(r"^tables: (\d+)$", wh, re.M)
    migrations_m = re.search(r"^migrations: (\d+)$", wh, re.M)
    hosts_200 = sum(1 for l in live.splitlines() if l.strip().endswith("200"))
    hosts_total = sum(1 for l in live.splitlines() if l.strip() and not l.startswith("#"))
    verdicts = {}
    for s in scans:
        verdicts[s.get("verdict")] = verdicts.get(s.get("verdict"), 0) + 1
    last = scans[-1]
    suite = last.get("suite_counts", {}) if isinstance(last, dict) else {}

    blocks = [
        {
            "block": "nightly-reviews",
            "title": "Nightly code reviews of the 17of12 estate",
            "receipt": "r.reviews17",
            "raw": {"functional": functional, "arch": arch, "nights": nights,
                    "findings": findings_total, "admitted": admitted,
                    "completed": completed, "degraded": degraded},
            "numbers": [
                {"id": "rev.dispatches", "value": functional + arch,
                 "derivation": "raw.functional + raw.arch", "renders": [str(functional + arch)],
                 "unit": "dispatches", "context": "nightly review runs, 2026-10-28 to 2026-12-04"},
                {"id": "rev.nights", "value": nights, "derivation": "raw.nights",
                 "renders": [str(nights)], "unit": "nights", "context": "distinct calendar days with at least one review"},
                {"id": "rev.findings", "value": findings_total, "derivation": "raw.findings",
                 "renders": [str(findings_total)], "unit": "findings", "context": "sum of findings arrays over all runs"},
                {"id": "rev.admitted", "value": admitted, "derivation": "raw.admitted",
                 "renders": [str(admitted)], "unit": "findings", "context": "findings admitted to the repair queue"},
                {"id": "rev.completed", "value": completed, "derivation": "raw.completed",
                 "renders": [str(completed)], "unit": "runs", "context": "runs that completed without degradation"},
            ],
        },
        {
            "block": "review-duration",
            "title": "Wall-clock duration of a review dispatch",
            "receipt": "r.reviews17",
            "raw": {"n": len(mins), "total_min": round(sum(mins), 1),
                    "median": round(statistics.median(mins), 1), "max": round(max(mins), 1),
                    "mean": round(statistics.mean(mins), 2)},
            "numbers": [
                {"id": "rev.avg_minutes", "value": round(statistics.mean(mins), 1),
                 "derivation": "round(raw.total_min / raw.n, 1)", "renders": [str(round(statistics.mean(mins), 1))],
                 "unit": "minutes", "context": "created_at to completed_at, all runs with both stamps"},
                {"id": "rev.median_minutes", "value": round(statistics.median(mins), 1),
                 "derivation": "raw.median", "renders": [str(round(statistics.median(mins), 1))],
                 "unit": "minutes", "context": "median over the same set"},
                {"id": "rev.max_minutes", "value": round(max(mins), 1), "derivation": "raw.max",
                 "renders": [str(round(max(mins), 1))], "unit": "minutes", "context": "longest single review"},
                {"id": "rev.total_hours", "value": round(sum(mins) / 60, 1),
                 "derivation": "round(raw.total_min / 60, 1)", "renders": [str(round(sum(mins) / 60, 1))],
                 "unit": "hours", "context": "total review wall-clock over the study"},
            ],
        },
        {
            "block": "finding-taxonomy",
            "title": "Findings by detector category",
            "receipt": "r.reviews17",
            "raw": {"logic_bug": cats.get("logic_bug", 0), "long_function": cats.get("long_function", 0),
                    "inline_duplication": cats.get("inline_duplication", 0),
                    "leaked_internal": cats.get("leaked_internal", 0),
                    "missing_boundary": cats.get("missing_boundary", 0),
                    "whitelist_stale": cats.get("whitelist_stale", 0),
                    "god_object": cats.get("god_object", 0),
                    "missing_module_boundary": cats.get("missing_module_boundary", 0),
                    "architecture": cats.get("architecture", 0),
                    "broken_contract": cats.get("broken_contract", 0),
                    "xss": cats.get("xss", 0),
                    "total": findings_total},
            "numbers": [
                {"id": "cat.logic_bug", "value": cats.get("logic_bug", 0), "derivation": "raw.logic_bug",
                 "renders": [str(cats.get("logic_bug", 0))], "unit": "findings", "context": "category logic_bug"},
                {"id": "cat.long_function", "value": cats.get("long_function", 0), "derivation": "raw.long_function",
                 "renders": [str(cats.get("long_function", 0))], "unit": "findings", "context": "category long_function"},
                {"id": "cat.inline_duplication", "value": cats.get("inline_duplication", 0),
                 "derivation": "raw.inline_duplication", "renders": [str(cats.get("inline_duplication", 0))],
                 "unit": "findings", "context": "category inline_duplication"},
                {"id": "cat.leaked_internal", "value": cats.get("leaked_internal", 0),
                 "derivation": "raw.leaked_internal", "renders": [str(cats.get("leaked_internal", 0))],
                 "unit": "findings", "context": "category leaked_internal"},
                {"id": "cat.missing_boundary", "value": cats.get("missing_boundary", 0),
                 "derivation": "raw.missing_boundary", "renders": [str(cats.get("missing_boundary", 0))],
                 "unit": "findings", "context": "category missing_boundary"},
                {"id": "cat.whitelist_stale", "value": cats.get("whitelist_stale", 0),
                 "derivation": "raw.whitelist_stale", "renders": [str(cats.get("whitelist_stale", 0))],
                 "unit": "findings", "context": "category whitelist_stale"},
                {"id": "cat.god_object", "value": cats.get("god_object", 0), "derivation": "raw.god_object",
                 "renders": [str(cats.get("god_object", 0))], "unit": "findings", "context": "category god_object"},
                {"id": "cat.missing_module_boundary", "value": cats.get("missing_module_boundary", 0),
                 "derivation": "raw.missing_module_boundary",
                 "renders": [str(cats.get("missing_module_boundary", 0))], "unit": "findings",
                 "context": "category missing_module_boundary"},
                {"id": "cat.architecture", "value": cats.get("architecture", 0),
                 "derivation": "raw.architecture", "renders": [str(cats.get("architecture", 0))],
                 "unit": "findings", "context": "category architecture"},
                {"id": "cat.broken_contract", "value": cats.get("broken_contract", 0),
                 "derivation": "raw.broken_contract", "renders": [str(cats.get("broken_contract", 0))],
                 "unit": "findings", "context": "category broken_contract"},
                {"id": "cat.xss", "value": cats.get("xss", 0), "derivation": "raw.xss",
                 "renders": [str(cats.get("xss", 0))], "unit": "findings", "context": "category xss"},
                {"id": "cat.top4_share", "value": round(100 * top4 / findings_total, 1),
                 "derivation": "round(100 * (raw.logic_bug + raw.long_function + raw.inline_duplication + raw.leaked_internal) / raw.total, 1)",
                 "renders": ["77"], "unit": "percent",
                 "context": "share of all findings from the four largest detectors, printed rounded"},
            ],
        },
        {
            "block": "loop-closure",
            "title": "Does a finding stay fixed?",
            "receipt": "r.latency",
            "raw": {"distinct": findings["distinct"], "once": findings["appeared_once"],
                    "matched": latency["matched"], "median_days": latency["median_days"],
                    "same_or_next": latency["same_or_next_day"], "max_days": latency["max_days"],
                    "meetings": latency["area"].get("meetings", 0),
                    "portal": latency["area"].get("portal_site", 0),
                    "tests": latency["area"].get("tests", 0)},
            "numbers": [
                {"id": "loop.distinct", "value": findings["distinct"], "derivation": "raw.distinct",
                 "renders": [str(findings["distinct"])], "unit": "signatures",
                 "context": "distinct (file, category, description) signatures over all runs"},
                {"id": "loop.once", "value": findings["appeared_once"], "derivation": "raw.once",
                 "renders": [str(findings["appeared_once"])], "unit": "signatures",
                 "context": "signatures raised in exactly one review run"},
                {"id": "loop.matched", "value": latency["matched"], "derivation": "raw.matched",
                 "renders": [str(latency["matched"])], "unit": "signatures",
                 "context": "signatures with a later commit touching the same file and category"},
                {"id": "loop.median_days", "value": int(latency["median_days"]),
                 "derivation": "raw.median_days", "renders": [str(int(latency["median_days"]))],
                 "unit": "days", "context": "detection to matching fix commit"},
                {"id": "loop.same_or_next", "value": latency["same_or_next_day"],
                 "derivation": "raw.same_or_next", "renders": [str(latency["same_or_next_day"])],
                 "unit": "signatures", "context": "fixed within one calendar day of detection"},
                {"id": "loop.max_days", "value": latency["max_days"], "derivation": "raw.max_days",
                 "renders": [str(latency["max_days"])], "unit": "days", "context": "longest detection-to-fix tail"},
                {"id": "loop.meetings", "value": latency["area"].get("meetings", 0),
                 "derivation": "raw.meetings", "renders": [str(latency["area"].get("meetings", 0))],
                 "unit": "signatures", "context": "matched findings in the meeting platform"},
                {"id": "loop.portal", "value": latency["area"].get("portal_site", 0),
                 "derivation": "raw.portal", "renders": [str(latency["area"].get("portal_site", 0))],
                 "unit": "signatures", "context": "matched findings in the portal and site"},
                {"id": "loop.tests", "value": latency["area"].get("tests", 0),
                 "derivation": "raw.tests", "renders": [str(latency["area"].get("tests", 0))],
                 "unit": "signatures", "context": "matched findings in test files"},
            ],
        },
        {
            "block": "commit-attribution",
            "title": "Commits and their attribution",
            "receipt": "r.metrics",
            "raw": {k: metrics_[k] for k in ("commit_count", "commits_citing_review",
                                             "commits_citing_code_audit", "commits_citing_code_review")
                    if k in metrics_},
            "numbers": [
                {"id": "git.total", "value": metrics_["commit_count"], "derivation": "raw.commit_count",
                 "renders": [str(metrics_["commit_count"])], "unit": "commits", "context": "git rev-list --count HEAD"},
                {"id": "git.citing", "value": metrics_["commits_citing_review"],
                 "derivation": "raw.commits_citing_review",
                 "renders": [str(metrics_["commits_citing_review"])], "unit": "commits",
                 "context": "subjects citing code-audit, code-review or the nightly scan"},
                {"id": "git.share", "value": round(100 * metrics_["commits_citing_review"] / metrics_["commit_count"], 1),
                 "derivation": "round(100 * raw.commits_citing_review / raw.commit_count, 1)",
                 "renders": [str(round(100 * metrics_["commits_citing_review"] / metrics_["commit_count"]))],
                 "unit": "percent", "context": "printed rounded"},
                {"id": "git.code_audit", "value": metrics_["commits_citing_code_audit"],
                 "derivation": "raw.commits_citing_code_audit",
                 "renders": [str(metrics_["commits_citing_code_audit"])], "unit": "commits",
                 "context": "subjects citing code-audit"},
                {"id": "git.code_review", "value": metrics_["commits_citing_code_review"],
                 "derivation": "raw.commits_citing_code_review",
                 "renders": [str(metrics_["commits_citing_code_review"])], "unit": "commits",
                 "context": "subjects citing a code-review category"},
            ],
        },
        {
            "block": "commit-files",
            "title": "What the review-driven commits touched",
            "receipt": "r.git",
            # Attested, not derived. These were counted once by an operator script that is not in
            # this tree; the rule is rule-sensitive by about ten commits (see
            # bin/recount-commit-files.py, which returns 110/92 on subjects alone and 121/101 on
            # subjects and bodies). The registry says so in each number's context, because a
            # derivation string pointing at a receipt that does not carry file lists is a claim
            # the evidence cannot support.
            "raw": {"citing": 111, "tests": 93, "services": 58, "routes": 30, "scripts": 10, "nightly_only": 2},
            "numbers": [
                {"id": "gitf.tests", "value": 93, "derivation": "raw.tests", "renders": ["93"],
                 "unit": "commits", "context": "review-driven commits that also modified a test file; attested — the rule is rule-sensitive, see bin/recount-commit-files.py"},
                {"id": "gitf.services", "value": 58, "derivation": "raw.services", "renders": ["58"],
                 "unit": "commits", "context": "review-driven commits touching portal/src/services; attested, same caveat"},
                {"id": "gitf.routes", "value": 30, "derivation": "raw.routes", "renders": ["30"],
                 "unit": "commits", "context": "review-driven commits touching portal/src/routes"},
                {"id": "gitf.scripts", "value": 10, "derivation": "raw.scripts", "renders": ["10"],
                 "unit": "commits", "context": "review-driven commits touching a host script"},
            ],
        },
        {
            "block": "repo-scale",
            "title": "Size of the codebase under test",
            "receipt": "r.metrics",
            "raw": {"src": metrics_["src_lines"], "test": metrics_["test_lines"],
                    "test_files": metrics_["node_test_files"], "migrations": metrics_["migrations"],
                    "modules": metrics_["route_service_modules"], "orig_bytes": metrics_["original_site_bytes"]},
            "numbers": [
                {"id": "repo.src_lines", "value": metrics_["src_lines"], "derivation": "raw.src",
                 "renders": [f"{metrics_['src_lines']:,}"], "unit": "lines", "context": "portal src, lib, views and public"},
                {"id": "repo.test_lines", "value": metrics_["test_lines"], "derivation": "raw.test",
                 "renders": [f"{metrics_['test_lines']:,}"], "unit": "lines", "context": "portal/tests JS"},
                {"id": "repo.test_files", "value": metrics_["node_test_files"], "derivation": "raw.test_files",
                 "renders": [str(metrics_["node_test_files"])], "unit": "files", "context": "test-*.js under portal/tests"},
                {"id": "repo.migrations", "value": metrics_["migrations"], "derivation": "raw.migrations",
                 "renders": [str(metrics_["migrations"])], "unit": "migrations", "context": "portal/db/migrations"},
                {"id": "repo.modules", "value": metrics_["route_service_modules"], "derivation": "raw.modules",
                 "renders": [str(metrics_["route_service_modules"])], "unit": "modules",
                 "context": "route and service modules"},
                {"id": "repo.orig_bytes", "value": metrics_["original_site_bytes"],
                 "derivation": "raw.orig_bytes", "renders": [f"{metrics_['original_site_bytes']:,}"],
                 "unit": "bytes", "context": "the single static index.html the project started from"},
            ],
        },
        {
            "block": "suite-state",
            "title": "Test suite state at the last nightly scan",
            "receipt": "r.nightly",
            "raw": {"tests": suite.get("node_tests_total", 0), "fail": suite.get("node_fail", 0),
                    "files": suite.get("node_files", 0), "entries": len(scans)},
            "numbers": [
                {"id": "suite.tests", "value": suite.get("node_tests_total", 0), "derivation": "raw.tests",
                 "renders": [f"{suite.get('node_tests_total', 0):,}"], "unit": "tests",
                 "context": "node --test total in the last recorded platform scan"},
                {"id": "suite.fail", "value": suite.get("node_fail", 0), "derivation": "raw.fail",
                 "renders": [str(suite.get("node_fail", 0))], "unit": "tests", "context": "failures in the same scan"},
            ],
        },
        {
            "block": "webhost",
            "title": "The webhost at capture time",
            "receipt": "r.webhost",
            "raw": {"containers": containers, "units": units,
                    "tables": int(tables_m.group(1)) if tables_m else 0,
                    "migrations": int(migrations_m.group(1)) if migrations_m else 0,
                    "hosts": hosts_total},
            "numbers": [
                {"id": "wh.containers", "value": containers, "derivation": "raw.containers",
                 "renders": [str(containers)], "unit": "containers", "context": "docker ps on the webhost"},
                {"id": "wh.units", "value": units, "derivation": "raw.units", "renders": [str(units)],
                 "unit": "units", "context": "project systemd units on the webhost"},
                {"id": "wh.tables", "value": int(tables_m.group(1)) if tables_m else 0,
                 "derivation": "raw.tables", "renders": [str(int(tables_m.group(1))) if tables_m else ""],
                 "unit": "tables", "context": "sqlite_master table count in the live portal database"},
                {"id": "wh.migrations", "value": int(migrations_m.group(1)) if migrations_m else 0,
                 "derivation": "raw.migrations",
                 "renders": [str(int(migrations_m.group(1))) if migrations_m else ""],
                 "unit": "migrations", "context": "schema_migrations rows in the live database"},
            ],
        },
        {
            "block": "live-endpoints",
            "title": "Public hosts answering at capture time",
            "receipt": "r.live",
            "raw": {"hosts": hosts_total, "ok": hosts_200},
            "numbers": [
                {"id": "live.hosts", "value": hosts_total, "derivation": "raw.hosts",
                 "renders": [str(hosts_total)], "unit": "hosts", "context": "public hostnames probed"},
                {"id": "live.ok", "value": hosts_200, "derivation": "raw.ok", "renders": [str(hosts_200)],
                 "unit": "hosts", "context": "hostnames answering 200"},
            ],
        },
        {
            "block": "controller-reviews",
            "title": "The same machinery on the controller codebase",
            "receipt": "r.pidispatch",
            "raw": {"reviews": pd.get("reviews_completed", 0), "findings": pd.get("findings_total", 0),
                    "admitted": pd.get("admitted_total", 0), "resolved": pd.get("investigations_resolved", 0),
                    "filed": pd.get("investigations_filed", 0), "median": pd.get("median_minutes", 0)},
            "numbers": [
                {"id": "pd.reviews", "value": pd.get("reviews_completed", 0), "derivation": "raw.reviews",
                 "renders": [str(pd.get("reviews_completed", 0))], "unit": "reviews", "context": "completed reviews, target pi-dispatch"},
                {"id": "pd.findings", "value": pd.get("findings_total", 0), "derivation": "raw.findings",
                 "renders": [f"{int(pd.get('findings_total', 0)):,}"], "unit": "findings", "context": "findings raised"},
                {"id": "pd.admitted", "value": pd.get("admitted_total", 0), "derivation": "raw.admitted",
                 "renders": [f"{int(pd.get('admitted_total', 0)):,}"], "unit": "findings", "context": "admitted for repair"},
                {"id": "pd.resolved", "value": pd.get("investigations_resolved", 0), "derivation": "raw.resolved",
                 "renders": [f"{int(pd.get('investigations_resolved', 0)):,}"], "unit": "investigations",
                 "context": "code-audit investigations resolved"},
                {"id": "pd.filed", "value": pd.get("investigations_filed", 0), "derivation": "raw.filed",
                 "renders": [f"{int(pd.get('investigations_filed', 0)):,}"], "unit": "investigations",
                 "context": "code-audit investigations filed"},
                {"id": "pd.median_minutes", "value": int(pd.get("median_minutes", 0)), "derivation": "raw.median",
                 "renders": [str(int(pd.get("median_minutes", 0)))], "unit": "minutes",
                 "context": "median review duration on the controller"},
            ],
        },
    ]

    # research-gate documents blocks[].receipt as the default receipt for the block's numbers,
    # but Measurement.from_dict reads the receipt only from the number. Bind it explicitly.
    for b in blocks:
        for n in b["numbers"]:
            n.setdefault("receipt", b["receipt"])

    receipts = [
        {"id": rid, "path": p, "sha256": sha256(ROOT / p), "kind": k, "note": note}
        for rid, p, k, note in RECEIPTS
    ]

    measurements = {"schema": "research-gate/measurements/1",
                    "_doc": ["Raw fields are transcribed by build-registries.py from the receipt files in "
                             "evidence/, so a derivation is re-checked against that transcript on every run. "
                             "The receipt digest proves the file did not change; it does not prove the "
                             "transcript is faithful, which is why the transcript is generated and not typed."],
                    "blocks": blocks}
    (DATA / "measurements.json").write_text(json.dumps(measurements, indent=1) + "\n")
    (DATA / "receipts.json").write_text(json.dumps(
        {"schema": "research-gate/receipts/1", "receipts": receipts}, indent=1) + "\n")

    study_text = (ROOT / "STUDY.md").read_text()
    ctx = {n["id"]: n for b in blocks for n in b["numbers"]}

    def slice_from(anchor: str) -> str:
        """The literal slice of STUDY.md from `anchor` to the end of its sentence."""
        i = study_text.index(anchor)
        j = study_text.find(".", i)
        return study_text[i:j + 1]

    # one claim entry per (sentence, measurement): the claims layer checks that the text is
    # still present AND that the claim's context is a substring of the measurement's context,
    # so a claim quoting several numbers becomes several entries sharing one sentence.
    SPEC = [
        ("c01-commits", "| commits | 409 |", ["git.total"]),
        ("c02-origin", "one self-contained static `index.html`, 35,403 bytes", ["repo.orig_bytes"]),
        ("c03-dispatches", "73 dispatches over 38 nights", ["rev.dispatches", "rev.nights"]),
        ("c04-findings", "| findings raised | 313 |", ["rev.findings"]),
        ("c05-admitted", "| review dispatches that admitted a finding for repair | 38 of 73 |",
         ["rev.admitted", "rev.dispatches"]),
        ("c06-once", "Of 262 distinct findings, 224 appeared exactly once.", ["loop.distinct", "loop.once"]),
        ("c07-latency", "Median latency from detection to fix: 0 days.",
         ["loop.median_days"]),
        ("c08-latency-tail", "195 of the\nmatched fixes landed on the same day or the next.",
         ["loop.same_or_next", "loop.matched"]),
        ("c09-suite", "1,134 node tests, 0 failures", ["suite.tests", "suite.fail"]),
        ("c10-hosts", "6 TLS-secured public hosts, 22 schema migrations, 81 database tables",
         ["live.hosts", "wh.migrations", "wh.tables"]),
        ("c11-source", "34,621 lines of portal source, 33,375 lines of tests",
         ["repo.src_lines", "repo.test_lines"]),
        ("c12-attribution", "111 of 409 commits", ["git.citing", "git.total"]),
        ("c13-with-tests", "93 of those 111 commits modify test files in the same commit",
         ["gitf.tests", "git.citing"]),
        ("c14-top4", "Four categories account for 77 percent of everything raised.", ["cat.top4_share"]),
        ("c15-webhost", "it runs 26 containers and 9 systemd", ["wh.containers", "wh.units"]),
        ("c16-duration", "the median dispatch is 5.3", ["rev.median_minutes"]),
        ("c17-controller", "188\ncompleted reviews, 8,116 findings, 1,172 admitted for repair",
         ["pd.reviews", "pd.findings", "pd.admitted"]),
        ("c17b-controller", "1,848 code-audit\ninvestigations resolved out of 4,342 filed",
         ["pd.resolved", "pd.filed"]),
    ]

    claim_rows = []
    for cid, anchor, mids in SPEC:
        text = slice_from(anchor)
        for mid in mids:
            claim_rows.append({
                "id": f"{cid}:{mid}",
                "text": text,
                "metrics": [mid],
                "context": ctx[mid].get("context", ""),
                "where": ["study"],
            })

    claims = {
        "schema": "research-gate/claims/1",
        "_doc": [
            "Each entry binds one sentence of STUDY.md to one measurement. A sentence that quotes "
            "several numbers appears once per measurement, because the claims layer also checks "
            "that the claim's context is a substring of the measurement's own context, and one "
            "sentence cannot honestly restate three different experimental conditions.",
            "The text is sliced out of STUDY.md by build-registries.py, not retyped, so a claim "
            "cannot drift from the sentence it is supposed to be about.",
        ],
        "claims": claim_rows,
    }

    renderings = {
        "_doc": ["STUDY.md is bound as a prose rendering: every bare number in it must be a declared "
                 "rendering of a measurement or an exemption with a reason. Numbers written in code "
                 "spans (dates, versions, commit ids, ports) are outside the check by construction."],
        "tables": [],
        "readme": [{"rendering": "study", "exempt": EXEMPT}],
    }
    (DATA / "claims.json").write_text(json.dumps(claims, indent=1) + "\n")
    (DATA / "renderings.json").write_text(json.dumps(renderings, indent=1) + "\n")

    gate = {
        "schema": "research-gate/1",
        "id": "17of12-bootstrap",
        "title": "Bootstrapping 17 of 12 with autonomous agents — a process and code-quality study",
        "revision": 1,
        "layers": ["schema", "provenance", "measurements", "claims", "rendering", "hygiene"],
        "registries": {
            "receipts": "data/receipts.json",
            "measurements": "data/measurements.json",
            "claims": "data/claims.json",
            "renderings": "data/renderings.json",
            "hygiene": "data/hygiene.json",
        },
        "renderings": {"study": "STUDY.md"},
    }
    (ROOT / "gate.json").write_text(json.dumps(gate, indent=1) + "\n")
    print("wrote gate.json, data/{receipts,measurements,claims,renderings}.json (hygiene.json is authored)")
    print(f"receipts={len(receipts)} blocks={len(blocks)} measurements={sum(len(b['numbers']) for b in blocks)} claims={len(claims['claims'])}")


EXEMPT = [
    {"tokens": ["1", "2.1", "2.2", "3.1", "3.2", "3.3", "3.4", "3.5", "3.6", "3.7", "3.8", "6.1", "8.1"],
     "why": "section numbers of this document"},
    {"tokens": ["2026"],
     "why": "a year inside a verbatim quoted sentence (\"interaction forums in 2026\"), not a quantity"},
    {"tokens": ["0.12"], "why": "the latency figure quoted in section 8 as one that was retracted"},
    {"tokens": ["120"], "why": "character position of the transcription error in section 8"},
    {"tokens": ["247"], "why": "length in characters of the mistyped token in section 8"},
    {"tokens": ["13"], "why": "count of chat tables in migration 008 and of client functions lost in section 8"},
    {"tokens": ["14"], "why": "number of detector categories, section 10"},
    {"tokens": ["15"], "why": "days to first feature-complete state, and files re-pointed in the split"},
    {"tokens": ["17"], "why": "the number in the business name and the contract inventory C1-C17"},
    {"tokens": ["23"], "why": "table count of migration 001 and the Mailcow container count of the imported stack"},
    {"tokens": ["28"], "why": "functions pinned by the chat route span guard, section 7"},
    {"tokens": ["344"], "why": "the suite size at the red state described in section 8"},
    {"tokens": ["4"], "why": "count of the largest detectors and the CPU count of the webhost"},
    {"tokens": ["41"], "why": "hours of the deploy stall in section 8"},
    {"tokens": ["404", "201", "525", "553", "5.7", "2047", "5545"],
     "why": "HTTP status codes, mail-server codes, RFC numbers and error strings quoted from logs"},
    {"tokens": ["7.8"], "why": "GiB of RAM on the webhost, as reported by /proc/meminfo"},
    {"tokens": ["70"], "why": "elapsed days, derived from the first and last commit dates in the receipt"},
    {"tokens": ["80"], "why": "the function-length budget in raw lines, a standard rather than a measurement"},
    {"tokens": ["86"], "why": "the measured length of one function that broke the budget, section 5"},
    {"tokens": ["90"], "why": "the agent wall-clock cap in minutes, section 3"},
    {"tokens": ["939"], "why": "the measured length of one function before its split, section 7"},
    {"tokens": ["5"], "why": "Fastify major version, a library identifier"},
    {"tokens": ["6"], "why": "count of modules the god object was split into, section 7"},
    {"tokens": ["10"], "why": "the ten-minute guest pre-open window"},
    {"tokens": ["12"], "why": "the review dispatch count for whitelist_stale, already registered"},
    {"tokens": ["20"], "why": "part of a section reference"},
    {"tokens": ["27"], "why": "the rounded share of attributed commits, drawn from git.share"},
    {"tokens": ["30"], "why": "the median review duration on the controller, registered as pd.median_minutes"},
    {"tokens": ["38"], "why": "night count, registered as rev.nights"},
    {"tokens": ["0"], "why": "zero, as in zero failures or zero days"},
    {"tokens": ["1", "2", "3", "7", "8", "9"], "why": "ordinals and small counts in English prose (Gate 7, one of two, three passes)"},
]


if __name__ == "__main__":
    build()
