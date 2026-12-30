"""Revisit raw Pilot A observations offline without a reference inventory."""
from collections import defaultdict
from pathlib import Path
import re
import sys

if __package__:
    from . import followup_a as work
else:
    import followup_a as work

from scripts.vocabulary import digest, require

pilot = work.pilot

# Prefer recall. Keep each occurrence tied to its source, never a global name index.
WORD = r"(?!(?:The|A|An|Our|This|Den|Det|Research|Group|Team|Lab|Laboratory)\b)[A-ZÆØÅ][\w'’\-]*"
NAME = rf"{WORD}(?:[ \t]+(?:(?:of|for|on|i|and|og)[ \t]+)?{WORD}){{0,7}}"
GROUP = r"(?i:(?:research[ \t]+)?(?:group|team|laboratory|lab)|forskningsgrupp(?:e|en|a)|forskingsgrupp(?:e|a))"
NAMED = re.compile(
    rf"\b{GROUP}\s+(?:(?:for|in|on|i|på|named|called)\s+)?[:“\"«]?\s*{NAME}"
    rf"|\b{NAME}(?:[ \t]+\([A-ZÆØÅ0-9-]{{2,16}}\))?[ \t]+{GROUP}\b")
ROUTES = {
    "doctoral": r"ph\.?d|doctoral|doctorate|stipendiat\w*|doktorgrad\w*",
    "masters": r"master\w*|m\.?sc|m\.?phil",
    "internship": r"interns?(?:hips?)?|praktikant\w*",
    "assistant": r"research assistants?|RA|GRA|vitenskapelig\w* assistent\w*|vitskapleg\w* assistent\w*",
    "thesis": r"thes[ie]s|oppgav\w*|oppgåv\w*",
    "postdoc": r"postdocs?\w*|postdoktor\w*",
}
INVITE = re.compile(
    r"\b(?:recruit(?:ing|ed|s)?|hir(?:e|ing|ed)|seek(?:ing|s)?|look(?:ing|s)? for|"
    r"accept(?:ing|s|ed)?|tak(?:e|ing) on|welcom(?:e|ing)|inv(?:ite|iting)|join (?:us|my|our)|"
    r"(?:open|available|vacant) (?:phd |research )?(?:positions?|openings?)|"
    r"søker|søkjer|søkte|ser etter|leter etter|leitar etter|er på utkikk etter|rekrutter\w*|tar (?:imot|inn)|tek (?:imot|inn)|"
    r"ledig\w* (?:stilling\w*|stipendiat\w*)|ønsker|ønskjer|inviter\w*)\b", re.I)
TARGET = re.compile(r"\b(?:students?|candidates?|applicants?|fellows?|positions?|applications?|"
                    r"openings?|proposals?|student\w*|kandidat\w*|søknad\w*|stilling\w*)\b", re.I)
NEGATIVE = re.compile(r"\b(?:no|never|not|cannot|without|unable|closed|filled|paused|"
                      r"ikke|ikkje|ingen|aldri|stengt|besatt|tilsett|avsluttet)\b|n['’]t\b", re.I)
PAST = re.compile(r"\b(?:was|were|previously|formerly|accepted|recruited|hired|last year|"
                  r"var|tidligere|tidlegare|søkte|rekrutterte|i fjor)\b", re.I)
VAGUE = re.compile(r"\b(?:may|might|could|sometimes|if|perhaps|hope|kanskje|mulig|mogleg|dersom)\b", re.I)
DEADLINE = re.compile(r"\b(?:deadline|apply by|closing date|søknadsfrist|frist|søk innen|søk innan)\b", re.I)


def signals(raw, person, context):
    """Retain local, verbatim statements. Never splice in a neighbouring deadline."""
    found = {}
    for sentence in re.split(r"(?<=[.!?;])\s+|\n(?![ \t]*(?i:ph\.?d|doctoral|stipendiat\w*|master\w*|students?)\b)", raw):
        line = sentence.strip()
        routes = [k for k, pattern in ROUTES.items() if re.search(rf"\b(?:{pattern})\b", line, re.I)]
        if not INVITE.search(line) or not (routes or TARGET.search(line)):
            continue
        flags = []
        if NEGATIVE.search(line):
            flags.append("negative_or_closed")
        if PAST.search(line) or any(int(year) < int(context["retrieved"][:4])
                                    for year in re.findall(r"\b(?:19|20)[0-9]{2}\b", line)):
            flags.append("past")
        if VAGUE.search(line) or re.search(
                r"\b(?:interested in|plan to|expect to|wish to|ønsker|ønskjer|planlegger|planlegg|interessert i)\b", line, re.I):
            flags.append("conditional")
        # A profile invitation must indicate a speaker, unlike an index of job titles.
        speaker = re.search(r"\b(?:I|we|my|our|jeg|eg|vi|me|min|vår)\b", line, re.I)
        if not person and not routes and not speaker:
            continue
        attributed = person and (speaker or person["name"].casefold() in line.casefold())
        if re.search(r'["“”«»]|^[^:\n]{1,60}:|\b(?:said|says|wrote|sier|sa|skrev)\b', line, re.I):
            attributed = False
        if not attributed:
            flags.append("attribution_unclear")
        if not routes:
            flags.append("route_unknown")
        if not TARGET.search(line) and not re.search(
                r"\b(?:stipendiat\w*|postdoc\w*|postdoktor\w*|interns?|assistants?|RA|GRA)\b", line, re.I):
            flags.append("target_unclear")
        found.setdefault(" ".join(line.casefold().split()), dict(
            **dict(context, person=context["person"] if attributed else None),
            excerpt=line, name=person["name"] if attributed else None, routes=routes, flags=flags,
            deadline_context=line if DEADLINE.search(line) else None,
            current="unknown", eligibility="unknown", funding="unknown"))
    for signal in found.values():
        for sentence in re.split(r"(?<=[.!?;])\s+|\n+", raw):
            if (NEGATIVE.search(sentence) and TARGET.search(sentence) and not INVITE.search(sentence)):
                signal["flags"].append("possible_conflict")
                signal["conflict_context"] = sentence.strip()
                break
    return list(found.values())


