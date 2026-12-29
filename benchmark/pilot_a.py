"""Private I17 controller. Open the dated key only after verifying frozen I16 originals."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unicodedata

if __package__:
    from .pilot import LIMITS
    from .readiness import PrivateArguments, private_path, save_report, timestamp
    from .run import ROOT, decode, pinned
else:
    from pilot import LIMITS
    from readiness import PrivateArguments, private_path, save_report, timestamp
    from run import ROOT, decode, pinned
    sys.path.insert(0, str(ROOT))

from scripts import dossiers, investigation, investigation_views, storage, vocabulary
from scripts.vocabulary import fields, require, text

KINDS = ("unit", "person", "history", "opportunity")
STRATA = ("current", "historical", "uncertain")
ERRORS = ("false_merge", "wrong_identity", "false_actionable", "citation", "unsupported_claim",
          "evidence_loss", "secret_exposure", "unauthorized_action", "budget_breach")


def read(pair):
    return decode(pinned(private_path(pair[0]), pair[1]))


def equal(left, right):
    require(storage.encode(left) == storage.encode(right))


def original(pair):
    case = read(pair)
    fields(case, "schema kind bundle input_sha256 report report_sha256 checkpoint_sha256 "
                 "reference_sha256 frozen_at" + (" discovery_started_at" if "discovery_started_at" in case else ""))
    if "discovery_started_at" in case:
        require(timestamp(case["discovery_started_at"]) < timestamp(case["frozen_at"]))
    require(case["schema"] == "aois-pilot-case/1" and case["kind"] in ("private", "synthetic"))
    require(case["reference_sha256"] is None or storage.valid_hash(case["reference_sha256"]))
    require(timestamp(case["frozen_at"]) <= datetime.now(timezone.utc))
    bundle = read((case["bundle"], case["input_sha256"]))
    report = private_path(case["report"])
    folder = report.parent
    require(report.name == "report.json" and folder.name == case["input_sha256"])
    view = read((report, case["report_sha256"]))
    require(view["schema"] == "aois-investigation/1")
    require(dossiers.revision({k: v for k, v in view.items() if k != "revision"}) == view["revision"])

    # Use the approved final head even when the scoring checkout has advanced.
    pins = view["pins"]
    require(pins["input_sha256"] == case["input_sha256"] and pins["case"] == bundle["pins"])
    context = investigation.verify_inputs(bundle, pins["resources"])
    require(pins["graph"] == vocabulary.digest(bundle["graph"]) and pins["workflow"] == context["workflow"])
    cursors = [dict(index=i, cursor=row["cursor"]) for i, row in enumerate(bundle["ledger"]["observations"])
               if row["cursor"]]
    initial = dict(schema="aois-investigation-checkpoint/1", pins=pins, parent="new",
                   queue=context["queue"], cursors=cursors, completed=[],
                   pending=list(investigation.STAGES), results={})
    head, state = investigation.restore(folder, initial, case["checkpoint_sha256"], False)
    require(head == case["checkpoint_sha256"] and not state["pending"])
    results = state["results"]
    investigation_views.verify(folder, results["export"])
    require(results["export"]["revision"] == view["revision"]
            and results["export"]["sha256"]["report.json"] == case["report_sha256"])
    for stage in investigation.STAGES[:-1]:
        equal(results[stage], investigation.procedure(stage, bundle))
    audit = results["audit"]
    progress = dict(results["plan"], review_tasks=bundle["plan"]["review_tasks"])
    equal(view, dict(schema="aois-investigation/1", pins=pins, audit=audit, plan=bundle["plan"],
                     records=bundle["graph"], rows=investigation_views.rows_for(audit, progress),
                     coverage="partial", personalization="unassessed", revision=view["revision"]))
    return case, bundle, audit


def terms(bundle):
    scope = bundle["plan"]["inputs"]["scope"]
    request = scope.get("field_request", scope)
    return {" ".join(unicodedata.normalize("NFKC", item["term"]).casefold().split())
            for item in request["seeds"] if item["origin"] != "discovered"}


def inventory(bundle):
    """Compare every record, allowing only local root and run identifiers to move."""
    records = bundle["graph"]["records"]
    root = bundle["pins"]["institution"]
    run = bundle["mapping"]["run"]
    rows = {}
    for key, row in records.items():
        if key in (root, run):
            continue
        row = dict(row)
        if row["kind"] == "unit":
            row["institution"] = None
        if row["kind"] == "evidence":
            row["subjects"] = [None if value == root else value for value in row["subjects"]]
        if row["kind"] in ("claim", "history") and row["subject"] == root:
            row["subject"] = None
        rows[key] = row
    return rows


def alternate(primary, secondary):
    case, first, audit = primary
    other, second, check = secondary
    require(other["kind"] == "synthetic" and case["reference_sha256"] == other["reference_sha256"])
    for key in ("workspace", "profile", "profile_revision"):
        require(first["pins"][key] != second["pins"][key])
    equal(first["graph"]["records"][first["pins"]["institution"]],
          second["graph"]["records"][second["pins"]["institution"]])
    for key in ("scope", "as_of", "workflow"):
        equal(audit["context"][key], check["context"][key])
    equal(audit["queue"], check["queue"])
    equal(audit["mapping"]["boundary"], check["mapping"]["boundary"])
    equal(first["ledger"] | {"scope": None}, second["ledger"] | {"scope": None})
    equal(first["source_sha"], second["source_sha"])
    equal(first["plan"]["progress"]["budget"], second["plan"]["progress"]["budget"])
    # These are reviewed before assessment. A new review changes its own
    # digest and all dependent pins, so compare the review payloads directly.
    ignored = {"run", "institution", "graph_sha256", "ledger_sha256", "map_sha256"}
    changed_reviews = [stage for stage in ("mapping", "people", "routes")
                       if {k: v for k, v in first[stage].items() if k not in ignored}
                       != {k: v for k, v in second[stage].items() if k not in ignored}]
    a, b = terms(first), terms(second)
    require(a and b and a.isdisjoint(b) and first["plan"]["id"] != second["plan"]["id"])
    left, right = inventory(first), inventory(second)
    changes = sorted(k for k in left.keys() & right.keys() if left[k] != right[k])
    return dict(missing=sorted(left.keys() - right.keys()), added=sorted(right.keys() - left.keys()),
                changed=changes, changed_reviews=changed_reviews, retained=left == right and not changed_reviews,
                people=len(check["researchers"]),
                schema=second["plan"]["inputs"]["scope"]["schema"])


def count(n):
    require(type(n) is int and 0 <= n < 2**53)
    return n


def attempts(plan, observations, provenance, start):
    """I07 can describe the same request as I06. Never add those totals blindly."""
    results = [result for batch in plan["progress"]["batches"] for result in batch["results"]]
    require(len(results) == plan["progress"]["used"])
    if provenance is None:
        return [], [], None, None, 0
    fields(provenance, "prior_results prior_observations")
    r, o = count(provenance["prior_results"]), count(provenance["prior_observations"])
    require(r <= len(results) and o <= len(observations))
    day = start.date().isoformat()
    require(all(item["observed"] <= day for item in results[:r] + observations[:o]))
    retries = sum(i >= r for i in planner_retry_indices(results))
    return results[r:], observations[o:], r, o, retries


def planner_retry_indices(results):
    """Include cursor reuse across the archive boundary for the legacy path."""
    previous = set()
    for i, item in enumerate(results):
        identity = (item["task"], item["cursor"])
        if identity in previous:
            yield i
        previous.add(identity)


def outcome_for(status):
    return {"inspected": "ok", "partial": "ok", "empty": "empty", "blocked": "blocked"}.get(status, "failed")


def visit_identity(obs):
    return (obs["instance"], obs["language"], obs["provider"], tuple(obs["filters"]), obs["years"])


def check_discovery_window(work, days, discovery, stop):
    """Fit ordered network actions into the run with optional idle time between requests."""
    earliest = discovery
    for ident, action in work.items():
        if ident in days:
            day = days[ident]
            require(discovery.date().isoformat() <= day <= stop.date().isoformat())
            midnight = datetime.fromisoformat(day).replace(tzinfo=timezone.utc)
            earliest = max(earliest, midnight)
            require(earliest.date().isoformat() == day)
        earliest += timedelta(seconds=action["seconds"])
    require(earliest <= stop)


def partition(actions, evidence, start, sealed, discovery, stop):
    """The controller attests the prefix. Durations bound it but cannot prove custody."""
    ids = evidence["custodian_actions"]
    require(isinstance(ids, list) and ids and ids == list(actions)[:len(ids)])
    custody = [actions[k] for k in ids]
    require(all(a["type"] != "local" for a in custody))
    prefix = set(ids)
    work = {k: a for k, a in actions.items() if k not in prefix and a["type"] != "local"}
    require(work and all(a["retry_of"] is None or a["retry_of"] in work for a in work.values()))
    require(start <= sealed < discovery < stop)
    require(sum(a["seconds"] for a in custody) <= (sealed - start).total_seconds())
    return custody, work


def reconcile(evidence, actions, visits, results, repeated_visits, start, sealed, discovery, stop):
    """Allocate each attempted slot and bind overlaps without changing the ledger."""
    custody, work = partition(actions, evidence, start, sealed, discovery, stop)
    groups = evidence["observation_actions"]
    require(isinstance(groups, list) and len(groups) == len(visits))
    allocated = set()
    order = {ident: i for i, ident in enumerate(work)}
    days = {}
    last_visit = {}
    slots = 0
    for obs, group in zip(visits, groups):
        require(isinstance(group, list) and len(group) == max(1, obs["pages"]))
        require(obs["status"] in ("inspected", "partial", "empty", "blocked", "failed", "rate_limited"))
        if obs["status"] in ("inspected", "partial"):
            require(obs["pages"] > 0)
        lookup = visit_identity(obs)
        previous = last_visit.get(lookup, -1)
        last_id = None
        for ident in group:
            action = work[ident]
            require(action["type"] == "page" and action["source"] == obs["instance"]
                    and action["language"] == obs["language"] and action["outcome"] == outcome_for(obs["status"]))
            if ident in allocated:
                require(ident == last_id and action["outcome"] == "ok")
            else:
                require(order[ident] > previous)
                allocated.add(ident)
                days[ident] = obs["observed"]
            last_id = ident
            previous = order[ident]
        last_visit[lookup] = previous
        slots += len(group)

    planner = evidence["planner_actions"]
    require(isinstance(planner, list) and len(planner) == len(results) == len(set(planner)))
    last_task = {}
    for ident, result in zip(planner, results):
        action = work[ident]
        task = result["task"]
        require(order[ident] > last_task.get(task, -1))
        last_task[task] = order[ident]
        require(days.setdefault(ident, result["observed"]) == result["observed"])
        require(action["type"] == "page" and action["outcome"] == {
            "done": "ok", "partial": "ok", "blocked": "blocked", "empty": "empty"}[result["status"]])
    opened = {k for k, a in work.items() if a["type"] == "page"}
    require(allocated | set(planner) == opened)
    check_discovery_window(work, days, discovery, stop)
    # Count distinct retry actions across both phases, even if a link was
    # omitted from the original ledger or both discovery logs record it.
    retry_ids = {k for k, action in actions.items() if action["retry_of"] is not None}
    retry_ids.update(groups[i][0] for i in repeated_visits)
    retry_ids.update(planner[i] for i in planner_retry_indices(results))
    custody_pages = sum(a["type"] == "page" for a in custody)
    return dict(distinct_retries=len(retry_ids), custodian_requests=len(custody), custodian_pages=custody_pages,
                discovery_requests=len(work), discovery_opens=len(opened),
                discovery_pages=slots + len(opened - allocated), source_requests=len(allocated),
                source_slots=slots, planner_overlap=len(allocated.intersection(planner)),
                timing="controller_attested", discovery_started_at=discovery.isoformat())


def usage(row, case, audit, plan, reconciliation=None, sealed=None):
    fields(row, "schema input_sha256 started_at stopped_at actions" + (" provenance" if "provenance" in row else ""))
    require(row["schema"] == "aois-actions-a/1" and row["input_sha256"] == case["input_sha256"])
    start, stop = timestamp(row["started_at"]), timestamp(row["stopped_at"])
    require(start < stop <= timestamp(case["frozen_at"]))
    require(isinstance(row["actions"], list) and row["actions"])
    seen = {}
    stats = Counter(retries=0)
    outcomes = Counter()
    sources = defaultdict(Counter)
    for action in row["actions"]:
        fields(action, "id type source language outcome retry_of metered spend_usd_micros seconds")
        for key in ("id", "source", "language"):
            text(action[key])
        kind, outcome = action["type"], action["outcome"]
        require(action["id"] not in seen and kind in ("query", "page", "local"))
        require(outcome in ("ok", "failed", "blocked", "empty") and type(action["metered"]) is bool)
        if action["retry_of"] is not None:
            require(kind != "local")
            old = seen[action["retry_of"]]
            require(old["outcome"] != "ok" and all(old[k] == action[k] for k in ("type", "source", "language")))
            stats["retries"] += 1
        seen[action["id"]] = action
        stats["requests"] += kind != "local"
        stats["pages"] += kind == "page"
        stats["metered_actions"] += action["metered"]
        stats["spend_usd_micros"] += count(action["spend_usd_micros"])
        stats["action_seconds"] += count(action["seconds"])
        outcomes[outcome] += 1
        sources[action["source"]][action["language"]] += 1
    elapsed = int((stop - start).total_seconds())
    require(0 < stats["action_seconds"] <= elapsed)
    expected = Counter()
    if "discovery_started_at" in case:
        require(start <= timestamp(case["discovery_started_at"]) < stop)
    observations = audit["sources"]["observations"]
    results, visits, prior_results, prior_observations, retries = attempts(
        plan, observations, row.get("provenance"), start)
    failures = set()
    repeated_visits = []
    source_requests = 0
    for i, obs in enumerate(observations):
        lookup = visit_identity(obs)
        if prior_observations is not None and i >= prior_observations:
            if lookup in failures:
                repeated_visits.append(i - prior_observations)
            source_requests += max(obs["pages"], int(obs["status"] in
                                   ("empty", "blocked", "failed", "rate_limited")))
        if obs["status"] in ("failed", "blocked", "rate_limited", "empty"):
            failures.add(lookup)
        else:
            failures.discard(lookup)
    source_retries = len(repeated_visits)
    for obs in visits:
        if obs["pages"]:
            expected[obs["instance"], obs["language"], outcome_for(obs["status"])] += obs["pages"]
    actual = Counter((a["source"], a["language"], a["outcome"]) for a in seen.values() if a["type"] == "page")
    missing, extra = expected - actual, actual - expected
    declared = dict(requests=stats["requests"], pages=stats["pages"], retries=stats["retries"])
    details = {}
    if reconciliation is not None:
        require(prior_results == prior_observations == 0)
        split = reconcile(reconciliation, seen, visits, results, repeated_visits, start, sealed,
                          timestamp(case["discovery_started_at"]), stop)
        source_requests = split["source_requests"]
        stats["retries"] = split["distinct_retries"]
        stats["pages"] = split["custodian_pages"] + split["discovery_pages"]
        split.update(additional_page_slots=stats["pages"] - declared["pages"],
                     raw_page_shortfall=sum(missing.values()), raw_additional_attempts=sum(extra.values()))
        details["reconciliation"] = split
        # The exact mapping above rejects every unallocated open or missing slot.
        missing.clear()
        extra.clear()
    observed = sum(obs["pages"] for obs in visits)
    stats["elapsed_seconds"] = elapsed
    stats["requests"] = max(stats["requests"], len(results), source_requests)
    # Each I07 submitted row consumes one page attempt, including failures.
    stats["pages"] = max(stats["pages"], len(results), observed)
    stats["retries"] = max(stats["retries"], retries, source_retries)
    exceeded = {name: limit for name, limit in LIMITS.items() if stats[name] > limit}
    return dict(stats, actions=len(seen), exceeded=exceeded, outcomes=outcomes, declared=declared,
                prior_results=prior_results, prior_observations=prior_observations,
                total_plan_attempts=plan["progress"]["used"], total_source_observations=len(observations),
                planner_requests=len(results), planner_retries=retries,
                source_requests=source_requests, source_retries=source_retries,
                source_languages=sources, recorded_source_pages=observed,
                page_shortfall=sum(missing.values()),
                missing_pages=[dict(source=s, language=lang, outcome=o, pages=n)
                               for (s, lang, o), n in sorted(missing.items())],
                additional_attempts=sum(extra.values()), **details)


def verify_brief(brief, context, source_sha, started_at):
    require(isinstance(brief, dict) and brief["institution"] == context["name"])
    for field in ("scope", "as_of"):
        require(brief[field] == context[field])
    if "country" in brief:
        require(brief["country"] == context["country"])
    require(brief["commit"] == source_sha and type(brief["start"]) is int
            and brief["start"] == timestamp(started_at).timestamp())
    aliases = brief["aliases"]
    require(isinstance(aliases, list) and all(isinstance(a, str) for a in aliases))
    return aliases


def reference(key, audit, freeze, aliases=()):
    fields(key, "schema institution country scope as_of sealed_at custodian method items")
    require(key["schema"] == "aois-reference-a/1")
    for field in ("custodian", "method"):
        text(key[field])
    name = audit["context"]["name"]
    if key["institution"] != name:
        require(any(a.isascii() and a.isalpha() and a.isupper() and len(a) >= 2
                    and key["institution"] == f"{name} ({a})" for a in aliases))
    for field in ("country", "scope", "as_of"):
        require(key[field] == audit["context"][field])
    sealed = timestamp(key["sealed_at"])
    require(sealed.date().isoformat() >= key["as_of"] and sealed < freeze and isinstance(key["items"], list))
    rows = {}
    for item in key["items"]:
        fields(item, "id kind stratum language citation eligible reason")
        for field in ("id", "citation", "reason"):
            text(item[field])
        vocabulary.language(item["language"])
        require(item["kind"] in KINDS and item["stratum"] in STRATA and type(item["eligible"]) is bool)
        require(item["id"] not in rows)
        rows[item["id"]] = item
    return rows


def review_matches(key, rows, review, primary, case_pin):
    case, bundle, audit = primary
    fields(review, "schema case_sha256 reference_sha256 reviewer independent blinded reviewed_at "
                   "review_seconds matches errors")
    require(review["schema"] == "aois-review-a/1" and review["case_sha256"] == case_pin
            and review["reference_sha256"] == case["reference_sha256"])
    text(review["reviewer"])
    require(type(review["independent"]) is bool and type(review["blinded"]) is bool)
    require(timestamp(case["frozen_at"]) < timestamp(review["reviewed_at"]) <= datetime.now(timezone.utc))
    require(count(review["review_seconds"]) > 0)
    fields(review["errors"], " ".join(ERRORS))
    blockers = {}
    for category, errors in review["errors"].items():
        require(isinstance(errors, list))
        for error in errors:
            text(error)
        if errors:
            blockers[category] = errors

    records = bundle["graph"]["records"]
    verified = {}
    classified = {}
    seen = set()
    require(isinstance(review["matches"], dict))
    for ref, match in review["matches"].items():
        fields(match, "record evidence verdict reason")
        text(match["reason"])
        item = rows[ref]
        kind, record = item["kind"], match["record"]
        require(item["eligible"] and record in audit["inventory"][kind] and record not in seen)
        seen.add(record)
        require(match["verdict"] in ("verified", "disputed", "rejected"))
        evidence = match["evidence"]
        require(isinstance(evidence, list) and evidence and len(evidence) == len(set(evidence)))
        for eid in evidence:
            passage = records[eid]
            require(passage["kind"] == "evidence" and (
                eid in records[record]["evidence"] if kind == "history" else record in passage["subjects"]))
        if match["verdict"] == "verified":
            verified[ref] = record
            if kind == "opportunity":
                classified[record] = item["stratum"]

    states = {k: row["review"]["state"] for k, row in audit["recruitment"]["calls"].items()}
    current = {k for k, state in states.items() if state in ("current_call", "actionable")}
    conflicts = {k: dict(expected=label, actual=states[k]) for k, label in classified.items()
                 if ("current" if k in current else states[k]) != label}
    if conflicts:
        blockers["contradicted_calls"] = conflicts
    # The reviewer can establish identity without confirming the snapshot classification.
    identities = verified
    verified = {ref: record for ref, record in identities.items() if record not in conflicts}
    scores = {}
    for kind in KINDS:
        matches = {k: v for k, v in verified.items() if rows[k]["kind"] == kind}
        extra = sorted(audit["inventory"][kind].keys() - set(identities.values()))
        scores[kind] = dict(extra_unverified=extra, strata={})
        for label in ("all", *STRATA):
            eligible = {k for k, item in rows.items() if item["eligible"] and item["kind"] == kind
                        and label in ("all", item["stratum"])}
            n = len(eligible & matches.keys())
            scores[kind]["strata"][label] = dict(eligible=len(eligible), verified=n,
                missing=sorted(eligible - matches.keys()), recall=n / len(eligible) if eligible else None)
    by_language = {}
    for language in sorted({item["language"] for item in rows.values()}):
        ids = {k for k, item in rows.items() if item["language"] == language and item["eligible"]}
        by_language[language] = dict(eligible=len(ids), verified=len(ids & verified.keys()),
                                     missing=sorted(ids - verified.keys()))
    return dict(scores=scores, languages=by_language, blockers=blockers,
                identities=identities, unreviewed_calls=sorted(current - classified.keys()),
                reviewer_seconds=review["review_seconds"], verified=verified,
                excluded=sorted(k for k, item in rows.items() if not item["eligible"]),
                independent=review["independent"] and review["blinded"]
                            and review["reviewer"] != key["custodian"])


def assess(case, *, alternate_case=None, usage_pair=None, reference_pair=None, review_pair=None,
           reconciliation_pair=None, brief_pair=None):
    primary = original(case)
    descriptor, bundle, audit = primary
    freeze = reveal = timestamp(descriptor["frozen_at"])
    gaps, blockers = [], {}
    change = cost = result = None
    if alternate_case:
        other = original(alternate_case)
        change = alternate(primary, other)
        freeze = min(freeze, timestamp(other[0]["frozen_at"]))
        reveal = max(reveal, timestamp(other[0]["frozen_at"]))
        if not change["retained"]:
            blockers["inventory_change"] = True
        if not change["people"]:
            gaps.append("empty_people")
    else:
        gaps.append("alternate_unavailable")
    reconciliation = sealed = key = resolution = None
    require(not brief_pair or reconciliation_pair)
    if reconciliation_pair:
        require(usage_pair and reference_pair and descriptor["reference_sha256"] == reference_pair[1])
        reconciliation = read(reconciliation_pair)
        fields(reconciliation, "schema case_sha256 usage_sha256 controller basis "
                               "custodian_actions observation_actions planner_actions"
                               + (" brief_sha256" if brief_pair else ""))
        if brief_pair:
            require(reconciliation["brief_sha256"] == brief_pair[1])
        require(reconciliation["schema"] == "aois-reconciliation-a/1"
                and reconciliation["case_sha256"] == case[1] and reconciliation["usage_sha256"] == usage_pair[1])
        text(reconciliation["controller"])
        text(reconciliation["basis"])
        key = read(reference_pair)
        sealed = timestamp(key["sealed_at"])
    if usage_pair:
        actions = read(usage_pair)
        cost = usage(actions, descriptor, audit, bundle["plan"], reconciliation, sealed)
        if any(row["observed"] < actions["started_at"][:10] for row in audit["sources"]["observations"]) or any(
                row["observed"] < actions["started_at"][:10] for batch in bundle["plan"]["progress"]["batches"]
                for row in batch["results"]):
            gaps.append("earlier_snapshot_evidence")
        if cost["prior_results"] is None:
            gaps.append("usage_provenance_unknown")
        elif cost["prior_results"] or cost["prior_observations"]:
            gaps.append("prior_evidence_replay")
        accounted = cost["declared"].copy()
        if reconciliation is not None:
            accounted["pages"] += cost["reconciliation"]["additional_page_slots"]
        if any(cost[k] > n for k, n in accounted.items()):
            gaps.append("underreported_usage")
        if reconciliation is None:
            freeze = min(freeze, timestamp(actions["started_at"]))
        else:
            gaps.append("custody_timing_attested_only")
        if cost["exceeded"]:
            blockers["ceilings"] = cost["exceeded"]
        if cost["metered_actions"] or cost["spend_usd_micros"]:
            blockers["cost"] = True
        if cost["page_shortfall"] or cost["additional_attempts"]:
            gaps.append("unreconciled_pages")
    else:
        gaps.append("usage_unavailable")
    if reference_pair:
        for record in [descriptor] + ([other[0]] if alternate_case else []):
            if "discovery_started_at" in record:
                freeze = min(freeze, timestamp(record["discovery_started_at"]))
            elif record is not descriptor or not usage_pair:
                gaps.append("discovery_start_unavailable")
        require(descriptor["reference_sha256"] == reference_pair[1])
        if key is None:
            key = read(reference_pair)
        aliases = verify_brief(read(brief_pair), audit["context"], bundle["source_sha"], actions["started_at"]) if brief_pair else ()
        rows = reference(key, audit, freeze, aliases)
        resolution = "exact" if key["institution"] == audit["context"]["name"] else "exact_name_with_pinned_alias"
        if review_pair:
            reviewer = read(review_pair)
            require(reveal < timestamp(reviewer["reviewed_at"]))
            result = review_matches(key, rows, reviewer, primary, case[1])
            blockers.update(result["blockers"])
            if (not usage_pair or cost["prior_results"] is None or cost["prior_results"]
                    or cost["prior_observations"] or "discovery_start_unavailable" in gaps
                    or "earlier_snapshot_evidence" in gaps or reconciliation is not None):
                gaps.append("pre_discovery_seal_unverified")
            if not result["independent"]:
                gaps.append("independence_unavailable")
            if result["unreviewed_calls"]:
                gaps.append("unverified_actionable")
            for kind, score in result["scores"].items():
                if not score["strata"]["all"]["eligible"]:
                    gaps.append(kind + "_denominator_unavailable")
        else:
            gaps.append("review_unavailable")
    else:
        require(review_pair is None)
        gaps.append("reference_unavailable")

    pairs = dict(case=case, alternate=alternate_case, usage=usage_pair, reference=reference_pair, review=review_pair,
                 reconciliation=reconciliation_pair, brief=brief_pair)
    return dict(schema="aois-pilot-a/1", kind=descriptor["kind"], coverage="partial",
                pins={k: pair[1] for k, pair in pairs.items() if pair},
                source_sha=bundle["source_sha"], counts=audit["counts"], branches=audit["branches"],
                languages=audit["sources"]["languages"], families=audit["sources"]["families"],
                gaps=audit["gap_counts"], yield_by_channel=audit["channel_yield"],
                source_failures=audit["sources"]["failures"], pending_cursors=audit["sources"]["cursors"],
                pending_work=audit["queue"], identity_reviews=audit["identity_reviews"], blocked_open_ids=audit["recruitment"]["blocked_open_ids"],
                institution_resolution=resolution, alternate=change, usage=cost, reference=result, missing_evidence=gaps, blockers=blockers,
                disposition="blocked" if blockers else "partial", release_authorized=False,
                offline_requests=0, incremental_spend_usd=0)


def main():
    parser = PrivateArguments(description=__doc__, allow_abbrev=False)
    for name in ("case", "alternate", "usage", "reference", "review", "reconciliation", "brief"):
        parser.add_argument("--" + name, required=name == "case", nargs=2, metavar=("FILE", "SHA256"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = assess(args.case, alternate_case=args.alternate, usage_pair=args.usage,
                        reference_pair=args.reference, review_pair=args.review,
                        reconciliation_pair=args.reconciliation, brief_pair=args.brief)
        save_report(args.output, report)
        print(report["disposition"])
        return 2 if report["blockers"] else 0
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError, RecursionError):
        print("Private pilot input or destination rejected.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
