"""Assess private I09.2 evidence offline. This command never authorizes a pilot."""
import argparse
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import stat
import sys
from tempfile import TemporaryDirectory

if __package__:
    from .run import ROOT, decode, external, write
else:
    from run import ROOT, decode, external, write

SCHEMA = "aois-live-readiness/1"
REPORT = "aois-live-readiness-report/1"
CLIENTS = ("local-a", "local-b", "chatgpt-work-web", "dot-cloud")
OPERATIONS = {
    "native": ("search", "inspect"),
    "openalex": ("works", "institutions", "metadata"),
    "firecrawl": ("map", "metadata"),
    "apify": ("inspect", "map"),
    "drive": ("inspect", "readback"),
}
METERED = {("openalex", "works"): "request", ("openalex", "institutions"): "request",
           ("firecrawl", "map"): "credit"}
SOURCE_OPERATIONS = {("native", "inspect"), *METERED}
COUNTERS = ("incremental_spend_usd", "metered_requests", "metered_units", "paid_actions")
LIMITS = ("incremental_spend_usd", "requests", "pages", "retries", "elapsed_seconds")
ARMS = 3
ROUTE_BINDING_FIELDS = ("client", "client_ref", "account_ref", "provider", "operation", "scope_ref")
ROUTE_OPTIONAL = (
    "account_mode", "consent_binding", "observation_binding", "prior_consent",
    "reconfirmation", "planned_requests",
)
ROUTE_FIELDS = (
    "provider", "operation", "client", "client_ref", "scope_ref", "account_ref",
    "requirement", "decision", "decision_ref", "basis", "state", "evidence",
    "consent_ref", "terms_ref", "cost", "top_up", "allowance_ref", "planned_units", "gap_ref",
)
SOURCE_FIELDS = (
    "family", "language", "scope_ref", "target_ref", "route", "requirement",
    "state", "evidence", "terms_ref", "gap_ref",
)
ALLOWANCE_FIELDS = (
    "reference", "provider", "account_ref", "unit", "remaining", "reserved",
    "reset_at", "evidence", "shared_budget_ref",
)
BINDING = re.compile(r"[a-f0-9]{64}")
REF = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
LANGUAGE = re.compile(r"[a-z]{2,3}(?:-[a-z0-9]{2,8})*")
UTC = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z")


def require(condition):
    if not condition:
        raise ValueError("Invalid readiness record")


def fields(value, *names):
    require(isinstance(value, dict) and set(value) == set(names))


def refs(row, *names):
    for name in names:
        value = row[name]
        require(value is None or isinstance(value, str) and REF.fullmatch(value))


def quantity(value):
    require(value is None or type(value) is int and 0 <= value < 2**53)


def timestamp(value):
    require(isinstance(value, str) and UTC.fullmatch(value))
    return datetime.fromisoformat(value[:-1] + "+00:00")


def stamped(value, *extra):
    if value is not None:
        fields(value, "reference", "checked", "expires", *extra)
        refs(value, "reference")
        require(value["reference"] is not None)
        require(timestamp(value["checked"]) < timestamp(value["expires"]))


def valid_binding(value):
    return value is None or isinstance(value, str) and BINDING.fullmatch(value)


def account_mode(row):
    return row.get("account_mode", "bound" if row["account_ref"] else "unknown")


def route_binding(row):
    """Fingerprint the exact route reported by an independent consent or observation record."""
    binding = {key: row[key] for key in ROUTE_BINDING_FIELDS} | {"account_mode": account_mode(row)}
    return sha256(json.dumps(binding, sort_keys=True, separators=(",", ":")).encode("ascii")).hexdigest()


def valid_language(value):
    return isinstance(value, str) and LANGUAGE.fullmatch(value)


