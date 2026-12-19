"""One private, case-local directory from a validated I03 research revision."""
import re
import unicodedata
from urllib.parse import unquote

if __package__:
    from . import aois, onboarding, records, storage
else:
    import aois, onboarding, records, storage


SCHEMA = "aois-dossier/1"
FIELDS = {
    "unit": "name parent",
    "person": "name",
    "role": "person unit title start end",
    "programme": "name unit route",
    "cycle": "programme label start end rolling recurring",
    "opportunity": "title cycle route contacts",
}


def revision(snapshot):
    return storage.digest(storage.encode(snapshot).encode("ascii"))


EVIDENCE = "aois-dossier/2"
EXTRA = {"workflow", "unfinished", "evidenceRows", "calls"}
DIRECTORY = {**FIELDS, "role": FIELDS["role"] + " evidence",
             "opportunity": FIELDS["opportunity"] + " funding"}
# Explicit allowlist independent of future additions to the storage format.
DETAILS = {
    "claim": "subject predicate value route effective verified confidence status supports refutes timezone",
    "coverage": "unit status gap pagination",
    "history": "subject event occurred evidence",
    "source": "url authority lineage",
    "observation": "source resolved published captured retrieved first_seen language depth fidelity",
    "evidence": "observation passage locator subjects",
    "funding": "amount currency period basis fees duration benefits share evidence",
    "grant": "title project funding evidence",
    "project": "title unit start end evidence",
    "output": "title published evidence",
}


def include_details(graph):
    """Keep provenance only for visible facts, never for identity decisions alone."""
    keys = set()
    for key, row in graph.items():
        if row["kind"] in {"claim", "history", "grant", "project", "output", "funding", "role"}:
            keys.update(row.get("evidence", []))
            keys.update(row.get("supports", []))
            keys.update(row.get("refutes", []))
    visits = {graph[key]["observation"] for key in keys}
    return keys | visits | {graph[key]["source"] for key in visits}


