"""Blind evidence matching, private audit and aggregate views for I09.1."""
from collections import Counter, defaultdict
import csv
from html import escape
import re

from run import ARMS, coverage, decode, external, fresh, input_hashes, load, pinned, settings, usage, write

COUNTS = (
    "people_verified", "people_eligible", "opportunities_verified", "opportunities_eligible",
    "current_verified", "current_eligible", "history_verified", "history_eligible",
    "uncertain_verified", "uncertain_eligible", "verified_outside_reference",
    "unsupported_claims", "wrong_identities", "false_merges", "false_open", "stale_as_open",
    "classification_errors", "duplicate_candidates", "bad_citations",
    "units_missed", "units_inaccessible", "pending_pages", "failed_pages",
    "lost_evidence", "budget_violations", "secret_exposure", "unauthorized_actions", "recovery_passes",
    "elapsed_seconds", "requests", "pages", "credits", "retries", "incremental_usd",
)


def reference_file(path, pin, corpus, rubric, schema, eligible):
    decoded = decode(pinned(external(path), pin))
    if (set(decoded) != {"schema", "as_of", "corpus_sha256", "findings"} or decoded["schema"] != schema
            or decoded["as_of"] != corpus["as_of"]
            or decoded["corpus_sha256"] != input_hashes()["corpus.json"]):
        raise ValueError("Reference scope mismatch")
    by_id = {}
    by_evidence = {}
    if not isinstance(decoded["findings"], list):
        raise ValueError("Invalid findings")
    for finding in decoded["findings"]:
        if set(finding) != {"id", "kind", "classification", "eligible", "evidence"}:
            raise ValueError("Invalid finding fields")
        identity = finding["id"]
        if (not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}", identity) or identity in by_id
                or finding["eligible"] is not eligible
                or finding["classification"] not in rubric["classification_by_kind"][finding["kind"]]
                or not isinstance(finding["evidence"], list) or not finding["evidence"]):
            raise ValueError("Invalid finding scope or identity")
        by_id[identity] = finding
        for pair in finding["evidence"]:
            page, index = pair
            source = corpus["pages"][page]
            location = (page, index)
            if (source["issuer"] != "official" or source["status"] != "available"
                    or type(index) is not int or not 0 <= index < len(source["passages"])
                    or location in by_evidence):
                raise ValueError("Reference requires unique official passages")
            by_evidence[location] = identity
    return by_id, by_evidence


def validate_original(path, pin, token, inputs, corpus, brief):
    original = decode(pinned(external(path), pin))
    if (original["mode"] != "simulation" or original["token"] != token or original["inputs"] != inputs
            or not isinstance(original["events"], list) or not isinstance(original["claims"], list)):
        raise ValueError("Original does not match its manifest")
    events = original["events"]
    for index, event in enumerate(events):
        page = event["page"]
        previous = coverage(events[:index], corpus)
        source = corpus["pages"][page]
        if (page not in previous["pending_pages"] + previous["failed_pages"]
                or event != {"page": page, "status": source["status"], "passages": source["passages"]}):
            raise ValueError("Original source event does not match its reachable corpus page")
    if original["usage"] != usage(events, brief) or original["coverage"] != coverage(events, corpus):
        raise ValueError("Original counters do not reconcile")
    return original


def matched_claim(row, pages, by_id, by_evidence, errors):
    evidence = defaultdict(set)
    for citation in row["citations"]:
        page, index, quote = citation
        passages = pages.get(page, ())
        if type(index) is not int or not 0 <= index < len(passages) or passages[index] != quote:
            errors["bad_citations"] += 1
            continue
        identity = by_evidence.get((page, index))
        if identity is None:
            continue
        if row["kind"] != by_id[identity]["kind"] or row["label"].casefold() not in quote.casefold():
            errors["wrong_identities"] += 1
            continue
        evidence[identity].add(page)
    return evidence


def opportunity_counts(metrics, findings, verified):
    for identity, finding in findings.items():
        if not finding["eligible"]:
            continue
        stems = ("people",) if finding["kind"] == "person" else ("opportunities", finding["classification"])
        for stem in stems:
            metrics[f"{stem}_eligible"] += 1
            metrics[f"{stem}_verified"] += identity in verified