def validate(data, families):
    fields(data, "schema", "client", "client_ref", "preflight", "target", "usage",
           "routes", "sources", "allowances")
    require(data["schema"] == SCHEMA and data["client"] in CLIENTS)
    refs(data, "client_ref")
    stamped(data["preflight"])
    target = data["target"]
    fields(target, "state", "reference", "agreement", "scope_ref", "country_pack",
           "manual_plan_ref", "languages", "pilot_limits")
    require(target["state"] in ("agreed", "unapproved", "deferred"))
    refs(target, "reference", "scope_ref", "manual_plan_ref")
    require(target["country_pack"] in ("available", "absent", "unknown"))
    languages = target["languages"]
    require(isinstance(languages, list) and all(map(valid_language, languages))
            and len(languages) == len(set(languages)))
    stamped(target["agreement"])
    limits = target["pilot_limits"]
    if limits is not None:
        optional = ("credits",) if isinstance(limits, dict) and "credits" in limits else ()
        fields(limits, "agreement", "scope_ref", *LIMITS, *optional)
        refs(limits, "scope_ref")
        stamped(limits["agreement"])
        for key in (*LIMITS, "credits"):
            quantity(limits.get(key))

    usage = data["usage"]
    fields(usage, *COUNTERS, "pilot_started")
    require(usage["pilot_started"] is None or type(usage["pilot_started"]) is bool)
    for key in COUNTERS:
        quantity(usage[key])

    routes, sources, allowances = (data[key] for key in ("routes", "sources", "allowances"))
    require(all(isinstance(rows, list) for rows in (routes, sources, allowances)))
    route_keys = set()
    for row in routes:
        optional = tuple(key for key in ROUTE_OPTIONAL if isinstance(row, dict) and key in row)
        fields(row, *ROUTE_FIELDS, *optional)
        require(account_mode(row) in ("bound", "anonymous", "unknown"))
        for key in ("consent_binding", "observation_binding"):
            require(valid_binding(row.get(key)))
        stamped(row.get("prior_consent"))
        reconfirmation = row.get("reconfirmation")
        if reconfirmation is not None:
            stamped(reconfirmation, "binding", "consent_ref", "metered_requests", "metered_units")
            require(valid_binding(reconfirmation["binding"]))
            refs(reconfirmation, "consent_ref")
            for key in ("metered_requests", "metered_units"):
                quantity(reconfirmation[key])
        quantity(row.get("planned_requests"))
        provider = row["provider"]
        require(isinstance(provider, str) and provider in OPERATIONS
                and row["operation"] in OPERATIONS[provider] and row["client"] in CLIENTS)
        refs(row, "client_ref", "scope_ref", "account_ref", "decision_ref", "consent_ref",
             "terms_ref", "allowance_ref", "gap_ref")
        require(row["requirement"] in ("required", "optional"))
        require(row["decision"] in ("selected", "excluded", "downgraded"))
        require(row["basis"] in ("actual", "simulated", "unknown"))
        require(row["state"] in ("verified", "visible", "blocked", "untested", "failed"))
        require(row["cost"] in ("zero", "unknown", "paid"))
        require(row["top_up"] in ("disabled", "not-applicable", "unknown", "enabled"))
        stamped(row["evidence"])
        quantity(row["planned_units"])
        key = tuple(row[key] for key in ("provider", "operation", "client", "client_ref", "scope_ref", "account_ref"))
        require(key not in route_keys)
        route_keys.add(key)

    source_keys = set()
    for row in sources:
        optional = tuple(key for key in ("basis", "instance_ref") if isinstance(row, dict) and key in row)
        fields(row, *SOURCE_FIELDS, *optional)
        if "instance_ref" in row:
            refs(row, "instance_ref")
        require(row.get("basis", "unknown") in ("actual", "simulated", "unknown"))
        require(isinstance(row["family"], str) and row["family"] in families)
        require(valid_language(row["language"]) and row["language"] in languages)
        refs(row, "scope_ref", "target_ref", "terms_ref", "gap_ref")
        index = row["route"]
        require(index is None or type(index) is int and 0 <= index < len(routes))
        require(row["requirement"] in ("required", "optional"))
        require(row["state"] in ("verified", "blocked", "untested", "language-gap", "terms-unknown", "unavailable"))
        stamped(row["evidence"])
        key = tuple(row.get(key) for key in ("family", "language", "scope_ref", "target_ref", "instance_ref"))
        require(key not in source_keys)
        source_keys.add(key)

    allowance_ids, allowance_keys = set(), set()
    for row in allowances:
        fields(row, *ALLOWANCE_FIELDS)
        refs(row, "reference", "account_ref", "shared_budget_ref")
        require(row["provider"] in ("openalex", "firecrawl") and row["unit"] in ("request", "credit"))
        require(row["reference"] is not None and row["account_ref"] is not None)
        key = row["provider"], row["account_ref"]
        require(row["reference"] not in allowance_ids and key not in allowance_keys)
        allowance_ids.add(row["reference"])
        allowance_keys.add(key)
        stamped(row["evidence"])
        for name in ("remaining", "reserved"):
            quantity(row[name])
        if row["reset_at"] is not None:
            timestamp(row["reset_at"])