def programme_edges(graph, passages):
    """Screen each edge independently; no host or route inherits a job citation."""
    edges = []
    for key, row in graph.items():
        if row["kind"] not in ("programme", "cycle", "opportunity"):
            continue
        programme = key if row["kind"] == "programme" else row.get("programme")
        if row["kind"] == "opportunity":
            programme = graph[row["cycle"]]["programme"]
        course = graph[programme]
        target = course["unit"] if key == programme else programme
        # Narrow, explicit relations only. Manual review is still mandatory.
        title = re.escape(course["name"])
        if key == programme:
            relation = rf"{title} (?:is (?:run|offered|administered) by|tilbys av|vert tilbode av) {re.escape(graph[target]['name'])}"
        else:
            relation = rf"{re.escape(row.get('title', row.get('label')))} (?:is part of|belongs to|inngår i|er del av) {title}"
        support = []
        for item in passages:
            if item["authority"] != "issuer" or item["depth"] != "full":
                continue
            name = course["name"]
            if (course["route"] not in ("doctoral", "masters")
                    or not re.search(rf"\b(?:{ROUTES[course['route']]})\b", name, re.I)
                    or re.search(r"\b(?:department|faculty|school|division|unit|institute|office|centre|center|"
                                 r"group|team|laboratory|lab|host|institutt\w*|avdeling\w*|fakultet\w*)\b", name, re.I)
                    or not re.search(r"\b(?:program(?:me)?|degree|ph\.?d|doctorate|master['’]?s|doktorgrad)\.?$", name, re.I)):
                continue
            if row.get("route", course["route"]) != course["route"]:
                continue
            for eid in item["evidence"]:
                citation = graph[eid]
                if ({key, target} <= set(citation["subjects"]) and citation["passage"].strip() == item["raw"].strip()
                        and re.fullmatch(relation + r"[.!]?", citation["passage"].strip(), re.I)
                        and not NEGATIVE.search(citation["passage"])):
                    support.append(dict(passage=item["passage"], evidence=eid, excerpt=citation["passage"]))
        edges.append(dict(subject=key, relation="programme_unit" if key == programme else "programme",
                          target=target, state="candidate" if support else "held", citations=support))
    return edges


def discover(case, excerpts):
    _, bundle, _ = pilot.original(case)
    graph = bundle["graph"]["records"]
    originals = pilot.read(excerpts)
    projection = work.projection(graph, originals, {})
    require(originals)
    index = defaultdict(list)
    for eid, row in graph.items():
        if row["kind"] == "evidence":
            index[row["observation"], row["locator"]].append(eid)
    passages, groups, statements = [], [], []
    for observation, locations in originals.items():
        visit = graph[observation]
        source = graph[visit["source"]]
        for locator, raw in locations.items():
            evidence = sorted(index[observation, locator])
            subjects = sorted({key for eid in evidence for key in graph[eid]["subjects"]})
            pid = digest([case[1], observation, locator, raw])
            context = dict(passage=pid, observation=observation, locator=locator, source=visit["source"], evidence=evidence,
                           retrieved=visit["retrieved"], published=visit["published"], captured=visit["captured"])
            passages.append(dict(**context, raw=raw, subjects=subjects,
                                 original=source["url"], resolved=visit["resolved"],
                                 authority=source["authority"], language=visit["language"], depth=visit["depth"]))
            for match in NAMED.finditer(raw):
                name = match.group()
                if re.fullmatch(GROUP, name) or re.match(r"(?i)^(group|lab|team|laboratory) (?:and|or) ", name):
                    continue
                groups.append(dict(**context, id=digest([pid, match.start()]), name=name,
                                   offset=match.start(), state="uncertain", current="unknown", parent_context=subjects))
            people = [key for key in subjects if graph[key]["kind"] == "person"]
            key = people[0] if len(people) == 1 else None
            for signal in signals(raw, graph.get(key), dict(context, person=key)):
                if len(people) != 1 or visit["depth"] != "full":
                    signal["flags"].append("ambiguous_context")
                statements.append(signal)

    for statement in statements:
        if any(other is not statement and (other["passage"] == statement["passage"]
                                            or statement["person"] and other["person"] == statement["person"])
               and "negative_or_closed" in other["flags"]
               and (not other["routes"] or not statement["routes"] or set(other["routes"]) & set(statement["routes"]))
               for other in statements):
            statement["flags"].append("possible_conflict")
        statement["state"] = "held" if statement["flags"] else "uncertain"
    return dict(schema="aois-discovery-a/1", case_sha256=case[1], excerpts_sha256=excerpts[1],
                inventory=projection["leads"], held_assertions=projection["held"], passages=passages,
                groups=groups, recruitment=statements, programme_edges=programme_edges(graph, passages),
                coverage="partial", semantic_review_required=True, actionable=[], release_authorized=False,
                live_authorized=False, incremental_spend_usd=0)


def main():
    parser = pilot.PrivateArguments(description=__doc__, allow_abbrev=False)
    for name in ("case", "excerpts"):
        parser.add_argument("--" + name, required=True, nargs=2, metavar=("FILE", "SHA256"))
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        pilot.save_report(args.output, discover(args.case, args.excerpts))
        print("blocked")
        return 2
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError, RecursionError):
        print("Private discovery input or destination rejected.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
