"""Offline review view. No scripts, remote assets, links to source sites or implicit approval."""
from collections import Counter
from html import escape as e


def directions(data):
    groups = {}
    for entry in data["interests"]:
        groups.setdefault(entry["source"], []).append(entry)
    yield '<section id="directions"><h2>Academic search directions</h2>'
    yield ('<p>Each topic can lead to opportunities on its own. The full field vocabulary stays '
           'in scope. Your professional headline and job titles do not filter results.</p>')
    if groups:
        yield '<p>These are research interests. They do not establish experience.</p>'
        for source, entries in groups.items():
            yield f'<article><h3>{e(source)}</h3>'
            for entry in entries:
                lang = e(entry["language"])
                yield f'<span class="term" lang="{lang}">{e(entry["term"])} ({lang})</span>'
            yield '</article>'
    else:
        yield '<p>No individual interests listed. Broad discovery remains available.</p>'
    yield '</section>'


def preferences(prefs):
    total = sum(len(names) for names in prefs["regions"].values())
    yield '<section id="scope"><h2>Opportunity preferences</h2>'
    yield '<p>One university per investigation. These preferences do not start a search.</p>'
    if prefs["funding"] == "any_support":
        yield ('<article><h3>Paid or funded opportunities</h3>'
               'Include salaries, stipends, scholarships, fee relief and partial support. '
               'Keep uncertain funding for follow-up and verify amounts before relying on them.</article>')
    if total:
        yield f'<article><h3>Target countries · {total}</h3>'
        for region, names in prefs["regions"].items():
            yield f'<p><strong>{e(region)} · {len(names)}</strong></p>'
            yield " ".join(f'<span class="term">{e(name)}</span>' for name in names)
        yield '</article>'
    yield '<article><h3>Timing and language tests</h3>'
    yield '<p>Start window · ' + e(prefs["start_window"] or "No date filter specified") + '</p>'
    if prefs["language_scores"] == "none_reported":
        yield ('<p>No language exam scores reported. Check each programme’s evidence requirements, '
               'waiver options and submission deadlines separately.</p>')
    elif prefs["language_scores"] == "reported":
        yield '<p>Exam results reported. Check the original evidence for scores and dates.</p>'
    yield f'<small>Applicant update · {e(prefs["as_of"])}</small></article></section>'