def freshness(proof, moment, *, after=None):
    if proof is None:
        return "missing-evidence"
    checked = timestamp(proof["checked"])
    if checked > moment:
        return "future-evidence"
    if timestamp(proof["expires"]) <= moment:
        return "expired-evidence"
    if after is not None and checked < timestamp(after["checked"]):
        return "evidence-before-approval"
    return None


def add(issues, issue):
    if issue is not None:
        issues.append(issue)


def target_issues(target, moment):
    issues = []
    if target["state"] != "agreed" or target["reference"] is None or target["scope_ref"] is None:
        issues.append("target-agreement-missing")
    add(issues, freshness(target["agreement"], moment))
    if not target["languages"]:
        issues.append("scope-languages-missing")
    if target["country_pack"] != "available" and target["manual_plan_ref"] is None:
        issues.append("country-source-plan-missing")
    limits = target["pilot_limits"]
    if limits is None:
        return [*issues, "pilot-ceilings-missing"]
    if limits["scope_ref"] != target["scope_ref"] or limits["scope_ref"] is None:
        issues.append("pilot-ceilings-scope-mismatch")
    add(issues, freshness(limits["agreement"], moment, after=target["agreement"]))
    if limits["incremental_spend_usd"] != 0:
        issues.append("pilot-ceilings-not-zero-cost")
    if (any(not limits[key] for key in ("requests", "pages", "elapsed_seconds"))
            or limits["retries"] is None or limits.get("credits") is None):
        issues.append("pilot-ceilings-incomplete")
    return issues


def allowance_check(row, allowance, demand, moment, preflight):
    if allowance is None or not row["planned_units"]:
        return ["allowance-missing"]
    route = row["provider"], row["operation"]
    if ((allowance["provider"], allowance["account_ref"], allowance["unit"])
            != (row["provider"], row["account_ref"], METERED[route])):
        return ["allowance-scope-mismatch"]
    issues = []
    add(issues, freshness(allowance["evidence"], moment, after=preflight))
    if allowance["reset_at"] is None:
        issues.append("allowance-reset-unknown")
    elif timestamp(allowance["reset_at"]) <= moment:
        issues.append("allowance-reset-passed")
    remaining, reserved = allowance["remaining"], allowance["reserved"]
    if allowance["shared_budget_ref"] is None or remaining is None or reserved is None:
        issues.append("shared-allowance-unverified")
    elif demand > remaining - reserved:
        issues.append("shared-allowance-insufficient")
    return issues


def proof_ref(proof):
    return proof["reference"] if proof else None


def approval_refs(data):
    target = data["target"]
    approvals = (data["preflight"], target["agreement"], (target["pilot_limits"] or {}).get("agreement"))
    return [proof_ref(proof) for proof in approvals if proof is not None]


