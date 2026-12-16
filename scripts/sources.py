"""Offline source registry and coverage ledger. No network or provider execution."""
from collections import Counter
from datetime import date
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

if __package__:
    from .aois import ROOT, create, invalid_number, load, unique_fields
    from .readiness import FOLLOW_UP, SURFACES
    from .vocabulary import digest
else:
    from aois import ROOT, create, invalid_number, load, unique_fields
    from readiness import FOLLOW_UP, SURFACES
    from vocabulary import digest


ROUTES = {"doctoral", "joint", "masters", "research", "teaching", "funding", "visiting", "career"}
AUTHORITY = {
    "structure": "issuer", "directory": "issuer", "lab": "issuer", "cris": "institutional",
    "repository": "institutional", "scholarly": "scholarly", "employment": "issuer",
    "delegated_hr": "delegated", "degree": "issuer", "funding": "issuer", "grant": "funder",
    "news": "issuer", "archive": "historical", "mirror": "mirror", "mobility": "issuer",
}
STATES = {"inspected", "partial", "blocked", "unavailable", "language_gap", "missing_years",
          "terms_unknown", "budget_unknown", "rate_limited", "failed", "empty", "retired"}


def require(ok):
    if not ok:
        raise ValueError("Invalid source pack or ledger.")


def fields(row, names):
    require(isinstance(row, dict) and set(row) == set(names.split()))


def text(s):
    require(isinstance(s, str) and s.strip())


def strings(values, allow_empty=False):
    require(isinstance(values, list) and (values or allow_empty))
    for value in values:
        text(value)
    require(len(values) == len(set(values)))


def mapping(rows):
    require(isinstance(rows, dict))
    for key in rows:
        require(re.fullmatch(r"[a-z][a-z0-9_-]{0,63}", key))


def day(value):
    text(value)
    require(date.fromisoformat(value).isoformat() == value)


def resource(path):
    return json.loads((ROOT / "config" / path).read_text(encoding="utf-8"),
                      object_pairs_hook=unique_fields, parse_constant=invalid_number)


def shared_registry():
    registry = resource("sources/registry.json")
    validate_registry(registry)
    return registry