def render(doc, revision):
    data = doc["content"]
    facts = data["facts"]
    counts = Counter(doc["decisions"].values())
    pending = len(facts) - sum(counts.values())
    parts = ['''<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; form-action 'none'">
<title>AOIS · Private profile review</title>
<style>
*{box-sizing:border-box}body{margin:0;color:#1b3241;background:#f3f6f7;font:16px/1.55 system-ui;overflow-wrap:anywhere}
main,header>div{max-width:970px;margin:auto;padding:30px 5%}header{background:#102f40;color:white}
h1{font:normal clamp(32px,5vw,47px) Georgia,serif;margin:12px 0}
h3{margin:0 0 10px;font-size:16px}h2{font-size:21px;margin:26px 0 10px}p{margin:6px 0 10px}summary,a{cursor:pointer;color:#09635e;font-weight:600}
nav{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:16px}
small,code{font:13px/1.6 ui-monospace,monospace}header small{color:#97dfd1;letter-spacing:1px}
article,aside{background:white;border:1px solid #d5dfe2;border-radius:12px;padding:18px;margin:12px 0}
aside{background:#fffaf0;border-color:#e4d7b8}
b,.term{display:inline-block;max-width:100%;background:#e6f4f3;color:#175c58;border-radius:6px;padding:2px 9px;margin:0 6px 6px 0;font-size:13px}
.term{font-size:14px;color:#113e53;background:#e8f2f8;padding:5px 10px}
.role{font-size:18px;font-weight:600;line-height:1.4;margin-top:0}
blockquote{border-left:3px solid #8cc4ba;margin:12px 0;padding-left:14px;white-space:pre-wrap}
summary{font-size:14px}li{margin:6px 0}ul{padding-left:22px}details{margin-top:10px}
@media(min-width:1000px){main,header>div{padding:34px}}
@media print{body{background:white}header{color:#15374a;background:white}article{break-inside:avoid}nav{display:none}}
</style><header><div><small>AOIS / PRIVATE PROFILE</small><h1>Review your background</h1>''',
             f'<p>{pending} pending &nbsp; · &nbsp; {counts["approved"]} approved &nbsp; · &nbsp; '
             f'{counts["rejected"]} rejected &nbsp; · &nbsp; {len(doc["sources"])} sources</p>',
             f'<small>REV {e(revision[:12])} &nbsp; {e(doc["saved_utc"][:10])} UTC</small></div></header><main>',
             '<p>Review your search directions and CV entries below. For changes, use the record ID '
             'under View evidence and the revision above. This page is read-only.</p>']
    groups = ["identity", "education", "publication", "service", "language", "role",
              "project", "achievement", "skill", "other"]
    prefs = data.get("preferences")
    parts.append('<nav>')
    if prefs:
        parts.append('<a href="#scope">Opportunity preferences</a>')
    parts.append('<a href="#directions">Academic search directions</a>')
    if data["gaps"]:
        parts.append('<a href="#questions">Open questions</a>')
    for group in groups:
        if any(f["kind"] == group for f in facts.values()):
            parts.append(f'<a href="#{group}">{group.title()}</a>')
    parts.append('<a href="#sources">Sources</a></nav>')
    if prefs:
        parts.extend(preferences(prefs))
    parts.extend(directions(data))
    for title, values in (("Open questions", data["gaps"]),
                          ("Goals", data["goals"]), ("Constraints", data["constraints"])):
        if title == "Open questions":
            parts.append('<div id="questions"></div>')
        if values:
            parts.append(f'<aside><strong>{title}</strong><ul>')
            parts.extend(f'<li>{e(s)}</li>' for s in values)
            parts.append('</ul></aside>')
    for group in groups:
        rows = [(k, f) for k, f in facts.items() if f["kind"] == group]
        if rows:
            parts.append(f'<h2 id="{group}">{group.title()} · {len(rows)}</h2>')
        for key, f in rows:
            decision = doc["decisions"].get(key, "pending")
            parts.append(f'<article><p class="{group}">{e(f["value"])}</p><b>{e(decision)}</b>')
            if prefs and key in prefs["coauthored"]:
                parts.append('<p>Coauthorship confirmed by applicant.</p>')
            badges = (f["dates"], f["status"], f["basis"])
            parts.extend(f'<b>{e(v.replace("_", " "))}</b>' for v in badges if v)
            if f["terms"] and group != "identity":
                label = "Background topics" if decision == "approved" else "Inactive background topics"
                parts.append(f'<p><small>{label} · ' + e(", ".join(f["terms"])) + '</small></p>')
            parts.append('<details><summary>View evidence and record ID</summary>')
            parts.append(f'<p>Internal record ID <code>{e(key)}</code></p>')
            for ref in f["evidence"]:
                src = doc["sources"][ref["document"]]
                parts.append(f'<blockquote><small>{e(src["name"])} · {e(src["unit"])} '
                             f'{ref["number"]}</small>\n{e(ref["quote"])}</blockquote>')
            parts.append('</details></article>')
    parts.append('<h2 id="sources">Sources</h2>')
    for src in doc["sources"].values():
        parts.append(f'<article>{e(src["name"])} · {len(src["passages"])} {e(src["unit"])}s'
                     f'<br><code>SHA-256 {e(src["sha256"])}</code></article>')
    parts.append(f'<p><small>Profile {e(doc["profile"])}<br>Revision {e(revision)}</small></p></main></html>')
    return "".join(parts)
