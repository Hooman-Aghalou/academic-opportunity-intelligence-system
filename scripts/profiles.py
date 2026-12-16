"""Private, offline background intake. Only explicit owner decisions authorize facts."""
from datetime import date, datetime, timezone
from io import BytesIO
import json
from pathlib import Path
import re
import subprocess
import uuid
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

if __package__:
    from . import storage as st
    from .aois import create, external, load
else:
    import storage as st
    from aois import create, external, load


def require(ok):
    if not ok:
        raise ValueError("Invalid profile, evidence, decision or revision.")


def shape(obj, names):
    require(isinstance(obj, dict) and set(obj) == set(names.split()))


def text(s):
    require(isinstance(s, str) and s.strip())


def strings(values):
    require(isinstance(values, list))
    for value in values:
        text(value)


def docx(raw):
    # Read body text including tables and hyperlink labels. Never resolve external links.
    with ZipFile(BytesIO(raw)) as z:
        info = z.getinfo("word/document.xml")
        require(info.file_size <= 32_000_000)
        data = z.read(info)
    require(b"<!DOCTYPE" not in data and b"<!ENTITY" not in data)
    w = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    body = ElementTree.fromstring(data).find(w + "body")
    require(body is not None)
    units = []
    for p in body.iter(w + "p"):
        units.append("".join((n.text or "") if n.tag == w + "t" else " "
                             for n in p.iter() if n.tag in (w + "t", w + "tab", w + "br")))
    return units


def capture(path, role):
    path = external(path)
    ext = path.suffix.lower()
    raw = path.read_bytes()
    if ext == ".docx":
        unit, values = "paragraph", docx(raw)
    elif ext == ".pdf":
        result = subprocess.run(["pdftotext", "-raw", "-enc", "UTF-8", "-", "-"],
                                input=raw, capture_output=True, timeout=90, check=True)
        values = result.stdout.decode().split("\f")
        if values and values[-1] == "":
            values.pop()
        unit = "page"
    else:
        require(ext == ".txt")
        unit, values = "line", raw.decode("utf-8-sig").splitlines()
    require(any(s.strip() for s in values))
    return dict(name=path.name, role=role, sha256=st.digest(raw), unit=unit, passages=values)


def normalize(s):
    # Keep originals. Only relax whitespace and hyphenated line wraps for citation checks.
    return " ".join(re.sub(r"-[ \t]*\r?\n", "-", s).split())


KINDS = {
    "publication": ("published", "accepted", "preprint", "submitted", "in_preparation",
                    "conference_abstract", "unknown"),
    "language": ("self_assessed", "test_reported", "unknown"),
    "project": ("in_development", "deployed", "completed", "unknown"),
}
GENERAL = {"identity", "education", "role", "service", "skill", "achievement", "other"}


def validate_fact(fact, sources):
    shape(fact, "kind value dates status basis evidence terms")
    kind = fact["kind"]
    require(isinstance(kind, str) and (kind in KINDS or kind in GENERAL))
    require(fact["status"] in KINDS.get(kind, (None,)))
    text(fact["value"])
    if fact["dates"] is not None:
        text(fact["dates"])
    strings(fact["terms"])
    require(fact["basis"] in ("self_reported", "corroborated"))
    require(isinstance(fact["evidence"], list) and fact["evidence"])
    independent = False
    for citation in fact["evidence"]:
        shape(citation, "document number quote")
        source = sources[citation["document"]]
        n = citation["number"]
        require(type(n) is int and 1 <= n <= len(source["passages"]))
        text(citation["quote"])
        require(normalize(citation["quote"]) in normalize(source["passages"][n - 1]))
        independent |= source["role"] == "independent"
    if fact["basis"] == "corroborated":
        require(independent)


def validate_preferences(prefs, facts):
    shape(prefs, "as_of regions funding start_window routes language_scores coauthored")
    text(prefs["as_of"])
    require(date.fromisoformat(prefs["as_of"]).isoformat() == prefs["as_of"])
    require(isinstance(prefs["regions"], dict))
    seen = set()
    for region, names in prefs["regions"].items():
        text(region)
        strings(names)
        require(names)
        for name in names:
            key = normalize(name).casefold()
            require(key not in seen)
            seen.add(key)
    require(prefs["funding"] in ("any_support", "unrestricted", None))
    if prefs["start_window"] is not None:
        text(prefs["start_window"])
    strings(prefs["routes"])
    require(len(set(prefs["routes"])) == len(prefs["routes"]))
    if prefs["routes"]:
        if __package__:
            from .sources import ROUTES
        else:
            from sources import ROUTES
        require(set(prefs["routes"]) <= ROUTES)
    require(prefs["language_scores"] in ("none_reported", "reported", None))
    strings(prefs["coauthored"])
    require(all(key in facts and facts[key]["kind"] == "publication" for key in prefs["coauthored"]))


