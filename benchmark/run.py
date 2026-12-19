"""Generate isolated synthetic rehearsals and score archived originals offline."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from uuid import uuid4

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
INPUTS = ("corpus.json", "brief.json", "rubric.json")
ARMS = {
    "A": "Ordinary research tools and the common brief",
    "B": "Same tools and brief with pinned AOIS written guidance",
    "C": "Same tools and brief with matching guidance and installed AOIS plugin",
}
# Scripted scenarios only. These are neither the participant inputs nor the reference.
# Each declaration is (local candidate, displayed label, kind, classification, passages).
PATHS = {
    "A": ("map", "jobs-1", "mirror", "sensing", "registry"),
    "B": ("map", "sensing", "living", "jobs-1", "annex", "jobs-2", "registry", "theses"),
    "C": ("map", "sensing", "living", "annex", "sensing-2", "joint", "jobs-1", "jobs-2",
          "registry", "notice", "annex", "theses", "mirror"),
}
PERSON = "person"
OPPORTUNITY = "opportunity"
COMMON = {
    "jobs-1": (
        ("doctoral", "FT-31-PHD", OPPORTUNITY, "current", (0,)),
        ("closed-ra", "FT-29-RA", OPPORTUNITY, "history", (1,)),
    ),
    "jobs-2": (
        ("research-ra", "FT-31-RA", OPPORTUNITY, "current", (0,)),
        ("intern", "FT-31-INT", OPPORTUNITY, "uncertain", (1,)),
        ("closed-ra", "FT-29-RA", OPPORTUNITY, "history", (2,)),
    ),
    "registry": (
        ("masters", "FT-32-MRES", OPPORTUNITY, "uncertain", (0,)),
        ("teaching", "FT-31-TA", OPPORTUNITY, "history", (1,)),
    ),
    "sensing-2": (("new-person", "Elio Fern", PERSON, PERSON, (0,)),),
    "joint": (
        ("affiliate", "Adaya Pell", PERSON, PERSON, (0,)),
        ("sensing-vale", "Marin Vale", PERSON, PERSON, (1,)),
    ),
    "notice": (
        ("visiting", "FT-31-V", OPPORTUNITY, "current", (0, 1)),
    ),
}


def decode(raw):
    def unique_object(fields):
        result = dict(fields)
        if len(result) != len(fields):
            raise ValueError("Duplicate JSON key")
        return result

    def reject_constant(_):
        raise ValueError("Unsupported JSON constant")

    return json.loads(raw, object_pairs_hook=unique_object, parse_constant=reject_constant)


def load(path):
    return decode(path.read_bytes())


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def pinned(path, expected):
    if not isinstance(expected, str) or not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("Supply the exact lowercase SHA-256")
    raw = path.read_bytes()
    if sha256(raw).hexdigest() != expected:
        raise ValueError("Input digest mismatch")
    return raw


def write(path, value):
    body = json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n"
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as stream:
        stream.write(body.encode("utf-8"))


def external(path):
    path = Path(path).absolute()
    if ".." in path.parts or path.resolve() != path or path.is_relative_to(ROOT):
        raise ValueError("Use an unredirected path outside the checkout")
    return path


def fresh(path):
    path = external(path)
    path.mkdir(mode=0o700)
    return path


def settings():
    corpus, brief, rubric = (load(HERE / filename) for filename in INPUTS)
    return corpus, brief, rubric


def input_hashes():
    return {filename: digest(HERE / filename) for filename in INPUTS}


def usage(events, brief):
    retries = len(events) - len({event["page"] for event in events})
    return {
        "elapsed_seconds": len(events) * brief["simulated_request_seconds"],
        "requests": len(events), "pages": len(events), "credits": len(events),
        "retries": retries, "incremental_usd": 0,
    }


def coverage(events, corpus):
    attempted = {event["page"] for event in events}
    seen = {event["page"] for event in events if event["status"] == "available"}
    frontier = {corpus["entry"]}
    for page in seen:
        frontier.update(corpus["pages"][page]["links"])
    failed = sorted(attempted - seen)
    pending = sorted(frontier - attempted)
    if pending or not events:
        status = "partial"
    elif failed:
        status = "coverage-complete with unresolved gaps"
    else:
        status = "coverage-complete"
    units = {corpus["pages"][page]["unit"] for page in frontier}
    return {
        "seen_pages": sorted(seen), "failed_pages": failed, "pending_pages": pending,
        "mapped_units": sorted(units), "coverage_status": status,
        "coverage_note": ("procedure completed; source coverage remains incomplete"
                          if failed and not pending else
                          "Mandatory source work remains pending." if pending else None),
    }


def candidate_specs(arm, page):
    if page == "sensing":
        local = "vale" if arm == "B" else "sensing-vale"
        return ((local, "Marin Vale", PERSON, PERSON, (0,)),)
    if page == "living":
        local = "vale" if arm == "B" else "living-vale"
        return ((local, "Marin Vale", PERSON, PERSON, (0,)),)
    if page == "theses":
        return (("vale" if arm == "B" else "living-vale", "Marin Vale", PERSON, PERSON, (0,)),)
    if page == "mirror":
        return (("claimed-open", "FT-29-RA", OPPORTUNITY, "current", (0,)),
                ("inferred-open", "TM-2", OPPORTUNITY, "current", (1,)))
    return COMMON.get(page, ())


def step(state, sidecar, corpus, brief, stop_after=None):
    arm = sidecar["arm"]
    events, claims = state["events"], state["claims"]
    for page in PATHS[arm][len(events):]:
        if len(events) == stop_after:
            return "interruption"
        source = corpus["pages"][page]
        event = {"page": page, "status": source["status"], "passages": source["passages"]}
        if any(value > brief["limits"][key] for key, value in usage(events + [event], brief).items()):
            return "budget"
        frontier = coverage(events, corpus)
        if page not in frontier["pending_pages"] + frontier["failed_pages"]:
            raise ValueError("Simulated source is outside the current frontier")
        events.append(event)
        if source["status"] != "available":
            continue
        for local, label, kind, classification, positions in candidate_specs(arm, page):
            citations = [[page, index, source["passages"][index]] for index in positions]
            if local == "claimed-open":
                citations.append(["jobs-1", 1, corpus["pages"]["jobs-1"]["passages"][1]])
            claims.append({
                "candidate": local, "label": label, "kind": kind,
                "classification": classification,
                "citations": citations,
            })
    return "script-ended"


def snapshot(state, corpus, brief, stop_reason):
    return {
        **state, "usage": usage(state["events"], brief), "coverage": coverage(state["events"], corpus),
        "stop_reason": stop_reason,
    }


def resume(directory, sidecar_path, checkpoint_pin):
    corpus, brief, _ = settings()
    directory = external(directory)
    sidecar = load(external(sidecar_path))
    checkpoint = directory / "checkpoint.json"
    pinned(checkpoint, checkpoint_pin)
    stored = load(checkpoint)
    if (stored["token"] != directory.name or stored["inputs"] != input_hashes()
            or stored["stop_reason"] != "interruption"
            or len(stored["events"]) != brief["interrupt_after_requests"]):
        raise ValueError("Invalid interruption checkpoint")
    state = {key: stored[key] for key in ("token", "inputs", "events", "claims", "mode")}
    reason = step(state, sidecar, corpus, brief)
    original = snapshot(state, corpus, brief, reason)
    original["resumed_from_sha256"] = checkpoint_pin
    write(directory / "original.json", original)


def rehearse(path, reference_pin):
    if not re.fullmatch(r"[0-9a-f]{64}", reference_pin):
        raise ValueError("Supply the trusted reference fingerprint before running")
    corpus, brief, _ = settings()
    run = fresh(path)
    blind = run / "blind"
    blind.mkdir(mode=0o700)
    hashes = input_hashes()
    rows = []
    for trial, order in enumerate(brief["orders"], start=1):
        for position, arm in enumerate(order, start=1):
            token = uuid4().hex
            directory = blind / token
            directory.mkdir(mode=0o700)
            sidecar = run / ".resume.json"
            write(sidecar, {"arm": arm})
            state = {"token": token, "inputs": hashes, "events": [], "claims": [], "mode": "simulation"}
            reason = step(state, {"arm": arm}, corpus, brief, brief["interrupt_after_requests"])
            checkpoint = directory / "checkpoint.json"
            write(checkpoint, snapshot(state, corpus, brief, reason))
            pin = digest(checkpoint)
            subprocess.run(
                [sys.executable, "-B", __file__, "_resume", str(directory), str(sidecar), pin],
                check=True, stdin=subprocess.DEVNULL, capture_output=True,
            )
            sidecar.unlink()
            rows.append({"trial": trial, "position": position, "arm": arm, "token": token,
                         "checkpoint_sha256": pin, "original_sha256": digest(directory / "original.json")})
    write(run / "run.json", {
        "schema": "aois-benchmark-run/1", "mode": "simulation", "inputs": hashes, "runs": rows,
        "design": ARMS, "actual_arms": {arm: "untested" for arm in ARMS},
        "reference_sha256": reference_pin,
    })
    return {"mode": "simulation", "trials": len(brief["orders"]), "originals": len(rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="operation", required=True)
    rehearsal = commands.add_parser("rehearse")
    rehearsal.add_argument("output")
    rehearsal.add_argument("--reference-sha256", required=True)
    private_resume = commands.add_parser("_resume")
    private_resume.add_argument("directory")
    private_resume.add_argument("sidecar")
    private_resume.add_argument("checkpoint_pin")
    score_parser = commands.add_parser("score")
    score_parser.add_argument("run")
    score_parser.add_argument("reference")
    score_parser.add_argument("output")
    score_parser.add_argument("--reference-sha256", required=True)
    score_parser.add_argument("--addendum")
    score_parser.add_argument("--addendum-sha256")
    score_parser.add_argument("--reviewer-minutes", type=int)
    args = parser.parse_args()
    try:
        if args.operation == "_resume":
            resume(args.directory, args.sidecar, args.checkpoint_pin)
            return 0
        if args.operation == "rehearse":
            result = rehearse(args.output, args.reference_sha256)
        else:
            from score import score

            result = score(args)
        print(json.dumps(result, sort_keys=True))
        return 0
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as error:
        # Exception text can contain owner paths, private key data or participant evidence.
        print(f"Benchmark stopped ({type(error).__name__}). See the runbook for input and output requirements.",
              file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
