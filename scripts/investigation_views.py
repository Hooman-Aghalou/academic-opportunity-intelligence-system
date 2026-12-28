"""One audited set of private rows for the offline investigation views."""
import csv
from html import escape
from io import StringIO
import json
import unicodedata

if __package__:
    from . import aois, cases, dossiers, onboarding, storage
else:
    import aois, cases, dossiers, onboarding, storage


def rows_for(audit, plan):
    rows = []

    def add(section, key, label, status, details, citations=()):
        rows.append(dict(section=section, id=key, label=label, status=status,
                         details=details, citations=citations))

    add("Coverage", "snapshot", audit["context"]["name"], "Partial", dict(
        scope=audit["context"]["scope"], counts=audit["counts"], gaps=audit["gap_counts"],
        sources=audit["sources"]["total"], branches=audit["branches"]))
    add("Coverage", "budget", "Planner slots", f'{plan["used"]} / {plan["budget"]} used',
        dict(exhausted=plan["exhausted"], requests=0, incremental_spend_usd=0))
    for key, unit in audit["mapping"]["units"].items():
        add("Units", key, audit["inventory"]["unit"][key]["name"], unit["decision"], unit)
    for key, row in audit["researchers"].items():
        add("Researchers", key, audit["inventory"]["person"][key]["name"], "Unranked", row)
    for key, call in audit["recruitment"]["calls"].items():
        review = call["review"]
        section = {"current_call": "Current calls", "historical": "Past calls"}.get(
            review["state"], "Calls to review")
        add(section, key, audit["inventory"]["opportunity"][key]["title"],
            review["state"], dict(review, claim_reviews=call["claim_reviews"],
                                  opportunity=audit["inventory"]["opportunity"][key],
                                  fit="unassessed", urgency="unknown", readiness="unassessed",
                                  confidence="see individual claims"))
    for key, item in audit["history_signals"].items():
        add("History and signals", key, item.get("title", item.get("event", item["kind"])),
            "Signal only", item, item["evidence"])
    for key, item in audit["inventory"]["funding"].items():
        add("Funding", key, item["amount"] or "Unknown amount", "Adequacy unknown", item, item["evidence"])
    for key, claim in audit["evidence"]["claims"].items():
        section = "Deadlines" if claim["predicate"] == "deadline" else "Claims"
        add(section, key, claim["subject"] + " · " + claim["predicate"] + " · " +
            (claim["value"] or "unknown"), "Review" if claim["issues"] else claim["status"],
            claim, claim["supports"] + claim["refutes"])
    for key, item in audit["evidence"]["citations"].items():
        add("Evidence", key, item["passage"], item["retrieved"], item)
    for key, route in audit["routes"].items():
        add("Routes", key, key, f'{route["inspected"]} / {route["planned"]} inspected', route)
    for i, check in enumerate(audit["sources"]["checks"]):
        add("Sources", str(i), check["family"] + " · " + check["language"], check["status"], check)
    for section, gaps in audit["gaps"].items():
        for i, gap in enumerate(gaps):
            add("Gaps", f"{section}-{i}", section, gap["reason"], gap)
    for i, task in enumerate(audit["queue"]):
        add("Gaps", f"queue-{i}", task, "Queued", {})
    for row in plan["frontier"]:
        add("Plan", row["task"], "Frontier", "Pending", row)
    for key, cursor in plan["blocked"].items():
        add("Plan", key, "Blocked", "Pending", dict(cursor=cursor))
    for key in plan["review_tasks"]:
        add("Plan", key, "Review task", "Pending", {})
    return rows


def csv_text(value):
    # Defend also against leading whitespace, directional marks and full-width formula signs.
    value = str(value)
    for char in unicodedata.normalize("NFKC", value):
        if not char.isspace() and not unicodedata.category(char).startswith("C"):
            if char in "=+-@":
                return "'" + value
            break
    return value


def spreadsheet(view):
    out = StringIO(newline="")
    writer = csv.writer(out, quoting=csv.QUOTE_ALL)
    writer.writerow(["revision", "as_of", "coverage", "section", "id", "label", "status", "details", "citations"])
    for row in view["rows"]:
        writer.writerow([view["revision"], view["audit"]["context"]["as_of"], "partial",
                         row["section"], csv_text(row["id"]), csv_text(row["label"]), csv_text(row["status"]),
                         storage.encode(row["details"]).strip(), " ".join(row["citations"])])
    return out.getvalue()