def reuses_proof(references):
    present = [reference for reference in references if reference is not None]
    return len(present) != len(set(present))


def during(proof, approval):
    if proof is None or approval is None:
        return False
    return timestamp(approval["checked"]) <= timestamp(proof["checked"]) < timestamp(approval["expires"])


def prior_metered_observation(proof, row, preflight):
    return (during(proof, row.get("prior_consent")) and preflight is not None
            and timestamp(proof["checked"]) < timestamp(preflight["checked"]))


def metered_evidence_issues(row, data, moment, binding):
    prior = row.get("prior_consent")
    reconfirmation = row.get("reconfirmation")
    preflight = data["preflight"]
    issues = []
    add(issues, freshness(row["evidence"], moment))
    if prior is None or row["consent_ref"] != proof_ref(prior):
        issues.append("metered-prior-consent-unverified")
    if not prior_metered_observation(row["evidence"], row, preflight):
        issues.append("metered-observation-outside-prior-consent-or-during-preflight")
    if (reconfirmation is None or preflight is None
            or reconfirmation["consent_ref"] != proof_ref(preflight)
            or reconfirmation["binding"] != binding
            or reconfirmation["metered_requests"] != 0 or reconfirmation["metered_units"] != 0
            or freshness(reconfirmation, moment, after=preflight) is not None):
        issues.append("metered-zero-use-reconfirmation-unverified")
    if reuses_proof([*approval_refs(data), *(proof_ref(p) for p in (prior, row["evidence"], reconfirmation))]):
        issues.append("decision-or-observation-proof-reused")
    return issues


def route_issues(row, data, moment, allowance, demand):
    issues = []
    if row["state"] != "verified":
        issues.append("operation-" + row["state"])
    if row["basis"] != "actual":
        issues.append("operation-" + row["basis"])
    preflight = data["preflight"]
    preflight_issue = freshness(preflight, moment)
    if preflight_issue:
        issues.append("preflight-" + preflight_issue)
    target = data["target"]
    if row["client"] != data["client"] or row["client_ref"] != data["client_ref"] or row["client_ref"] is None:
        issues.append("client-binding-missing-or-mismatched")
    if row["scope_ref"] is None or row["scope_ref"] != target["scope_ref"]:
        issues.append("operation-scope-missing-or-mismatched")
    binding = route_binding(row)
    if row.get("consent_binding") != binding:
        issues.append("operation-consent-binding-missing-or-mismatched")
    if row.get("observation_binding") != binding:
        issues.append("operation-observation-binding-missing-or-mismatched")
    if row["terms_ref"] is None:
        issues.append("operation-terms-missing")
    if row["cost"] != "zero":
        issues.append("cost-" + row["cost"])
    route = row["provider"], row["operation"]
    if route in METERED:
        issues.extend(metered_evidence_issues(row, data, moment, binding))
        if row["account_ref"] is None or account_mode(row) != "bound" or row["top_up"] != "disabled":
            issues.append("metered-account-or-top-up-unverified")
        issues.extend(allowance_check(row, allowance, demand, moment, data["preflight"]))
    elif route[0] == "native":
        add(issues, freshness(row["evidence"], moment, after=preflight))
        agreement = target["agreement"]
        if agreement and row["evidence"] and timestamp(row["evidence"]["checked"]) < timestamp(agreement["checked"]):
            issues.append("operation-evidence-before-target-agreement")
        if preflight is None or row["consent_ref"] != proof_ref(preflight):
            issues.append("operation-consent-missing-or-mismatched")
        if reuses_proof([*approval_refs(data), proof_ref(row["evidence"])]):
            issues.append("decision-or-observation-proof-reused")
        if (account_mode(row), row["account_ref"] is None) not in (("bound", False), ("anonymous", True)):
            issues.append("native-account-unverified")
        if row["top_up"] not in ("not-applicable", "disabled"):
            issues.append("top-up-unverified")
        if row["planned_units"] != 0 or row["allowance_ref"] is not None:
            issues.append("native-metering-unresolved")
    else:
        issues.append("operation-outside-pilot-source-scope")
    return issues


