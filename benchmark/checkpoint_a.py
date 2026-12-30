"""Record prospective offline Pilot A checkpoints. No key access or session control."""
from datetime import datetime, timezone
from math import ceil
from pathlib import Path
import sys

if __package__:
    from . import discovery_a as discovery
else:
    import discovery_a as discovery

from scripts.vocabulary import fields, require, text

work = discovery.work
pilot = work.pilot


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def seconds(value):
    dt = datetime.fromisoformat(value)
    require(dt.tzinfo == timezone.utc)
    return dt.timestamp()


def plan_start(plan, now):
    fields(plan, "brief_sha256 custodian operator primary alternate "
                 "deadline limits review_seconds reporting_seconds")
    require(pilot.storage.valid_hash(plan["brief_sha256"]))
    names = [plan[k] for k in ("custodian", "operator", "primary", "alternate")]
    for name in names:
        text(name)
    require(len({name.strip().casefold() for name in names}) == len(names))
    caps = plan["limits"]
    fields(caps, " ".join(work.LIMITS))
    for k, v in caps.items():
        require(pilot.count(v) <= work.LIMITS[k])
    reserve = 2 * pilot.count(plan["review_seconds"]) + pilot.count(plan["reporting_seconds"])
    require(plan["review_seconds"] and plan["reporting_seconds"])
    end = min(pilot.timestamp(plan["deadline"]).timestamp(), now + caps["elapsed_seconds"])
    require(end > now + reserve)
    return dict(start=now, last=now, end=end, discovery_stop=end - reserve, used=dict.fromkeys(caps, 0),
                phase="custody", reviewer=plan["primary"], attempts=[], step_stop=None)


def complete(review, case, reviewer, began, now):
    """Check a single whole submission structurally. Semantic scoring remains I17's job."""
    fields(review, "schema case_sha256 reference_sha256 reviewer independent blinded reviewed_at "
                   "review_seconds matches errors")
    require(review["schema"] == "aois-review-a/1" and review["reviewer"] == reviewer
            and review["case_sha256"] == case["case_sha256"]
            and review["reference_sha256"] == case["reference_sha256"]
            and review["independent"] is True and review["blinded"] is True)
    end = pilot.timestamp(review["reviewed_at"]).timestamp()
    require(0 < pilot.count(review["review_seconds"]) <= end - began and end <= now)


def reconcile(state, plan, review, case, reference, usage, reconciliation, brief, omissions):
    """Controller only, after freeze. Replay I17 with its original scores and blockers."""
    seal = state["seal"]
    require(case[1] == state["frozen"]["case_sha256"] and reference[1] == seal["reference_sha256"]
            and brief[1] == plan["brief_sha256"])
    key, ledger, split = map(pilot.read, (reference, usage, reconciliation))
    require(key["sealed_at"] == seal["sealed_at"] and key["custodian"] == plan["custodian"])
    require(pilot.timestamp(ledger["started_at"]).timestamp() == state["start"])
    prefix = ledger["actions"][:len(split["custodian_actions"])]
    require(discovery.digest(dict(started_at=ledger["started_at"], actions=prefix)) == seal["usage_sha256"])
    audit = pilot.assess(case, reference_pair=reference, usage_pair=usage, review_pair=review,
                         reconciliation_pair=reconciliation, brief_pair=brief)
    require(set(audit["missing_evidence"]) <= {"alternate_unavailable", "custody_timing_attested_only",
                                              "pre_discovery_seal_unverified"})
    stats = audit["usage"]
    custody = state["custody_used"]
    allocation = stats["reconciliation"]
    initial = dict(requests=allocation["custodian_requests"], pages=allocation["custodian_pages"],
                   retries=sum(action["retry_of"] is not None for action in prefix))
    for k, n in initial.items():
        require(n == custody[k] and n <= stats[k] <= state["used"][k])
    require(not stats["exceeded"] and not stats["metered_actions"] and not stats["spend_usd_micros"])
    require(audit["reference"]["independent"] and not audit["reference"]["unreviewed_calls"])
    absent = pilot.read(omissions)
    eligible = {x["id"] for x in key["items"] if x["eligible"]}
    require(isinstance(absent, dict) and set(absent) == eligible - pilot.read(review)["matches"].keys())
    for reason in absent.values():
        text(reason)
    return audit