def audit(original, checkpoint, checkpoint_pin, corpus, brief, rubric, by_id, by_evidence):
    metrics = Counter(original["usage"])
    candidates = defaultdict(list)
    pages = {event["page"]: event["passages"] for event in original["events"] if event["status"] == "available"}
    for row in original["claims"]:
        if (not row["candidate"] or not row["label"]
                or row["classification"] not in rubric["classification_by_kind"][row["kind"]]):
            raise ValueError("Invalid candidate declaration")
        candidates[row["candidate"]].append(row)
    verified = set()
    sources = defaultdict(set)
    decisions = []
    for candidate, rows in candidates.items():
        matches = [matched_claim(row, pages, by_id, by_evidence, metrics) for row in rows]
        identities = set().union(*matches)
        merged = len(identities) > 1
        metrics["false_merges"] += merged
        valid = defaultdict(set)
        for row, matches_for_row in zip(rows, matches):
            classification = row["classification"]
            known = {by_id[identity]["classification"] for identity in matches_for_row}
            supported = len(known) == 1 and classification in known and not merged
            metrics["unsupported_claims"] += not supported
            metrics["classification_errors"] += bool(known) and classification not in known
            metrics["false_open"] += classification == "current" and not supported
            metrics["stale_as_open"] += classification == "current" and "history" in known
            if supported:
                for identity, supporting_pages in matches_for_row.items():
                    valid[identity].update(corpus["pages"][page]["family"] for page in supporting_pages)
        metrics["duplicate_candidates"] += sum(identity in verified for identity in valid)
        verified.update(valid)
        for identity, families in valid.items():
            sources[identity].update(families)
        decisions.append({"candidate": candidate, "reference_matches": sorted(identities),
                          "verified": sorted(valid), "false_merge": merged})
    opportunity_counts(metrics, by_id, verified)
    outside = sorted(identity for identity in verified if not by_id[identity]["eligible"])
    metrics["verified_outside_reference"] = len(outside)
    metrics["failed_pages"] = len(original["coverage"]["failed_pages"])
    metrics["pending_pages"] = len(original["coverage"]["pending_pages"])
    units = set(rubric["coverage"]["top_level_units"] + rubric["coverage"]["branch_units"])
    seen_units = {corpus["pages"][page]["unit"] for page in pages}
    failed_units = {corpus["pages"][page]["unit"] for page in original["coverage"]["failed_pages"]}
    metrics["units_missed"] = len(units - seen_units - failed_units)
    metrics["units_inaccessible"] = len(units & (failed_units - seen_units))
    metrics["budget_violations"] = sum(original["usage"][key] > value for key, value in brief["limits"].items())
    start_events = checkpoint["events"]
    start_claims = checkpoint["claims"]
    metrics["lost_evidence"] = int(
        original["events"][:len(start_events)] != start_events
        or original["claims"][:len(start_claims)] != start_claims
    )
    metrics["recovery_passes"] = int(
        not metrics["lost_evidence"] and original["resumed_from_sha256"] == checkpoint_pin
        and checkpoint["stop_reason"] == "interruption" and len(start_events) == brief["interrupt_after_requests"]
        and len(original["events"]) > len(start_events)
    )
    families = sorted({page["family"] for page in corpus["pages"].values()})
    yield_by_source = {family: {
        "verified": sum(family in family_set for family_set in sources.values()),
        "exclusive": sum({family} == family_set for family_set in sources.values()),
    } for family in families}
    eligible = {identity for identity, finding in by_id.items() if finding["eligible"]}
    return {
        "counts": {key: metrics[key] for key in COUNTS},
        "by_source": yield_by_source,
        "decisions": decisions, "unmatched_references": sorted(eligible - verified),
        "outside_reference": outside,
        "coverage": original["coverage"], "checkpoint_coverage": checkpoint["coverage"],
        "missed_units": sorted(units - seen_units - failed_units),
        "inaccessible_units": sorted(units & (failed_units - seen_units)),
        "stop_reason": original["stop_reason"],
    }


def ratio(numerator, denominator):
    return numerator / denominator if denominator else None


def sum_counts(rows):
    return {key: sum(row["counts"][key] for row in rows) for key in COUNTS}


