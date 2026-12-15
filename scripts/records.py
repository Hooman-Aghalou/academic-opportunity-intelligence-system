"""AOIS private research graph v1. All validation is offline."""
from datetime import date
import re
from urllib.parse import urlsplit

SCHEMA = "aois-research/1"

# Closed shapes. A kind in a field position means a typed reference.
# ? permits explicit null, * denotes a list and + a nonempty list.
FIELDS = {
    "institution": "name:text country:text",
    "unit": "name:text institution:institution parent:?unit",
    "person": "name:text",
    "role": "person:person unit:unit title:text start:?day end:?day evidence:+evidence",
    "output": "title:text authors:+person published:?day evidence:+evidence",
    "project": "title:text unit:unit investigators:*person start:?day end:?day evidence:+evidence",
    "grant": "title:text project:project funding:funding evidence:+evidence",
    "funding": ("amount:?decimal currency:?currency period:?text basis:gross|net|unknown "
                "fees:?text duration:?text benefits:?text share:?text evidence:+evidence"),
    "programme": "name:text unit:unit route:text",
    "cycle": "programme:programme label:text start:?day end:?day rolling:flag recurring:flag",
    "opportunity": "title:text cycle:cycle route:text contacts:*person funding:*funding",
    "source": "url:url authority:issuer|delegated|scholarly|archive|other lineage:text",
    "observation": ("source:source resolved:url published:?day captured:?day retrieved:day "
                    "first_seen:day language:text depth:snippet|abstract|full fidelity:text"),
    "evidence": "observation:observation passage:text locator:text subjects:+entity",
    "claim": ("subject:entity predicate:text value:?text route:?text effective:?day "
              "verified:?day confidence:high|medium|low|unknown "
              "status:verified|unverified|disputed|unknown supports:*evidence refutes:*evidence "
              "timezone:?text"),
    "history": "subject:entity event:text occurred:day evidence:+evidence",
    "coverage": "unit:unit status:checked|blocked|pending|partial gap:?text cursor:?text",
    "identity": ("person:person other:?person external_id:?text action:link|separate|undo "
                 "basis:affiliation|authorship|identifier|official reason:text "
                 "previous:?identity decided:day evidence:+evidence"),
    "run": ("institution:institution profile:id profile_version:id workflow:text as_of:day "
            "scope:text queue:*text"),
}
ENTITIES = set(FIELDS) - {"source", "observation", "evidence", "claim", "coverage", "identity", "run"}
TARGETS = {
    "availability": {"person", "unit"},
    "opening": {"opportunity"},
    "deadline": {"cycle", "opportunity"},
    "eligibility": {"programme", "cycle", "opportunity"},
    "support": {"funding", "opportunity", "programme"},
    "fact": ENTITIES,
}


class Invalid(ValueError):
    """Fixed diagnostic codes only. No researcher or applicant values."""


def require(condition, code):
    if not condition:
        raise Invalid(code)


def field(graph, spec, value):
    if spec.startswith("?"):
        if value is not None:
            field(graph, spec[1:], value)
        return
    if spec[0] in "*+":
        require(isinstance(value, list) and (spec[0] == "*" or value), "list")
        for item in value:
            field(graph, spec[1:], item)
        require(len(set(value)) == len(value), "duplicate reference")
        return
    if spec == "flag":
        require(type(value) is bool, "boolean")
        return
    require(isinstance(value, str) and value.strip(), "text")
    if spec == "day":
        try:
            require(date.fromisoformat(value).isoformat() == value, "date")
        except ValueError:
            raise Invalid("date") from None
    elif spec == "url":
        try:
            parsed = urlsplit(value)
            ok = parsed.scheme in {"http", "https"} and parsed.hostname and parsed.username is None
            parsed.port
        except ValueError:
            ok = False
        require(ok and not re.search(r"[\s\\\x00-\x1f]", value), "source URL")
    elif spec in {"id", "decimal", "currency"}:
        patterns = {"id": r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}",
                    "decimal": r"[0-9]+(?:\.[0-9]+)?", "currency": "[A-Z]{3}"}
        require(re.fullmatch(patterns[spec], value), spec)
    elif "|" in spec:
        require(value in spec.split("|"), "enumeration")
    elif spec != "text":
        targets = ENTITIES if spec == "entity" else {spec}
        require(value in graph and graph[value]["kind"] in targets, "broken reference")