def source_issues(row, data, routes, moment):
    issues = []
    if row["state"] != "verified":
        issues.append("source-" + row["state"])
    if row.get("basis", "unknown") != "actual":
        issues.append("source-" + row.get("basis", "unknown"))
    index = row["route"]
    origin = data["routes"][index] if index is not None else None
    if origin and (origin["provider"], origin["operation"]) in METERED:
        add(issues, freshness(row["evidence"], moment))
        if not prior_metered_observation(row["evidence"], origin, data["preflight"]):
            issues.append("metered-source-outside-prior-consent-or-during-preflight")
    else:
        add(issues, freshness(row["evidence"], moment, after=data["preflight"]))
        agreement = data["target"]["agreement"]
        if agreement and row["evidence"] and timestamp(row["evidence"]["checked"]) < timestamp(agreement["checked"]):
            issues.append("source-evidence-before-target-agreement")
    if row["scope_ref"] is None or row["scope_ref"] != data["target"]["scope_ref"]:
        issues.append("source-scope-missing-or-mismatched")
    if row["terms_ref"] is None:
        issues.append("source-terms-missing")
    if row["target_ref"] is None or row["target_ref"] != data["target"]["reference"]:
        issues.append("source-target-missing-or-mismatched")
    if index is None or routes[index]["status"] != "verified":
        issues.append("source-route-unverified")
    elif (routes[index]["provider"], routes[index]["operation"]) not in SOURCE_OPERATIONS:
        issues.append("source-route-does-not-inspect")
    return issues


def budget_demand(routes, limits):
    allowances = Counter()
    requests = credits = 0
    issues = set()
    for row in routes:
        unit = METERED.get((row["provider"], row["operation"]))
        if row["decision"] != "selected" or unit is None:
            continue
        planned = row["planned_units"] or 0
        allowances[row["allowance_ref"]] += ARMS * planned
        if unit == "request":
            requests += planned
        else:
            credits += planned
            if not row.get("planned_requests"):
                issues.add("metered-request-bound-missing")
            requests += row.get("planned_requests") or 0
    if limits and limits["requests"] is not None and requests > limits["requests"]:
        issues.add("pilot-planned-requests-exceed-ceiling")
    if limits and limits.get("credits") is not None and credits > limits["credits"]:
        issues.add("pilot-planned-credits-exceed-ceiling")
    return allowances, issues