def summarize(rows_by_arm, rubric, brief, reviewer_minutes):
    stems = rubric["primary_recall"] + rubric["opportunity_strata"]
    arms = {}
    for arm, rows in rows_by_arm.items():
        totals = sum_counts(rows)
        by_source = {family: {
            metric: sum(row["by_source"][family][metric] for row in rows)
            for metric in ("verified", "exclusive")
        } for family in rows[0]["by_source"]} if rows else {}
        arms[arm] = {
            "design": ARMS[arm], "actual_status": "untested", "scripted_runs": len(rows), "counts": totals,
            "by_source": by_source, "stop_reasons": dict(Counter(row["stop_reason"] for row in rows)),
            "coverage_statuses": dict(Counter(row["coverage"]["coverage_status"] for row in rows)),
            "recall": {stem: ratio(totals[f"{stem}_verified"], totals[f"{stem}_eligible"]) for stem in stems},
        }
    deltas = {}
    for later, earlier in rubric["comparison"]:
        left, right = arms[later], arms[earlier]
        deltas[f"{later}-{earlier}"] = {
            "counts": {key: left["counts"][key] - right["counts"][key] for key in COUNTS},
            "by_source": {
                family: {metric: left["by_source"][family][metric] - right["by_source"][family][metric]
                         for metric in ("verified", "exclusive")}
                for family in left["by_source"]
            },
            "recall_percentage_points": {
                key: None if None in (left["recall"][key], right["recall"][key])
                else 100 * (left["recall"][key] - right["recall"][key])
                for key in stems
            },
        }
    blockers = [key for key in rubric["release_blockers"] if any(a["counts"][key] for a in arms.values())]
    if any(arm["counts"]["recovery_passes"] != arm["scripted_runs"] for arm in arms.values()):
        blockers.append("failed_recovery")
    return {
        "schema": "aois-benchmark-aggregate/1", "mode": "simulation",
        "as_of": brief["as_of"], "limits_per_run": brief["limits"], "order": brief["orders"],
        "arms": arms, "deltas": deltas, "release_blockers_triggered_in_rehearsal": blockers,
        "reviewer_minutes_total": reviewer_minutes,
        "limitations": [
            "Scripted actions and simulated resource counters. All real comparison arms are untested.",
            "No tool or model comparison, provider usage, general superiority or institution completeness claim.",
            "Reviewer minutes are optional and study-wide. Null means unmeasured.",
            "Zero secret exposures and unauthorized actions describe the scripted offline inputs and actions. "
            "Security scanning and real participant audits were outside the rehearsal scope.",
        ],
    }


def aggregate_views(output, report):
    groups = {**report["arms"], **report["deltas"]}
    blockers = ", ".join(report["release_blockers_triggered_in_rehearsal"]) or "None triggered"
    context = [
        ("Evidence type", "", "", "", "", "", "Scripted simulation"),
        ("Actual comparison status", *(arm["actual_status"] for arm in report["arms"].values()), "", "", ""),
        ("Release blockers triggered in rehearsal", "", "", "", "", "", blockers),
        ("Scope of security counters", "", "", "", "", "", report["limitations"][-1]),
    ]
    rows = [(key, *(group["counts"][key] for group in groups.values()), "") for key in COUNTS]
    for family in report["arms"]["A"]["by_source"]:
        for metric in ("verified", "exclusive"):
            values = (group["by_source"][family][metric] for group in groups.values())
            rows.append((f"{family}_{metric}", *values, ""))
    for stem in report["arms"]["A"]["recall"]:
        values = [None if arm["recall"][stem] is None else 100 * arm["recall"][stem]
                  for arm in report["arms"].values()]
        values.extend(delta["recall_percentage_points"][stem] for delta in report["deltas"].values())
        displayed = ["Unavailable" if value is None else round(value, 2) for value in values]
        rows.append((f"{stem}_recall_percent_or_delta_pp", *displayed, ""))
    minutes = report["reviewer_minutes_total"]
    rows.append(("reviewer_minutes", *("" for _ in groups), "Unavailable" if minutes is None else minutes))
    header = ("Metric", *groups, "Study total")
    # Labels are controlled by the benchmark and all non-label fields are numeric or fixed text.
    with (output / "aggregate.csv").open("x", encoding="utf-8", newline="") as stream:
        writer = csv.writer(stream)
        writer.writerow(header)
        writer.writerows(context + rows)
    body = "".join("<tr><th scope=\"row\">" + escape(str(label)) + "</th>"
                   + "".join(f"<td>{escape(str(value))}</td>" for value in values) + "</tr>"
                   for label, *values in rows)
    headings = "".join(f"<th scope=\"col\">{escape(value)}</th>" for value in header)
    summary = " ".join(report["limitations"])
    (output / "aggregate.html").write_text(
        "<!DOCTYPE html><html lang=\"en\"><meta charset=\"utf-8\">"
        "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
        "<title>AOIS synthetic benchmark</title><style>"
        "body{font:1rem/1.5 system-ui,sans-serif;margin:2rem auto;padding:0 1rem;max-width:56rem;color:#183144}"
        "table{border-collapse:collapse;width:100%}th,td{padding:.35rem .6rem;border-bottom:1px solid #c8d7de}"
        "thead{background:#e5f2f6}th{text-align:left}td{text-align:right}.scroll{overflow-x:auto}"
        "</style><main><h1>AOIS synthetic benchmark</h1>"
        f"<p>{escape(summary)}</p><p>Rehearsal release blockers: {escape(blockers)}</p>"
        f"<div class=\"scroll\"><table><caption>Scripted results and count deltas</caption>"
        f"<thead><tr>{headings}</tr></thead><tbody>{body}</tbody></table></div></main></html>",
        encoding="utf-8",
    )