def validate_registry(registry):
    fields(registry, "schema version basis policy providers families route_terms")
    mapping(registry["route_terms"])
    require(registry["route_terms"].keys() == ROUTES)
    for words in registry["route_terms"].values():
        strings(words)
    require(registry["schema"] == "aois-sources/1")
    require(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", registry["version"]))
    text(registry["basis"])
    policy = registry["policy"]
    fields(policy, "incremental_spend_usd live unknown_cost access_checks")
    require(type(policy["incremental_spend_usd"]) is int and policy["incremental_spend_usd"] == 0
            and policy["live"] is False and policy["unknown_cost"] == "block")
    strings(policy["access_checks"])
    providers = registry["providers"]
    fields(providers, "native openalex firecrawl apify")
    for name, provider in providers.items():
        fields(provider, "mode verified_at readiness")
        strings(provider["readiness"])
        require(provider["verified_at"] is None and set(provider["readiness"]) <= FOLLOW_UP.keys())
        require(provider["mode"] == ("audited_gap_only" if name == "apify" else "primary"))
    families = registry["families"]
    require(isinstance(families, dict) and families.keys() == AUTHORITY.keys())
    for name, family in families.items():
        fields(family, "authority channels use limit traversal")
        require(family["authority"] == AUTHORITY[name])
        strings(family["channels"])
        for attr in ("use", "limit", "traversal"):
            text(family[attr])


def validate(registry, pack):
    validate_registry(registry)
    families = registry["families"]
    fields(pack, "schema version country languages authored review basis gaps sources routes")
    require(pack["schema"] == "aois-country/1")
    require(re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", pack["version"]))
    day(pack["authored"])
    strings(pack["basis"])
    strings(pack["gaps"])
    strings(pack["languages"])
    require(pack["country"] == "NO" and pack["review"] == "pending"
            and set(pack["languages"]) == {"en", "nb", "nn"})
    sources = pack["sources"]
    mapping(sources)
    for source in sources.values():
        fields(source, "family name scope discovery_hints candidate_hosts verified_at")
        text(source["name"])
        require(source["scope"] in ("institution", "national", "international"))
        require(source["verified_at"] is None)
        strings(source["discovery_hints"], True)
        strings(source["candidate_hosts"], True)
        for host in source["candidate_hosts"]:
            require(re.fullmatch(r"(?:[a-z0-9-]+\.)+[a-z]{2,}", host))
    require({s["family"] for s in sources.values()} == families.keys())
    mapping(pack["routes"])
    require(pack["routes"].keys() == ROUTES)
    for route in pack["routes"].values():
        fields(route, "sources terms verify")
        text(route["verify"])
        strings(route["sources"])
        require(set(route["sources"]) <= sources.keys())
        require(any(sources[s]["family"] in {"degree", "employment", "funding", "mobility"}
                    for s in route["sources"]))
        fields(route["terms"], " ".join(pack["languages"]))
        for terms in route["terms"].values():
            strings(terms)


def catalog():
    registry = resource("sources/registry.json")
    pack = resource("countries/no.json")
    validate(registry, pack)
    # Country wording is additive. Keep the shared English inventory accessible
    # without imposing this country's institutions or language on other regions.
    for key, route in pack["routes"].items():
        route["terms"]["en"] = list(dict.fromkeys(
            route["terms"]["en"] + registry["route_terms"][key]))
    return registry, pack


def blank(registry, pack):
    return dict(schema="aois-source-ledger/1", country=pack["country"], scope=None,
                registry_sha256=digest(registry), country_sha256=digest(pack),
                instances={}, access={}, observations=[])


def lineage(instances, sources):
    """Instance IDs name private entry points. Multiple units can share a family."""
    mapping(instances)
    roots = {}
    for key, row in instances.items():
        fields(row, "source url original")
        require(row["source"] in sources)
        text(row["url"])
        url = urlsplit(row["url"])
        require(url.scheme in ("https", "http") and url.hostname and url.username is None
                and not any(c.isspace() for c in row["url"]))
        require(url.port != 0)
        original = row["original"]
        if original is not None:
            require(original in instances and original != key)
            require(sources[row["source"]]["family"] in ("delegated_hr", "mirror", "archive"))
        if sources[row["source"]]["family"] == "delegated_hr" and original is not None:
            require(sources[instances[original]["source"]]["family"] == "employment")
    for key in instances:
        root = key
        visited = set()
        while instances[root]["original"] is not None:
            require(root not in visited)
            visited.add(root)
            root = instances[root]["original"]
        roots[key] = root
    return roots


def check_access(access, instances, providers):
    """Dated evidence for a specific client and endpoint. Never grants live permission."""
    mapping(access)
    for row in access.values():
        fields(row, "instance provider surface checked valid_through reference terms_reference "
                    "free_units unit incremental_spend_usd gap_review")
        require(row["instance"] in instances and row["provider"] in providers)
        require(row["surface"] in SURFACES)
        day(row["checked"])
        day(row["valid_through"])
        require(row["checked"] <= row["valid_through"])
        for attr in ("reference", "terms_reference", "unit"):
            text(row[attr])
        require(type(row["free_units"]) is int and row["free_units"] > 0)
        require(type(row["incremental_spend_usd"]) is int and row["incremental_spend_usd"] == 0)
        if providers[row["provider"]]["mode"] == "audited_gap_only":
            text(row["gap_review"])
        else:
            require(row["gap_review"] is None)


def audit(registry, pack, ledger):
    """Rebuild the latest state per instance and language without deleting earlier attempts."""
    validate(registry, pack)
    expected = blank(registry, pack)
    require(isinstance(ledger, dict) and ledger.keys() == expected.keys())
    for key in ("schema", "country", "registry_sha256", "country_sha256"):
        require(ledger[key] == expected[key])
    instances, observations = ledger["instances"], ledger["observations"]
    if instances or ledger["scope"] is not None:
        text(ledger["scope"])
    sources = pack["sources"]
    roots = lineage(instances, sources)
    check_access(ledger["access"], instances, registry["providers"])
    history = {}
    require(isinstance(observations, list))
    for i, obs in enumerate(observations):
        fields(obs, "instance language observed provider status reference pages cursor filters years "
                    "gap access_reference delegation_reference")
        inst, lang = obs["instance"], obs["language"]
        require(inst in instances and lang in pack["languages"])
        require(obs["provider"] in registry["providers"] and obs["status"] in STATES)
        text(obs["reference"])
        day(obs["observed"])
        attempts = history.setdefault((inst, lang), [])
        if attempts:
            require(observations[attempts[-1]]["observed"] <= obs["observed"])
        require(type(obs["pages"]) is int and obs["pages"] >= 0)
        strings(obs["filters"], True)
        for attr in ("years", "gap", "cursor", "access_reference", "delegation_reference"):
            if obs[attr] is not None:
                text(obs[attr])
        if obs["status"] == "inspected":
            require(obs["pages"] and obs["cursor"] is None and obs["gap"] is None)
        else:
            text(obs["gap"])
        if obs["pages"] or obs["status"] == "empty":
            text(obs["access_reference"])
        if obs["access_reference"] is not None:
            require(obs["access_reference"] in ledger["access"])
            check = ledger["access"][obs["access_reference"]]
            require(check["instance"] == inst and check["provider"] == obs["provider"]
                    and check["checked"] <= obs["observed"] <= check["valid_through"])
        if obs["delegation_reference"]:
            require(sources[instances[inst]["source"]]["family"] == "delegated_hr"
                    and instances[inst]["original"] is not None and obs["pages"])
        attempts.append(i)

    rows = []
    for sid, source in sources.items():
        family = registry["families"][source["family"]]
        role = family["authority"]
        routes = [key for key, route in pack["routes"].items() if sid in route["sources"]]
        members = [key for key, row in instances.items() if row["source"] == sid]
        for inst in members or [None]:
            for lang in pack["languages"]:
                attempts = history.get((inst, lang), [])
                index = attempts[-1] if attempts else None
                obs = observations[index] if index is not None else {}
                issues = []
                state = obs.get("status", "uninspected")
                if state != "inspected":
                    issues.append(state)
                if role == "delegated" and not obs.get("delegation_reference"):
                    issues.append("delegation_unconfirmed")
                if role in ("mirror", "historical"):
                    root = sources[instances[roots[inst]]["source"]] if inst else None
                    if not root or root["family"] in ("mirror", "archive", "delegated_hr"):
                        issues.append("original_unresolved")
                if role in ("historical", "funder") and not obs.get("years"):
                    issues.append("period_unknown")
                rows.append(dict(source=sid, instance=inst, language=lang, lineage_root=roots.get(inst),
                                 family=source["family"], channels=family["channels"], routes=routes,
                                 authority=role, attempts=attempts, latest=index, status=state, issues=issues,
                                 cursor=obs.get("cursor"), gap=obs.get("gap")))
    return dict(schema="aois-source-audit/1", ledger_sha256=digest(ledger),
                scope=ledger["scope"], country=pack["country"], registry_version=registry["version"],
                country_version=pack["version"],
                live_authorized=False, requests=0, rows=rows,
                counts=dict(Counter(r["status"] for r in rows)),
                unresolved=sum(bool(r["issues"]) for r in rows))


def register(commands):
    parser = commands.add_parser("sources", help="Validate source coverage offline")
    parser.add_argument("--offline", action="store_true", required=True)
    parser.add_argument("--country", choices=("no",), required=True)
    parser.add_argument("--ledger", type=Path)
    parser.add_argument("--output", type=Path)


def run(args):
    registry, pack = catalog()
    ledger = load(args.ledger) if args.ledger else blank(registry, pack)
    summary = audit(registry, pack, ledger)
    if args.output:
        # Keep the original ledger separate from the derived audit, never update in place.
        value = summary if args.ledger else ledger
        create(args.output, json.dumps(value, ensure_ascii=False, indent=2) + "\n")
    print(f"AOIS | {pack['country']} | {len(pack['sources'])} sources | {len(pack['routes'])} routes | "
          f"{len(summary['rows'])} source/language rows | {summary['unresolved']} unresolved | "
          "live access unverified | 0 requests")
