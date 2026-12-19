"""One private, case-local directory from a validated I03 research revision."""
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


def project(data):
    run, institution, _, _ = records.validate(data)
    graph = data["records"]
    university = graph[institution]
    findings = []
    for key, row in sorted(graph.items()):
        if row["kind"] in FIELDS:
            fields = FIELDS[row["kind"]].split()
            findings.append(dict(id=key, kind=row["kind"], **{k: row[k] for k in fields}))
    snapshot = dict(schema=SCHEMA, asOf=graph[run]["as_of"], institution=institution,
                    name=university["name"], country=university["country"], findings=findings)
    snapshot["revision"] = revision(snapshot)
    validate(snapshot)
    return snapshot


def validate(snapshot):
    """Check the closed projection again before embedding a user-supplied file."""
    check = records.require
    check(isinstance(snapshot, dict) and set(snapshot) == {
        "schema", "revision", "asOf", "institution", "name", "country", "findings"
    } and snapshot["schema"] == SCHEMA, "dossier")
    records.field({}, "day", snapshot["asOf"])
    records.field({}, "id", snapshot["institution"])
    for key in ("name", "country"):
        records.field({}, "text", snapshot[key])
    graph = {}
    check(isinstance(snapshot["findings"], list), "findings")
    for row in snapshot["findings"]:
        check(isinstance(row, dict) and isinstance(row.get("kind"), str)
              and row["kind"] in FIELDS, "kind")
        check(set(row) == {"id", "kind", *FIELDS[row["kind"]].split()}, "finding fields")
        key = row["id"]
        records.field({}, "id", key)
        check(key not in graph and key != snapshot["institution"], "duplicate id")
        graph[key] = row
    checked = set()
    for key, row in graph.items():
        kind = row["kind"]
        specs = dict(pair.split(":") for pair in records.FIELDS[kind].split())
        for name in FIELDS[kind].split():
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
    snapshot = project(aois.load(private_path(args.file, source=True)))
    aois.create(private_path(args.output), storage.encode(snapshot))
    return dict(created=True, schema=SCHEMA, revision=snapshot["revision"],
                findings=len(snapshot["findings"]))