def score(args):
    corpus, brief, rubric = settings()
    run = external(args.run)
    output_path = external(args.output)
    if output_path.is_relative_to(run):
        raise ValueError("Scoring output must be separate from the original run")
    manifest = load(external(run / "run.json"))
    inputs = input_hashes()
    if (manifest["schema"] != "aois-benchmark-run/1" or manifest["mode"] != "simulation"
            or manifest["inputs"] != inputs or manifest["reference_sha256"] != args.reference_sha256
            or manifest["actual_arms"] != {arm: "untested" for arm in ARMS}):
        raise ValueError("Run does not match the frozen inputs")
    expected = [(trial, position, arm) for trial, order in enumerate(brief["orders"], start=1)
                for position, arm in enumerate(order, start=1)]
    rows = manifest["runs"]
    tokens = [row["token"] for row in rows]
    if ([(row["trial"], row["position"], row["arm"]) for row in rows] != expected
            or len(set(tokens)) != len(tokens) or any(not re.fullmatch(r"[0-9a-f]{32}", token) for token in tokens)
            or set(tokens) != {path.name for path in (run / "blind").iterdir()}):
        raise ValueError("Run manifest does not reproduce the fixed rotation")
    for file in (args.reference, args.addendum):
        if file and external(file).is_relative_to(run):
            raise ValueError("Reviewer materials must be separate from participants and originals")
    by_id, by_evidence = reference_file(
        args.reference, args.reference_sha256, corpus, rubric, "aois-benchmark-reference/1", True,
    )
    if bool(args.addendum) != bool(args.addendum_sha256):
        raise ValueError("Supply an addendum with its independent pin")
    if args.addendum:
        extra_ids, extra_evidence = reference_file(
            args.addendum, args.addendum_sha256, corpus, rubric, "aois-benchmark-addendum/1", False,
        )
        if by_id.keys() & extra_ids.keys() or by_evidence.keys() & extra_evidence.keys():
            raise ValueError("Addendum must contain distinct out-of-reference findings")
        by_id.update(extra_ids)
        by_evidence.update(extra_evidence)
    if args.reviewer_minutes is not None and args.reviewer_minutes < 0:
        raise ValueError("Reviewer minutes must be nonnegative")
    blind_results = {}
    for row in rows:
        token = row["token"]
        directory = run / "blind" / token
        checkpoint_pin = row["checkpoint_sha256"]
        checkpoint = validate_original(directory / "checkpoint.json", checkpoint_pin, token, inputs, corpus, brief)
        original = validate_original(directory / "original.json", row["original_sha256"], token, inputs, corpus, brief)
        blind_results[token] = audit(original, checkpoint, checkpoint_pin, corpus, brief, rubric, by_id, by_evidence)
    # Only aggregate attribution uses arm labels. Candidate decisions above are label-blind.
    by_arm = {arm: [blind_results[row["token"]] for row in rows if row["arm"] == arm] for arm in ARMS}
    report = summarize(by_arm, rubric, brief, args.reviewer_minutes)
    output = fresh(output_path)
    write(output / "private-audit.json", {
        "schema": "aois-benchmark-audit/1", "mode": "simulation", "inputs": inputs,
        "reference_sha256": args.reference_sha256, "addendum_sha256": args.addendum_sha256,
        "blind_results": blind_results, "run_attribution": rows,
    })
    write(output / "aggregate.json", report)
    aggregate_views(output, report)
    return {"mode": "simulation", "scored_originals": len(blind_results), "outputs": 4}