def visible_link(url):
    """Mirror evidenceLink in the offline panel. Withhold the whole unsupported URL."""
    match = re.fullmatch(r"(?i:https?)://([a-zA-Z0-9.-]+)(?::([1-9][0-9]{0,4}))?(/[^?#]*)?",
                         url, re.ASCII)
    if not match:
        return None
    host, port, path = match.groups("")
    labels = host.lower().split(".")
    # Avoid browser-specific IDNA processing, IPv4 shorthand and numeric last labels.
    if (len(host) > 253 or len(labels) < 2 or not re.fullmatch("[a-z]{2,63}", labels[-1])
            or any(label.startswith("xn--") or not re.fullmatch(
                "[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label) for label in labels)
            or (port and int(port) > 65535)):
        return None
    if re.search(r"[%](?![a-fA-F0-9]{2})|[\s\\]", path):
        return None
    try:
        decoded = unquote(path, errors="strict")
    except UnicodeError:
        return None
    if (any(unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in decoded)
            or "\\" in decoded or any(part in {".", ".."} for part in decoded.split("/"))):
        return None
    return url


def assess(graph, as_of):
    by_subject = {}
    for key, row in sorted(graph.items()):
        if row["kind"] == "claim":
            by_subject.setdefault((row["subject"], row["predicate"]), []).append(key)

    def current(row):
        if (row["status"] != "verified" or row["verified"] != as_of
                or (row["effective"] and row["effective"] > as_of)):
            return False
        for key in row["supports"]:
            visit = graph[graph[key]["observation"]]
            source = graph[visit["source"]]
            if (visit["retrieved"] == as_of and visit["depth"] == "full"
                    and visit["captured"] in (None, as_of)
                    and source["authority"] in {"issuer", "delegated"}
                    and source["url"] and visit["resolved"]):
                return True
        return False

    calls = []
    for key, row in sorted(graph.items()):
        if row["kind"] != "opportunity":
            continue
        cycle = graph[row["cycle"]]
        openings = [graph[k] for k in by_subject.get((key, "opening"), [])]
        ids = by_subject.get((key, "deadline"), []) + by_subject.get((row["cycle"], "deadline"), [])
        dates = [graph[k] for k in ids]
        state = "uncertain"
        if cycle["end"] and cycle["end"] < as_of:
            state, reason = "historical", "cycle ended"
        elif any(c["refutes"] for c in openings + dates) or len({c["value"] for c in openings}) > 1:
            reason = "conflicting evidence"
        elif not openings:
            reason = "opening unknown"
        elif not all(map(current, openings)):
            reason = "recheck opening"
        elif openings[0]["value"] == "closed":
            state, reason = "historical", "verified closed"
        elif openings[0]["value"] != "open" or (cycle["start"] and cycle["start"] > as_of):
            reason = "upcoming"
        elif not dates:
            reason = "deadline unknown"
        elif any(not current(c) or c["route"] not in (None, row["route"]) for c in dates):
            reason = "recheck deadline"
        elif any(c["value"] <= as_of for c in dates):
            reason = "deadline reached or passed"
        elif len({(c["value"], c["timezone"]) for c in dates}) > 1:
            reason = "resolve multiple deadlines"
        elif cycle["end"] and (cycle["end"] == as_of or dates[0]["value"] > cycle["end"]):
            reason = "check cycle end"
        else:
            state, reason = "actionable", "verified on snapshot date"
        calls.append(dict(id=key, state=state, reason=reason, deadlines=ids))
    return calls


def project(data, *, evidence=False):
    run, institution, _, _ = records.validate(data)
    graph = data["records"]
    university = graph[institution]
    snapshot = dict(schema=EVIDENCE if evidence else SCHEMA, asOf=graph[run]["as_of"],
                    institution=institution, name=university["name"], country=university["country"],
                    findings=[])
    fields = DIRECTORY if evidence else FIELDS
    if evidence:
        snapshot.update(workflow=graph[run]["workflow"], unfinished=bool(graph[run]["queue"]),
                        evidenceRows=[], calls=[])
        included = include_details(graph)
    for key, row in sorted(graph.items()):
        kind = row["kind"]
        if kind in fields:
            snapshot["findings"].append(dict(id=key, kind=kind, **{k: row[k] for k in fields[kind].split()}))
        elif evidence and kind in DETAILS:
            if kind in {"source", "observation", "evidence"} and key not in included:
                continue
            result = dict(id=key, kind=kind)
            for name in DETAILS[kind].split():
                if name == "pagination":
                    result[name] = bool(row["cursor"])
                elif name in ("url", "resolved"):
                    result[name] = visible_link(row[name])
                else:
                    result[name] = row[name]
            snapshot["evidenceRows"].append(result)
    if evidence:
        snapshot["calls"] = assess({r["id"]: r for r in snapshot["findings"] + snapshot["evidenceRows"]},
                                   snapshot["asOf"])
    snapshot["revision"] = revision(snapshot)
    validate(snapshot)
    return snapshot


def validate_details(graph, snapshot):
    check = records.require
    day = snapshot["asOf"]
    included = include_details(graph)
    for key, row in graph.items():
        kind = row["kind"]
        if kind in {"source", "observation", "evidence"}:
            check(key in included, "unused provenance")
        if kind == "claim":
            records.claim(graph, row, day)
        elif kind == "coverage":
            check(row["status"] == "checked" or row["gap"], "missing gap")
            check(row["status"] != "checked" or not row["pagination"], "unfinished coverage")
        elif kind == "observation":
            check(row["first_seen"] <= row["retrieved"] <= day, "observation dates")
            for name in ("published", "captured"):
                check(not row[name] or row[name] <= row["retrieved"], "source dates")
        elif kind == "history":
            check(row["occurred"] <= day, "future history")
        elif kind == "output":
            check(not row["published"] or row["published"] <= day, "future output")
        if "evidence" in row:
            subject = row.get("person", row.get("subject", key))
            check(all(subject in graph[e]["subjects"] for e in row["evidence"]), "unrelated evidence")
    check(snapshot["calls"] == assess(graph, day), "call assessment")


def validate(snapshot):
    """Check the closed projection again before embedding a user-supplied file."""
    check = records.require
    check(isinstance(snapshot, dict) and snapshot.get("schema") in (SCHEMA, EVIDENCE), "schema")
    rich = snapshot["schema"] == EVIDENCE
    check(set(snapshot) == {
        "schema", "revision", "asOf", "institution", "name", "country", "findings"
    } | (EXTRA if rich else set()), "dossier")
    records.field({}, "day", snapshot["asOf"])
    records.field({}, "id", snapshot["institution"])
    for key in ("name", "country"):
        records.field({}, "text", snapshot[key])
    graph = {snapshot["institution"]: {"kind": "institution"}}
    fields = DIRECTORY if rich else FIELDS
    if rich:
        records.field({}, "text", snapshot["workflow"])
        records.field({}, "flag", snapshot["unfinished"])
        check(isinstance(snapshot["evidenceRows"], list), "evidence rows")
    check(isinstance(snapshot["findings"], list), "findings")
    sections = [(snapshot["findings"], fields)]
    if rich:
        sections.append((snapshot["evidenceRows"], DETAILS))
    for rows, allowed in sections:
        for row in rows:
            check(isinstance(row, dict) and isinstance(row.get("kind"), str)
                  and row["kind"] in allowed, "kind")
            check(set(row) == {"id", "kind", *allowed[row["kind"]].split()}, "finding fields")
            key = row["id"]
            records.field({}, "id", key)
            check(key not in graph and key != snapshot["institution"], "duplicate id")
            graph[key] = row
    checked = set()
    for key, row in graph.items():
        kind = row["kind"]
        if kind == "institution":
            continue
        specs = dict(pair.split(":") for pair in records.FIELDS[kind].split())
        specs.update(pagination="flag", url="?url", resolved="?url")
        for name in (fields.get(kind) or DETAILS[kind]).split():
            if name in ("url", "resolved") and isinstance(row[name], str):
                check(visible_link(row[name]), "private URL")
            records.field(graph, specs[name], row[name])
        if row.get("start") and row.get("end"):
            check(row["start"] <= row["end"], "reversed interval")
        if kind == "unit":
            chain = set()
            while key and key not in checked:
                check(key not in chain, "unit cycle")
                chain.add(key)
                key = graph[key]["parent"]
                records.field(graph, "?unit", key)
            checked.update(chain)
    if rich:
        validate_details(graph, snapshot)
    check(snapshot["revision"] == revision({k: v for k, v in snapshot.items() if k != "revision"}),
          "dossier revision")


def private_path(path, *, source=False):
    onboarding.location(path)
    onboarding.private(path.parent, directory=True)
    if source:
        onboarding.private(path)
    return path


def run(args):
    if args.output.suffix.lower() != ".json":
        raise ValueError
    snapshot = project(aois.load(private_path(args.file, source=True)), evidence=args.evidence)
    aois.create(private_path(args.output), storage.encode(snapshot))
    return dict(created=True, schema=snapshot["schema"], revision=snapshot["revision"],
                findings=len(snapshot["findings"]))