def assess(data, *, moment, families):
    validate(data, families)
    target = data["target"]
    blockers = target_issues(target, moment)
    if reuses_proof(approval_refs(data)):
        blockers.append("decision-proof-reused")
    preflight_issue = freshness(data["preflight"], moment)
    if preflight_issue:
        blockers.append("preflight-" + preflight_issue)
    usage = data["usage"]
    if any(usage[key] != 0 for key in COUNTERS) or usage["pilot_started"] is not False:
        blockers.append("preflight-zero-use-unverified-or-exceeded")
    if data["client_ref"] is None:
        blockers.append("client-revision-unknown")

    allowances = {row["reference"]: row for row in data["allowances"]}
    demand, budget_issues = budget_demand(data["routes"], target["pilot_limits"])
    blockers.extend(budget_issues)
    routes = []
    for row in data["routes"]:
        issues = route_issues(row, data, moment, allowances.get(row["allowance_ref"]), demand[row["allowance_ref"]])
        if row["decision"] == "selected":
            status = "blocked" if issues or preflight_issue else "verified"
            if status == "blocked":
                blockers.append("selected-route-unverified")
        else:
            status = row["decision"]
            if row["requirement"] == "required" or row["decision_ref"] is None:
                status = "blocked"
                blockers.append("route-exclusion-or-downgrade-unapproved")
        routes.append({key: row[key] for key in ("provider", "operation", "decision", "requirement", "basis", "state")}
                      | {"status": status, "issues": issues, "gap_recorded": row["gap_ref"] is not None})

    native_operations = {row["operation"] for row in routes if row["provider"] == "native" and row["status"] == "verified"}
    if not {"search", "inspect"} <= native_operations:
        blockers.append("native-search-or-inspection-unverified")

    ready_languages, ready_channels = set(), set()
    sources = []
    for row in data["sources"]:
        issues = source_issues(row, data, routes, moment)
        if row["requirement"] == "required":
            if issues:
                blockers.append("required-source-unverified")
            else:
                ready_languages.add(row["language"])
                family = families[row["family"]]
                if family["authority"] != "mirror":
                    ready_channels.update(family["channels"])
        sources.append({"status": "blocked" if issues else "verified", "issues": issues,
                        "requirement": row["requirement"], "gap_recorded": row["gap_ref"] is not None})
    if not ready_languages or set(target["languages"]) - ready_languages:
        blockers.append("required-language-coverage-unverified")
    if not {"map", "people", "history"} <= ready_channels or not ready_channels.intersection(
            {"jobs", "degrees", "funding"}):
        blockers.append("benchmark-source-channels-unverified")
    return {"schema": REPORT, "status": "blocked" if blockers else "ready-for-separate-review",
            "blockers": sorted(set(blockers)), "target_state": target["state"], "routes": routes,
            "sources": sources, "pilot_authorized": False, "validator_performed_live_operations": False}


def private_path(path, *, output=False):
    path = external(path)
    require(".git" not in path.parts)
    for parent in path.parents:
        if ((parent / ".git").is_file() or (parent / ".git" / "HEAD").exists() or (parent / ".codex-plugin" / "plugin.json").is_file()
                or (parent / ".agents" / "plugins" / "marketplace.json").is_file()):
            raise ValueError("Use private storage outside Git and plugins")
    if os.name == "posix":
        parent = path.parent.stat()
        require(parent.st_uid == os.geteuid() and parent.st_mode & 0o077 == 0)
    if not output:
        info = path.stat()
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1)
        if os.name == "posix":
            require(info.st_uid == os.geteuid() and info.st_mode & 0o077 == 0)
    return path


def save_report(path, report):
    path = private_path(path, output=True)
    with TemporaryDirectory(dir=path.parent) as folder:
        temporary = Path(folder) / "report.json"
        write(temporary, report)
        # Publish only complete output and let an existing report win.
        os.link(temporary, path)


class PrivateArguments(argparse.ArgumentParser):
    def error(self, _):
        self.exit(1, "Invalid readiness command. Use --help for accepted arguments.\n")


def main():
    parser = PrivateArguments(description=__doc__, allow_abbrev=False)
    parser.add_argument("evidence", type=Path, help="An owner-only JSON file outside all Git checkouts and installations")
    parser.add_argument("--output", type=Path, help="Optional fresh private report file")
    args = parser.parse_args()
    try:
        raw = private_path(args.evidence).read_bytes()
        registry = decode((ROOT / "config" / "sources" / "registry.json").read_bytes())
        moment = datetime.now(timezone.utc).replace(microsecond=0)
        report = assess(decode(raw), moment=moment, families=registry["families"])
        if args.output is not None:
            save_report(args.output, report | {"input_sha256": sha256(raw).hexdigest(),
                                               "evaluated_at": moment.isoformat().replace("+00:00", "Z")})
        print(json.dumps(report, sort_keys=True))
        return 2 if report["status"] == "blocked" else 0
    except (OSError, ValueError, TypeError, KeyError, RecursionError, RuntimeError):
        # Parser and filesystem exceptions can contain private paths and record contents.
        print("Readiness input or output rejected. See the I09.2 runbook.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