def advance(plan, state, event, receipt, now, proof=None):
    """One serial writer, one irreversible switch, absolute times include every pause."""
    phase = state["phase"]
    require(state["start"] <= state["last"] <= now <= state["end"])
    used = state["used"].copy()
    used["elapsed_seconds"] = ceil(now - state["start"])
    review = plan["review_seconds"]
    report = plan["reporting_seconds"]
    primary = state["reviewer"] == plan["primary"]
    last_begin = state["end"] - review - report
    if event in ("step", "seal", "freeze"):
        require(phase in ("custody", "discovery") and now <= state["discovery_stop"])
        if state["step_stop"] is not None:
            require(now <= state["step_stop"])
        if event == "step":
            if phase == "discovery" and state["step_stop"] is None:
                state["first_discovery_step"] = now
            require(receipt["elapsed_seconds"] > 0 and
                    receipt["retries"] <= receipt["requests"] and (not receipt["pages"] or receipt["requests"] > 0))
            check = work.preflight(used, receipt, 2 * review + report)
            require(check["within_limits"] and all(n <= plan["limits"][k] for k, n in check["projected"].items()))
            state["step_start"] = now
            state["step_stop"] = now + receipt["elapsed_seconds"]
            require(state["step_stop"] <= state["discovery_stop"])
            # Charge the entire declared increment even on failure. Wall time is measured afresh.
            state["used"] = dict(check["projected"], elapsed_seconds=used["elapsed_seconds"])
        elif event == "seal":
            fields(receipt, "reference_sha256 custodian sealed_at usage_sha256 counters")
            pilot.equal(receipt["counters"], {k: v for k, v in used.items() if k != "elapsed_seconds"})
            require(phase == "custody" and state["step_stop"] is not None
                    and receipt["custodian"] == plan["custodian"]
                    and pilot.storage.valid_hash(receipt["reference_sha256"])
                    and pilot.storage.valid_hash(receipt["usage_sha256"])
                    and state["step_start"] <= pilot.timestamp(receipt["sealed_at"]).timestamp() <= now)
            state.update(phase="discovery", seal=receipt, custody_used=used.copy(), step_stop=None, sealed=now)
        else:
            require(phase == "discovery" and state["step_stop"] is not None)
            fields(receipt, "schema case_sha256 discovery_sha256")
            require(receipt["schema"] == "aois-frozen-a/1" and pilot.storage.valid_hash(receipt["case_sha256"])
                    and pilot.storage.valid_hash(receipt["discovery_sha256"]))
            state.update(phase="waiting", frozen=receipt, frozen_at=now)
    elif event == "begin":
        fields(receipt, "reviewer independent blinded unexposed")
        require(phase == "waiting" and now <= last_begin - (review if primary else 0)
                and receipt["reviewer"] == state["reviewer"]
                and receipt["independent"] is receipt["blinded"] is receipt["unexposed"] is True)
        state.update(phase="reviewing", began=now, review_stop=now + review)
    elif event == "replace":
        fields(receipt, "reviewer reason stopped isolated")
        require(primary and phase in ("waiting", "reviewing") and now <= last_begin
                and receipt["reviewer"] == plan["primary"] and receipt["reason"] in ("failed", "delayed")
                and receipt["stopped"] is True and receipt["isolated"] is True)
        state["attempts"].append(dict(reviewer=state["reviewer"], began=state.get("began"),
                                      stopped=now, outcome=receipt["reason"]))
        state.update(phase="waiting", reviewer=plan["alternate"], began=None, review_stop=None)
    elif event == "submit":
        require(phase == "reviewing" and now <= state["review_stop"] and now + report <= state["end"])
        complete(receipt, dict(state["frozen"], reference_sha256=state["seal"]["reference_sha256"]),
                 state["reviewer"], state["began"], now)
        state["attempts"].append(dict(reviewer=state["reviewer"], began=state["began"],
                                      stopped=now, outcome="submitted"))
        require(proof is not None)
        state["assessment_digest"] = discovery.digest(proof)
        state["assessment_pins"] = proof["pins"]
        state["independent_blockers"] = proof["blockers"]
        state["missing_evidence"] = proof["missing_evidence"]
        state.update(phase="reporting", report_stop=now + report)
    else:
        require(event == "finish" and phase == "reporting" and now <= state["report_stop"])
        fields(receipt, "case_sha256 review_sha256 complete reviewer discovery_sha256")
        require(receipt["reviewer"] == state["reviewer"]
                and receipt["discovery_sha256"] == state["frozen"]["discovery_sha256"])
        require(receipt["case_sha256"] == state["frozen"]["case_sha256"]
                and receipt["review_sha256"] == state["review_sha256"] and receipt["complete"] is True)
        require(proof and state["assessment_digest"] == discovery.digest(proof))
        state.update(phase="recorded")
    state["used"]["elapsed_seconds"] = used["elapsed_seconds"]
    state["last"] = now