def claim(graph, row, as_of):
    predicate, value = row["predicate"], row["value"]
    require(predicate in TARGETS and graph[row["subject"]]["kind"] in TARGETS[predicate],
            "claim subject")
    require((row["status"] == "unknown") == (value is None), "unknown value")
    require(not set(row["supports"]).intersection(row["refutes"]), "evidence conflict")
    for item in row["supports"] + row["refutes"]:
        require(row["subject"] in graph[item]["subjects"], "unrelated evidence")
    if value is not None:
        require(row["supports"], "unsupported claim")
    if row["refutes"]:
        require(row["status"] == "disputed", "unresolved contradiction")
    if row["status"] == "disputed":
        require(row["refutes"], "missing refutation")
    if predicate == "deadline" and value is not None:
        field(graph, "day", value)
    if predicate in {"availability", "opening"} and value is not None:
        options = ("accepting", "not-accepting", "conditional") if predicate == "availability" else (
            "open", "closed", "upcoming")
        require(value in options and row["route"] and row["effective"], "route and effective date")
        require(row["effective"] <= as_of, "future observation")
    if predicate == "opening":
        opportunity = graph[row["subject"]]
        cycle = graph[opportunity["cycle"]]
        if value is not None:
            require(row["route"] == opportunity["route"], "route mismatch")
        if value == "open":
            require(not cycle["end"] or cycle["end"] >= as_of, "expired cycle")
    if row["status"] == "unknown":
        require(not row["verified"] and row["confidence"] == "unknown", "unknown certainty")
    if row["verified"]:
        require(row["verified"] <= as_of, "future verification")
    if row["status"] != "verified":
        return
    require(row["verified"] and row["confidence"] != "unknown", "verification metadata")
    for item in row["supports"]:
        obs = graph[graph[item]["observation"]]
        source = graph[obs["source"]]
        if obs["retrieved"] > row["verified"] or obs["depth"] == "snippet":
            continue
        if predicate == "opening" and value == "open" and obs["retrieved"] < row["effective"]:
            continue
        if predicate == "fact" or (source["authority"] in {"issuer", "delegated"}
                                   and obs["depth"] == "full"):
            return
    raise Invalid("insufficient primary evidence")


def validate(data):
    require(isinstance(data, dict) and set(data) == {"schema", "records"}
            and data["schema"] == SCHEMA, "schema")
    graph = data["records"]
    require(isinstance(graph, dict), "records")
    for key, row in graph.items():
        field(graph, "id", key)
        require(isinstance(row, dict) and isinstance(row.get("kind"), str)
                and row["kind"] in FIELDS, "record kind")
    for row in graph.values():
        fields = dict(pair.split(":") for pair in FIELDS[row["kind"]].split())
        require(set(row) == set(fields) | {"kind"}, "record fields")
        for name, spec in fields.items():
            field(graph, spec, row[name])

    runs = [key for key, row in graph.items() if row["kind"] == "run"]
    require(len(runs) == 1 and sum(r["kind"] == "institution" for r in graph.values()) == 1,
            "one run and institution required")
    run = graph[runs[0]]
    as_of = run["as_of"]
    undone = set()
    for key, row in graph.items():
        kind = row["kind"]
        if kind in {"role", "output", "project", "grant", "funding", "history", "identity"}:
            subject = {"role": row.get("person"), "history": row.get("subject"),
                       "identity": row.get("person")}.get(kind, key)
            require(all(subject in graph[e]["subjects"] for e in row["evidence"]),
                    "unrelated evidence")
        if row.get("start") and row.get("end"):
            require(row["start"] <= row["end"], "reversed interval")
        if kind == "unit":
            parent, seen = row["parent"], {key}
            while parent:
                require(parent not in seen, "unit cycle")
                seen.add(parent)
                parent = graph[parent]["parent"]
        elif kind == "observation":
            require(row["first_seen"] <= row["retrieved"] <= as_of, "observation dates")
            for name in ("published", "captured"):
                require(not row[name] or row[name] <= row["retrieved"], "source dates")
        elif kind == "output":
            require(not row["published"] or row["published"] <= as_of, "future publication")
        elif kind == "history":
            require(row["occurred"] <= as_of, "future history")
        elif kind == "coverage":
            require(row["status"] == "checked" or row["gap"], "missing gap")
            require(row["status"] != "checked" or not row["cursor"], "unfinished coverage")
        elif kind == "identity":
            require(row["decided"] <= as_of and row["person"] != row["other"]
                    and bool(row["other"]) != bool(row["external_id"]), "identity target")
            require((row["action"] == "undo") == bool(row["previous"]), "identity reversal")
            if row["previous"]:
                old = graph[row["previous"]]
                require(old["action"] != "undo" and old["decided"] <= row["decided"]
                        and row["previous"] not in undone and all(
                            row[k] == old[k] for k in ("person", "other", "external_id")),
                        "invalid reversal")
                undone.add(row["previous"])
        elif kind == "claim":
            claim(graph, row, as_of)
    return runs[0], run["institution"], run["profile"], run["profile_version"]


def check_transition(state, previous, *, restoring=False):
    """Keep legacy generic I02 states usable, but never downgrade a research case."""
    def selected(obj):
        return isinstance(obj, dict) and (str(obj.get("schema", "")).startswith("aois-research")
                                          or "records" in obj)
    if selected(previous):
        require(validate(previous) == validate(state), "research context changed")
        if restoring:
            # Older revisions can predate later evidence, but must share the context.
            return
        for key, row in previous["records"].items():
            current = state["records"].get(key)
            require(current and current["kind"] == row["kind"], "removed or retyped record")
            if row["kind"] in {"identity", "observation", "evidence", "history", "source"}:
                require(row == current, "historical record changed")
    elif selected(state):
        validate(state)
