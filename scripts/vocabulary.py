"""Deterministic field expansion. No network, ranking, or applicant assumptions."""
from collections import defaultdict
from hashlib import sha256
import json
import re
import unicodedata

if __package__:
    from .aois import ROOT, create, load, unique_fields, invalid_number
else:
    from aois import ROOT, create, load, unique_fields, invalid_number


def technical():
    return json.loads((ROOT / "config/fields/technical.json").read_text(encoding="utf-8"),
                      object_pairs_hook=unique_fields, parse_constant=invalid_number)


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def require(ok):
    if not ok:
        raise ValueError("Invalid vocabulary or interest request.")


def fields(obj, names):
    require(isinstance(obj, dict) and set(obj) == set(names.split()))


def text(s):
    require(isinstance(s, str))
    # Preserve the non-joining character used in Persian.
    plain = s.replace("\u200c", "")
    require(plain.strip() and plain.isprintable())


def language(tag):
    require(isinstance(tag, str) and re.fullmatch(r"[a-z]{2,3}(-[A-Za-z0-9]{2,8})*", tag))


def items(values):
    require(isinstance(values, list))
    for value in values:
        text(value)
    require(len(set(values)) == len(values))


def normalize(s):
    folded = unicodedata.normalize("NFKC", s).casefold()
    return " ".join(re.sub("[-‐‑–—]", " ", folded).split())


def labels(c):
    yield "label", "en", c["label"]
    for field in ("aliases", "phrases", "acronyms", "locations"):
        for phrase in c[field]:
            yield field, "en", phrase
    for tool in c.get("tools", {}):
        yield "tools", "en", tool
    for lang, words in c["translations"].items():
        for word in words:
            yield "translations", lang, word


INVERSE = {"broader": "narrower", "narrower": "broader", "related": "related",
           "method": "method_for", "modality": "modality_for", "application": "application_of"}


def index(pack):
    fields(pack, "schema id version source concepts")
    require(pack["schema"] == "aois-field/1")
    for key in ("id", "version", "source"):
        text(pack[key])
    concepts = pack["concepts"]
    require(isinstance(concepts, dict) and concepts)
    lookup, edges = defaultdict(set), defaultdict(set)
    for key, c in concepts.items():
        text(key)
        fields(c, "label facet aliases phrases acronyms translations locations relations"
               + (" tools" if isinstance(c, dict) and "tools" in c else ""))
        text(c["label"])
        text(c["facet"])
        for attr in ("aliases", "phrases", "locations"):
            items(c[attr])
        for mapping in (c["acronyms"], c.get("tools", {})):
            require(isinstance(mapping, dict))
            for short, context in mapping.items():
                text(short)
                text(context)
                require(normalize(short) != normalize(context))
        require(isinstance(c["translations"], dict) and isinstance(c["relations"], dict))
        for lang, words in c["translations"].items():
            language(lang)
            items(words)
            require(words)
        for relation, targets in c["relations"].items():
            require(relation in INVERSE)
            items(targets)
            for target in targets:
                require(target in concepts and key != target)
                edges[key].add((relation, target))
                edges[target].add((INVERSE[relation], key))
        for kind, lang, phrase in labels(c):
            require(normalize(phrase))
            lookup[normalize(phrase)].add((key, kind, lang, phrase))
    return lookup, edges


def expand(pack, request):
    lookup, edges = index(pack)
    fields(request, "schema scope include_all languages seeds")
    require(request["schema"] == "aois-interests/1" and type(request["include_all"]) is bool)
    text(request["scope"])
    items(request["languages"])
    for lang in request["languages"]:
        language(lang)
    require(isinstance(request["seeds"], list) and (request["seeds"] or request["include_all"]))
    concepts = pack["concepts"]
    paths, queries, review = defaultdict(list), {}, []

    def queue(phrase, lang, channel, reason, needs_review=False):
        # Deduplicate identical tasks only. Spelling, accents and case can change retrieval.
        uid = digest([phrase, lang, channel])
        long = len(phrase) > 120 or len(phrase.split()) > 12
        status = "review" if needs_review or long else "unsearched"
        row = queries.setdefault(uid, dict(id=uid, text=phrase, language=lang, channel=channel,
                                           status=status, reasons=[]))
        if status == "review":
            row["status"] = status
        row["reasons"].append(reason)

    if request["include_all"]:
        for key in concepts:
            paths[key].append(dict(relation="catalog"))
    for number, seed in enumerate(request["seeds"]):
        fields(seed, "term language origin source")
        require(seed["origin"] in ("background", "interest", "discovered"))
        text(seed["source"])
        language(seed["language"])
        term = seed["term"]
        text(term)
        matches = sorted(lookup.get(normalize(term), ()))
        if not matches:
            review.append(dict(seed=number, issue="unmapped"))
            queue(term, seed["language"], "research", dict(seed=number, family="proposal"),
                  needs_review=True)
            continue
        if len({m[0] for m in matches}) > 1:
            review.append(dict(seed=number, issue="multiple_concepts"))
        if any(m[1] == "acronyms" for m in matches):
            review.append(dict(seed=number, issue="verify_acronym_context"))
        for key, kind, lang, phrase in matches:
            trace = dict(seed=number, via=key, matched_as=kind, label=phrase, language=lang)
            paths[key].append(dict(trace, relation="seed"))
            for relation, target in sorted(edges[key]):
                paths[target].append(dict(trace, relation=relation))

    pending = set()
    for key in sorted(paths):
        c = concepts[key]
        for kind, lang, phrase in labels(c):
            channel = "units" if kind == "locations" else "research"
            if kind in ("acronyms", "tools"):
                phrase = f"{phrase} {c[kind][phrase]}"
            reason = dict(concept=key, family=kind)
            if kind == "translations":
                reason.update(method="pack_suggestion", confidence="unverified")
            queue(phrase, lang, channel, reason)
        for lang in request["languages"]:
            if lang != "en" and lang not in c["translations"]:
                review.append(dict(concept=key, issue="missing_translation", language=lang))
        for relation, target in edges[key]:
            if target not in paths:
                pending.add((key, relation, target))

    return dict(schema="aois-expansion/1", request=request,
                pack={k: pack[k] for k in ("id", "version", "source")}, pack_sha256=digest(pack),
                policy="catalog-if-requested plus one hop from each matched seed",
                paths=dict(paths), queries=list(queries.values()), review=review,
                frontier=[dict(via=a, relation=b, concept=c) for a, b, c in sorted(pending)],
                executed=0)


def run(args):
    result = expand(technical() if args.pack is None else load(args.pack), load(args.request))
    create(args.output, json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print(f"AOIS | {len(result['paths'])} concepts | {len(result['queries'])} candidates | "
          f"{len(result['review'])} review items | 0 searches executed")