def checkpoint(plan, directory, previous, event, receipt, extracts=None, output=None, **inputs):
    """Use one fixed directory per authorized run. A stale writer loses atomic publication."""
    proposal = pilot.read(plan)
    inputs = {k: v for k, v in inputs.items() if v is not None}
    expected = {"case", "reference", "usage", "reconciliation", "brief", "omissions"}
    if event == "finish":
        expected.update(("review", "assessment"))
    require(set(inputs) == (expected if event in ("submit", "finish") else set()))
    proof = None
    pilot.private_path(directory / "0.json", output=True)
    require((event == "freeze" and extracts and output) or
            (event != "freeze" and extracts is None and output is None))
    if event == "start":
        require(previous == "new" and receipt is None and not any(directory.iterdir()))
        moment = stamp()
        # Round down for compatibility with the whole-second I17 serial ledger.
        # All subsequent receipts keep microseconds and charge partial seconds.
        state = plan_start(proposal, int(seconds(moment)))
        state["last"] = seconds(moment)
        number = 0
    else:
        require(receipt and pilot.storage.valid_hash(previous))
        number = len(list(directory.iterdir()))
        require(number > 0)
        last = pilot.read((directory / f"{number - 1}.json", previous))
        cursor = last
        upper = seconds(last["at"])
        for i in reversed(range(number)):
            require(cursor["sequence"] == i and cursor["plan_sha256"] == plan[1]
                    and cursor["schema"] == "aois-clock-a/1")
            require(cursor["state"]["last"] == seconds(cursor["at"]) <= upper)
            upper = seconds(cursor["at"])
            if i:
                cursor = pilot.read((directory / f"{i-1}.json", cursor["previous"]))
            else:
                require(cursor["previous"] == "new" and cursor["event"] == "start")
                original = plan_start(proposal, int(upper))
                original["last"] = upper
                pilot.equal(cursor["state"], original)
        state = last["state"]
        for key in ("start", "end", "discovery_stop"):
            require(state[key] == original[key])
        payload = pilot.read(receipt)
        if event == "freeze":
            require(state["phase"] == "discovery"
                    and payload["reference_sha256"] == state["seal"]["reference_sha256"]
                    and state["step_stop"] is not None
                    and pilot.timestamp(payload["discovery_started_at"]).timestamp() >= state["first_discovery_step"]
                    and pilot.timestamp(payload["discovery_started_at"]).timestamp() > state["sealed"]
                    and pilot.timestamp(payload["frozen_at"]).timestamp() >= state["step_start"])
            pilot.equal(pilot.read(output), discovery.discover(receipt, extracts))
        if event in ("submit", "finish"):
            require(state["phase"] == ("reviewing" if event == "submit" else "reporting"))
            review = receipt if event == "submit" else inputs.pop("review")
            if event == "finish":
                require(review[1] == state["review_sha256"] and inputs["omissions"][1] == state["omissions_sha256"])
                report = pilot.read(inputs.pop("assessment"))
            proof = reconcile(state, proposal, review, **inputs)
            if event == "submit":
                state["omissions_sha256"] = inputs["omissions"][1]
            else:
                pilot.equal(proof, report)
        moment = stamp()
        now = seconds(moment)
        if event == "freeze":
            require(pilot.timestamp(payload["frozen_at"]).timestamp() <= now)
            payload = dict(schema="aois-frozen-a/1", case_sha256=receipt[1], discovery_sha256=output[1])
        advance(proposal, state, event, payload, now, proof)
        if event == "submit":
            state["review_sha256"] = receipt[1]
    result = dict(schema="aois-clock-a/1", sequence=number, previous=previous, plan_sha256=plan[1],
                  event=event, receipt_sha256=receipt[1] if receipt else None, at=moment, state=state,
                  live_authorized=False, release_authorized=False)
    destination = directory / f"{number}.json"
    pilot.save_report(destination, result)
    return result


def main():
    parser = pilot.PrivateArguments(description=__doc__, allow_abbrev=False)
    parser.add_argument("--plan", nargs=2, required=True)
    parser.add_argument("--directory", type=Path, required=True)
    parser.add_argument("--previous", required=True)
    parser.add_argument("--event", required=True, choices=("start", "step", "seal", "freeze", "begin", "replace",
                                                         "submit", "finish"))
    parser.add_argument("--receipt", nargs=2)
    for name in ("case", "reference", "usage", "reconciliation", "brief", "omissions", "review", "assessment"):
        parser.add_argument("--" + name, nargs=2)
    parser.add_argument("--extracts", nargs=2)
    parser.add_argument("--output", nargs=2, help="Pinned offline discovery report at freeze")
    try:
        result = checkpoint(**vars(parser.parse_args()))
        print(result["state"]["phase"])
        return 2
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError, RecursionError):
        print("Stop. Private checkpoint or timing rejected.", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