def html(view):
    audit = view["audit"]
    context = audit["context"]
    sources = audit["sources"]["total"]
    branches = audit["branches"]
    numbers = [(audit["counts"]["person"], "Researcher IDs"), (audit["counts"]["opportunity"], "Calls"),
               (audit["recruitment"]["states"].get("current_call", 0), "Current calls"),
               (len(audit["queue"]), "Queued tasks")]
    cards = "".join(f"<div><strong>{n}</strong>{label}</div>" for n, label in numbers)
    summary = f"""<header><p>AOIS · Private offline investigation</p>
<h1>{escape(context['name'])}</h1><p>{escape(context['scope'])} · {context['as_of']}</p>
<strong>Partial coverage</strong> · procedure completed; source coverage remains incomplete.
<p>Fit, eligibility, funding adequacy and readiness remain unassessed. Confirm every call before action.</p>
<div class="counts">{cards}</div>
<p>Required units inspected {branches['inspected']} / {branches['required']} ·
Source and language checks usable {sources['usable_on_snapshot']} / {sources['planned']} ·
Attempts {sources['attempted']} / {sources['planned']} · Zero requests and $0 spent</p>
<small>Revision {view['revision']}</small></header>"""
    groups = {}
    for row in view["rows"]:
        groups.setdefault(row["section"], []).append(row)
    links = []
    sections = []
    for index, (name, rows) in enumerate(groups.items()):
        links.append(f'<a href="#group{index}">{name} ({len(rows)})</a>')
        body = []
        for row in rows:
            key = row["id"]
            anchor = ""
            if name == "Evidence":
                anchor = f' id="cite-{escape(key)}"'
            refs = " ".join(f'<a href="#cite-{escape(k)}">{escape(k)}</a>' for k in row["citations"])
            details = escape(json.dumps(row["details"], ensure_ascii=False, indent=2, sort_keys=True))
            body.append(f"""<tr{anchor}><td>{escape(key)}</td><td>{escape(row['label'])}</td>
<td>{escape(row['status'])}</td><td>{refs}<details><summary>Inspect record</summary>
<pre>{details}</pre></details></td></tr>""")
        headings = "".join(f'<th scope="col"><button>{label}</button></th>'
                           for label in ("ID", "Finding", "Status", "Details"))
        sections.append(f"""<section id="group{index}"><h2>{name} · {len(rows)}</h2>
<label>Filter {name.lower()} <input type="search"></label>
<div class="scroll" tabindex="0"><table><thead><tr>{headings}</tr></thead>
<tbody>{''.join(body)}</tbody></table></div><a href="#top">Back to summary</a></section>""")
    return (aois.ROOT / "panel/investigation.html").read_text(encoding="utf-8").replace(
        "<!-- report -->", summary + "<nav>" + "".join(links) + "</nav>" + "".join(sections))


def publish(folder, state, bundle):
    # Render only the final audit, including any stricter I14 downgrades.
    plan = bundle["plan"]
    # Match the canonical checkpoint order even if export is retried in a new interpreter.
    audit = json.loads(storage.encode(state["results"]["audit"]))
    progress = dict(state["results"]["plan"], review_tasks=plan["review_tasks"])
    view = dict(schema="aois-investigation/1", pins=state["pins"], audit=audit, plan=plan,
                records=bundle["graph"],
                rows=rows_for(audit, progress), coverage="partial", personalization="unassessed")
    view["revision"] = dossiers.revision(view)
    files = {"report.json": storage.encode(view), "report.html": html(view), "report.csv": spreadsheet(view)}
    for name, content in files.items():
        path = storage.inside(folder, name)
        if not path.exists():
            aois.create(path, content)
        onboarding.private(path)
        cases.require(path.read_bytes() == content.encode())
    storage.sync_dir(folder)
    return dict(revision=view["revision"], sha256={k: storage.digest(v.encode()) for k, v in files.items()})


def verify(folder, export):
    cases.require(set(export["sha256"]) == {"report.json", "report.html", "report.csv"})
    for name, digest in export["sha256"].items():
        path = storage.inside(folder, name)
        onboarding.private(path)
        cases.require(storage.digest(path.read_bytes()) == digest)