def validate_content(content, sources):
    shape(content, "facts interests goals constraints gaps" +
          (" preferences" if isinstance(content, dict) and "preferences" in content else ""))
    for field in ("goals", "constraints", "gaps"):
        strings(content[field])
    require(isinstance(content["interests"], list))
    for row in content["interests"]:
        shape(row, "term language source")
        for value in row.values():
            text(value)
        require(re.fullmatch(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*", row["language"]))
    facts = content["facts"]
    require(isinstance(facts, dict))
    for key, fact in facts.items():
        require(re.fullmatch("[a-z][a-z0-9_-]{0,63}", key))
        validate_fact(fact, sources)
    if "preferences" in content:
        validate_preferences(content["preferences"], facts)


def validate(doc, key):
    shape(doc, "schema profile parent saved_utc sources content decisions")
    require(doc["profile"] == key and doc["schema"] == "aois-profile/1")
    require(doc["parent"] == "new" or st.valid_hash(doc["parent"]))
    require(datetime.fromisoformat(doc["saved_utc"]).tzinfo is not None)
    require(isinstance(doc["sources"], dict))
    hashes = set()
    for name, src in doc["sources"].items():
        shape(src, "name sha256 unit passages role")
        text(src["name"])
        require(re.fullmatch("d[1-9][0-9]*", name))
        require(st.valid_hash(src["sha256"]) and src["sha256"] not in hashes)
        hashes.add(src["sha256"])
        require(src["unit"] in ("line", "paragraph", "page"))
        require(src["role"] in ("applicant", "independent"))
        require(isinstance(src["passages"], list) and all(isinstance(s, str) for s in src["passages"])
                and any(s.strip() for s in src["passages"]))
    validate_content(doc["content"], doc["sources"])
    require(isinstance(doc["decisions"], dict))
    for fact, decision in doc["decisions"].items():
        require(fact in doc["content"]["facts"] and decision in ("approved", "rejected"))


def read(store, key, revision):
    require(st.valid_hash(revision))
    path = st.inside(store.folder(key), revision + ".json")
    raw = path.read_bytes()
    require(st.digest(raw) == revision)
    doc = json.loads(raw)
    require(st.encode(doc).encode() == raw)
    validate(doc, key)
    return doc


def update(store, key, expected, operation):
    folder = store.folder(key)
    folder.mkdir(mode=0o700, exist_ok=True)
    st.sync_dir(store.root)
    with st.writer(folder):
        # An interrupted first publication can leave an orphan. Never reuse that namespace.
        require(store.manifest(key) == (expected, None))
        previous = None if expected == "new" else read(store, key, expected)
        doc = operation(previous)
        doc.update(schema="aois-profile/1", profile=key, parent=expected,
                   saved_utc=datetime.now(timezone.utc).isoformat())
        validate(doc, key)
        raw = st.encode(doc)
        rev = st.digest(raw.encode())
        create(st.inside(folder, rev + ".json"), raw)
        st.sync_dir(folder)
        read(store, key, rev)
        st.publish(folder, rev)
        return rev


def intake(store, key, expected, files, evidence):
    sources = {}
    for role, paths in (("applicant", files), ("independent", evidence)):
        for path in paths:
            sources[f"d{len(sources) + 1}"] = capture(path, role)
    content = dict(facts={}, interests=[], goals=[], constraints=[], gaps=[])
    return update(store, key, expected, lambda _: dict(sources=sources, content=content, decisions={}))


def propose(store, key, expected, proposal):
    def apply(doc):
        shape(proposal, "profile revision content")
        require(doc and proposal["profile"] == key and proposal["revision"] == expected)
        doc.update(content=proposal["content"], decisions={})
        return doc
    return update(store, key, expected, apply)


def decide(store, key, expected, approve, reject):
    def apply(doc):
        selected = approve + reject
        require(doc and selected and len(set(selected)) == len(selected))
        for fact in selected:
            require(fact in doc["content"]["facts"])
            doc["decisions"][fact] = "approved" if fact in approve else "rejected"
        return doc
    return update(store, key, expected, apply)


def approved(doc):
    return {k: v for k, v in doc["content"]["facts"].items()
            if doc["decisions"].get(k) == "approved"}


def project(doc, rev, mode):
    common = dict(profile=doc["profile"], revision=rev)
    if mode == "template":
        return dict(common, content=doc["content"])
    if mode == "scope":
        if __package__:
            from . import sources, vocabulary
        else:
            import sources, vocabulary
        prefs = doc["content"].get("preferences")
        require(prefs is not None)
        registry = sources.shared_registry()
        terms = registry["route_terms"]
        selected = prefs["routes"] or list(terms)
        return dict(common, schema="aois-scope/1", unit="one_university", live_authorized=False,
                    preferences={k: prefs[k] for k in ("as_of", "regions", "funding", "start_window")},
                    field_request=project(doc, rev, "seeds"), registry_sha256=vocabulary.digest(registry),
                    route_terms_en={k: terms[k] for k in selected})
    if mode == "approved":
        return dict(common, schema="aois-approved/1", facts=approved(doc),
                    documents={k: {f: v[f] for f in ("sha256", "unit")} for k, v in doc["sources"].items()})
    seeds = [dict(row, origin="interest") for row in doc["content"]["interests"]]
    # Identity fields include professional headlines. Only explicit academic interests
    # and curated topic annotations can supply query terms. IDs stay in provenance.
    for key, fact in approved(doc).items():
        if fact["kind"] == "identity":
            continue
        for term in fact["terms"]:
            seeds.append(dict(term=term, language="en", origin="background",
                              source=f"{doc['profile']}/{rev}/{key}"))
    return dict(schema="aois-interests/1", scope="Broad discovery", include_all=True,
                languages=["en"], seeds=seeds)


def register(commands):
    parser = commands.add_parser("profile", help="Private CV intake, evidence and owner review")
    parser.add_argument("--root", type=Path, default=Path.home() / "AOIS-private" / "profiles")
    steps = parser.add_subparsers(dest="step", required=True)
    start = steps.add_parser("intake")
    start.add_argument("--source", type=Path, action="append", default=[])
    start.add_argument("--evidence", type=Path, action="append", default=[])
    start.add_argument("--id")
    start.add_argument("--expected", default="new")
    for step in ("propose", "decide", "export", "status"):
        op = steps.add_parser(step)
        op.add_argument("id")
        if step != "status":
            op.add_argument("--expected", required=True)
        if step == "propose":
            op.add_argument("file", type=Path)
        elif step == "decide":
            for name in ("approve", "reject"):
                op.add_argument("--" + name, action="append", default=[])
        elif step == "export":
            op.add_argument("mode", choices=("template", "approved", "review", "seeds", "scope"))
            op.add_argument("output", type=Path)


def run(args):
    try:
        store = st.Store(args.root)
        key = args.id
        if args.step == "intake":
            require((key is None) == (args.expected == "new"))
            require(key is None or args.source or args.evidence)
            key = key or uuid.uuid4().hex
            rev = intake(store, key, args.expected, args.source, args.evidence)
        elif args.step == "propose":
            rev = propose(store, key, args.expected, load(args.file))
        elif args.step == "decide":
            rev = decide(store, key, args.expected, args.approve, args.reject)
        else:
            rev = store.head(key)
        doc = read(store, key, rev)
        if args.step == "export":
            require(rev == args.expected and store.root not in external(args.output).parents)
            if args.mode == "review":
                if __package__:
                    from .profile_review import render
                else:
                    from profile_review import render
                require(args.output.suffix.lower() == ".html")
                create(args.output, render(doc, rev))
            else:
                require(args.output.suffix.lower() == ".json")
                create(args.output, json.dumps(project(doc, rev, args.mode), ensure_ascii=False, indent=2) + "\n")
        print(f"profile={key} revision={rev} sources={len(doc['sources'])} "
              f"facts={len(doc['content']['facts'])} approved={len(approved(doc))}")
    except FileNotFoundError as error:
        if error.filename == "pdftotext":
            print("PDF extraction needs pdftotext from Poppler. No new profile version was saved.")
        else:
            print("Check private input files and the profile ID.")
        return 1
    except (BadZipFile, ElementTree.ParseError, subprocess.SubprocessError, OSError, ValueError,
            TypeError, KeyError, RuntimeError) as error:
        print(f"Profile operation failed ({type(error).__name__}). Check private paths, source text, "
              "PDF reader, evidence, decisions and current revision.")
        return 1
