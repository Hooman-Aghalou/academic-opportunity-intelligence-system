"""Offline review view. No scripts, remote assets, links to source sites or implicit approval."""
from collections import Counter
from html import escape as e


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
h2{font-size:21px;margin:26px 0 10px}p{margin:6px 0 10px}summary,a{cursor:pointer;color:#09635e;font-weight:600}
nav{display:flex;gap:12px;flex-wrap:wrap;margin-bottom:16px}
small,code{font:13px/1.6 ui-monospace,monospace}header small{color:#97dfd1;letter-spacing:1px}
article,aside{background:white;border:1px solid #d5dfe2;border-radius:12px;padding:18px;margin:12px 0}
aside{background:#fffaf0;border-color:#e4d7b8}
b{display:inline-block;background:#e6f4f3;color:#175c58;border-radius:6px;padding:2px 9px;margin:0 6px 6px 0;font-size:13px}
blockquote{border-left:3px solid #8cc4ba;margin:12px 0;padding-left:14px;white-space:pre-wrap}
summary{font-size:14px}li{margin:6px 0}ul{padding-left:22px}details{margin-top:10px}
@media(min-width:1000px){main,header>div{padding:34px}}
@media print{body{background:white}header{color:#15374a;background:white}article{break-inside:avoid}nav{display:none}}
</style><header><div><small>AOIS / PRIVATE PROFILE</small><h1>Review your background</h1>''',
             f'<p>{pending} pending &nbsp; · &nbsp; {counts["approved"]} approved &nbsp; · &nbsp; '
             f'{counts["rejected"]} rejected &nbsp; · &nbsp; {len(doc["sources"])} sources</p>',
             f'<small>REV {e(revision[:12])} &nbsp; {e(doc["saved_utc"][:10])} UTC</small></div></header><main>',
             '<p>Open the evidence below each entry. To approve, reject or correct an entry, send its ID '
             'and this revision in your AOIS chat. This page is read-only.</p>']
    groups = ["identity", "education", "publication", "service", "language", "role",
              "project", "achievement", "skill", "other"]
    parts.append('<nav><a href="#questions">Open questions</a>')
    for group in groups:
        if any(f["kind"] == group for f in facts.values()):
            parts.append(f'<a href="#{group}">{group.title()}</a>')
    parts.append('<a href="#sources">Sources</a></nav>')
    for title, values in (("Open questions", data["gaps"]), ("Interests", [
            f"{r['term']} ({r['language']}) — {r['source']}" for r in data["interests"]]),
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
            parts.append(f'<article><b>{e(decision)}</b><code>{e(key)}</code><p>{e(f["value"])}</p>')
            badges = (f["dates"], f["status"], f["basis"])
            parts.extend(f'<b>{e(v.replace("_", " "))}</b>' for v in badges if v)
            if f["terms"]:
                parts.append('<p><small>Discovery terms · ' + e(", ".join(f["terms"])) + '</small></p>')
            parts.append('<details><summary>View evidence</summary>')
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
