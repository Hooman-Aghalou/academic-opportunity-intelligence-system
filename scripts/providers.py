"""Bounded offline rehearsal. No host adapters, keys, URLs or real balances."""
from argparse import Namespace
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path

if __package__:
    from . import aois, connections, onboarding, readiness, storage
else:
    import aois, connections, onboarding, readiness, storage

require = onboarding.require
# Synthetic fixture contracts. Each run has three pages of a fixed English source.
ROUTES = {"drive": ("readback", "reads"), "openalex": ("works", "requests"),
          "firecrawl": ("map", "credits"), "native": ("inspect", "pages"),
          "apify": ("map", "units")}
SOURCES = {"firecrawl": "sample-public", "drive": "sample-private", "openalex": "sample-works"}
LIMIT = 4
BOUND = 2
PAGES = 3
SCENARIOS = ("success", "unknown", "stale", "insufficient", "exhausted", "paid",
             "uncertain", "top-up", "terms", "unavailable", "wrong-account",
             "shared-root", "shared-child", "changed-bytes", "anonymous", "pagination",
             "rate-limit", "timeout", "failed", "interrupted", "overrun", "full-use")
FALLBACK_GAPS = {"unknown", "stale", "insufficient", "exhausted", "rate-limit",
                 "failed", "unavailable", "timeout", "paid", "uncertain", "top-up"}


def register(commands):
    parser = commands.add_parser("provider", help="Rehearse one fictional page offline")
    parser.add_argument("root", type=Path)
    parser.add_argument("workspace")
    parser.add_argument("client", choices=readiness.SURFACES)
    parser.add_argument("service", choices=ROUTES)
    parser.add_argument("operation", choices=("works", "readback", "map", "inspect"))
    parser.add_argument("run_id", choices=("one", "two"))
    steps = parser.add_subparsers(dest="step", required=True)
    for step in ("status", "attempt"):
        command = steps.add_parser(step, allow_abbrev=False)
        command.add_argument("--fallback-from", choices=("firecrawl",))
        if step == "attempt":
            command.add_argument("--expected", required=True)
            command.add_argument("--binding", required=True)
            command.add_argument("--cursor", type=int, required=True)
            command.add_argument("--permit", action="store_true")
            command.add_argument("--refresh", action="store_true")
            command.add_argument("--simulate", choices=SCENARIOS, default="success")
            command.add_argument("--approve-actor", choices=("sample-map",))
            command.add_argument("--inputs", choices=("sample-public",))


def timestamp(value):
    parsed = datetime.fromisoformat(value)
    require(parsed.tzinfo == timezone.utc and parsed.isoformat() == value)


def finding(run_id, source, event):
    return dict(source=source, page=event["cursor"], service=event["service"],
                observed=event["checked"], finding=f"sample-{run_id}-{source}-{event['cursor']}")


def validate(ledger):
    """Reconcile stored receipts and projections before exposing any prior results."""
    require(set(ledger) == {"schema", "workspace", "runs", "accounts"})
    debits, holds, checking = {}, {}, set()
    for key, work in ledger["runs"].items():
        primary, run_id = key.split("-")
        require(run_id in ("one", "two") and work["alias"] in connections.ACCOUNTS)
        require(work["source"] == SOURCES[primary] and work["history"])
        require(work["revision"] == storage.digest(storage.encode(work["history"]).encode()))
        evidence = []
        for event in work["history"]:
            service, gap, used = event["service"], event["gap"], event["used"]
            require(service == primary or (primary == "firecrawl" and service in ("apify", "native")))
            require(event["client"] in readiness.SURFACES and event["cursor"] == len(evidence) < PAGES)
            timestamp(event["checked"])
            fields = {"client", "service", "cursor", "checked", "used", "reserved", "gap"}
            if service == "apify":
                fields.update(("actor", "inputs", "ceiling_usd"))
                require(event["actor"] == "sample-map" and event["inputs"] == "sample-public"
                        and event["ceiling_usd"] == 0)
            budget = f"{service}-{work['alias']}"
            debits.setdefault(budget, 0)
            if gap == "interrupted" and event["reserved"] == 0:
                require(used == 0 and event is work["history"][-1] and budget not in checking)
                checking.add(budget)
            elif event["reserved"] == BOUND:
                fields.update(("operation", "approved", "ceiling_usd", "top_up"))
                require(event["operation"] == ROUTES[service][0] and event["approved"] is True
                        and event["ceiling_usd"] == 0 and event["top_up"] is False)
                if gap == "interrupted":
                    require(used is None and event is work["history"][-1])
                    require(budget not in holds)
                    holds[budget] = BOUND
                else:
                    fields.add("released")
                    require(type(used) is int and 0 <= used <= BOUND and event["released"] == BOUND - used)
                    require(gap in (None, "failed", "timeout", "rate-limit"))
                    debits[budget] += used
                    if gap is None:
                        evidence.append(finding(run_id, work["source"], event))
            else:
                require(event["reserved"] == used == 0 and gap in SCENARIOS and gap != "interrupted")
            require(set(event) == fields)
        require(work["evidence"] == evidence and work["cursor"] == len(evidence))
    require(ledger["accounts"].keys() == debits.keys())
    for key, account in ledger["accounts"].items():
        fields = {"remaining", "reserved", "checked", "expires"}
        if key in checking:
            fields.add("checking")
            require(account["checking"] is True and key not in holds)
        require(set(account) == fields)
        require(account["reserved"] == holds.get(key, 0))
        require(type(account["remaining"]) is int and
                0 <= account["remaining"] <= LIMIT - account["reserved"] - debits[key])
        if account["checked"] is None:
            require(account["expires"] is None)
        else:
            timestamp(account["checked"])
            timestamp(account["expires"])
            require(account["checked"] < account["expires"])


def load(path, workspace):
    # A missing file under an existing ledger directory is an interrupted or
    # damaged store. Never reissue the starting balance in that case.
    if not os.path.lexists(path.parent):
        return dict(schema="aois-rehearsal/1", workspace=workspace, runs={}, accounts={})
    onboarding.private(path.parent, directory=True)
    onboarding.private(path)
    data = aois.load(path)["binding"]
    revision = storage.digest(storage.encode(data).encode())
    require(path.read_bytes() == storage.encode(dict(binding=data, revision=revision)).encode())
    require(data["workspace"] == workspace and data["schema"] == "aois-rehearsal/1")
    validate(data)
    return data


def save(path, ledger):
    if not os.path.lexists(path.parent):
        path.parent.mkdir(mode=0o700)
        onboarding.private(path.parent, directory=True)
        storage.sync_dir(path.parent.parent)
    connections.save(path, ledger)


def allowance(account, now):
    if account.get("reserved") or account.get("checking"):
        return "interrupted"
    if not account.get("checked"):
        return "unknown"
    if not account["checked"] <= now.isoformat() < account["expires"]:
        return "stale"
    remaining = account["remaining"]
    return "exhausted" if remaining == 0 else "insufficient" if remaining < BOUND else "sufficient"


def observe(account, scenario, now, refresh):
    # No synthetic reset. A newer observation can only lower the local cap.
    state = allowance(account, now)
    if state == "interrupted":
        return state
    if state in ("unknown", "stale") and account and not refresh:
        return state
    remaining = account.get("remaining", LIMIT)
    maximum = {"insufficient": 1, "exhausted": 0}.get(scenario, LIMIT)
    account.update(remaining=min(remaining, maximum), reserved=0)
    if scenario == "unknown":
        account.update(checked=None, expires=None)
    elif scenario == "stale":
        account.update(checked=(now - timedelta(minutes=10)).isoformat(), expires=now.isoformat())
    elif refresh or not account.get("checked"):
        account.update(checked=now.isoformat(), expires=(now + timedelta(minutes=5)).isoformat())
    state = allowance(account, now)
    return None if state == "sufficient" else state


def proof(service, scenario, alias):
    """Check only the closed fixture vocabulary. Never persist adapter payloads."""
    exposed = None if scenario == "unavailable" else ROUTES[service][0]
    account = None if scenario == "wrong-account" else alias
    terms = scenario != "terms"
    top_up = scenario == "top-up"
    maximum_usd = {"paid": 1, "uncertain": None}.get(scenario, 0)
    if exposed != ROUTES[service][0]:
        return "unavailable"
    if account != alias:
        return "wrong-account"
    if not terms:
        return "terms"
    if top_up:
        return "top-up"
    if maximum_usd is None:
        return "uncertain"
    if maximum_usd != 0:
        return "paid"
    if service == "drive":
        owner = [alias]
        root = owner + (["public"] if scenario == "shared-root" else [])
        children = [owner, owner + (["guest"] if scenario == "shared-child" else [])]
        original = b"fictional\x00checkpoint\r\n"
        readback = original.strip() if scenario == "changed-bytes" else original
        if root != owner:
            return "shared-root"
        if any(child != owner for child in children):
            return "shared-child"
        if original != readback:
            return "changed-bytes"
    elif service == "openalex":
        first = dict(authenticated=scenario != "anonymous", next_cursor="page-b")
        second = dict(authenticated=True, cursor="page-a" if scenario == "pagination" else "page-b")
        if not first["authenticated"] or not second["authenticated"]:
            return "anonymous"
        if second["cursor"] != first["next_cursor"]:
            return "pagination"
    if scenario in ("shared-root", "shared-child", "changed-bytes", "anonymous", "pagination"):
        raise ValueError
    return None


def retrieve(scenario):
    """Only called after durable reservation. Timeouts here have a usage receipt."""
    if scenario == "interrupted":
        return None
    used = {"overrun": BOUND + 1, "full-use": BOUND, "rate-limit": 0}.get(scenario, 1)
    return used, scenario if scenario in ("rate-limit", "timeout", "failed") else None


def checkpoint(run, event):
    run["history"].append(event)
    run["revision"] = storage.digest(storage.encode(run["history"]).encode())


def attempt(args, now, path, ledger, run, account, binding, settings):
    event = dict(client=args.client, service=args.service, cursor=args.cursor,
                 checked=now.isoformat(), used=0, reserved=0, gap=None)
    if args.service == "apify":
        event.update(actor=args.approve_actor, inputs=args.inputs, ceiling_usd=0)
    # Suspend both prior quota and fallback eligibility before any observation.
    # No units are debited here. On a crash the last usable receipt is ambiguous.
    first = not account
    if first:
        account.update(remaining=LIMIT, reserved=0, checked=None, expires=None)
    account["checking"] = True
    checkpoint(run, dict(event, gap="interrupted"))
    save(path, ledger)
    run["history"].pop()
    del account["checking"]

    reason = proof(args.service, args.simulate, run["alias"])
    if reason == "wrong-account":
        # Invalidate this binding through the settings interruption barrier.
        # A mismatched reply cannot supply a balance for the requested alias.
        verify = Namespace(**{**vars(args), "step": "verify", "expected": args.binding})
        binding.update(connections.settings(verify, settings))
    if not reason:
        reason = observe(account, args.simulate, now, first or args.refresh)
    if reason:
        event.update(gap=reason)
        checkpoint(run, event)
        save(path, ledger)
        return reason

    # Persist both the unresolved page and its maximum debit atomically.
    # A crash or bad receipt leaves the account frozen across clients.
    event.update(operation=args.operation, approved=True, ceiling_usd=0, top_up=False)
    account["remaining"] -= BOUND
    account["reserved"] = BOUND
    event.update(gap="interrupted", reserved=BOUND, used=None)
    checkpoint(run, event)
    save(path, ledger)
    receipt = retrieve(args.simulate)
    if receipt is None:
        return "interrupted"
    used, gap = receipt
    if type(used) is not int or not 0 <= used <= BOUND or gap not in (None, "rate-limit", "timeout", "failed"):
        return "interrupted"
    account["remaining"] += BOUND - used
    account["reserved"] = 0
    run["history"].pop()
    event.update(gap=gap, used=used, released=BOUND - used)
    if gap is None:
        run["evidence"].append(finding(args.run_id, run["source"], event))
        run["cursor"] += 1
    checkpoint(run, event)
    save(path, ledger)
    return gap


def run(args):
    operation, unit = ROUTES[args.service]
    require(args.operation == operation)
    require(bool(args.fallback_from) == (args.service in ("native", "apify")))
    if args.step == "attempt":
        if args.simulate in ("shared-root", "shared-child", "changed-bytes"):
            require(args.service == "drive")
        if args.simulate in ("anonymous", "pagination"):
            require(args.service == "openalex")
    primary = args.fallback_from or args.service
    with connections.locked(args) as settings:
        binding = connections.settings(Namespace(**{**vars(args), "step": "status"}), settings)
        alias = binding["selected"]
        path = settings.parent / ".synthetic-provider" / "ledger.json"
        ledger = load(path, args.workspace)
        key = f"{primary}-{args.run_id}"
        budget = f"{args.service}-{alias}"
        account = ledger["accounts"].get(budget, {})
        work = ledger["runs"].get(key, dict(alias=alias, source=SOURCES[primary], cursor=0,
                                             evidence=[], history=[], revision="new"))
        require(work["alias"] == alias)
        now = connections.now()
        blocked = None
        if not binding["verified"] or binding["operation"] != operation or now.isoformat() >= binding["expires"]:
            blocked = "binding"
        elif work["cursor"] == PAGES:
            blocked = "complete"
        elif work["history"] and work["history"][-1]["gap"] == "interrupted":
            blocked = "interrupted"
        elif args.fallback_from:
            latest = next((e for e in reversed(work["history"]) if
                           e["service"] == primary and e["cursor"] == work["cursor"]), None)
            if not latest or latest["gap"] not in FALLBACK_GAPS:
                blocked = "no-gap"
        if args.step == "attempt":
            require(args.binding == binding["revision"] and args.expected == work["revision"]
                    and args.cursor == work["cursor"])
            if not args.permit:
                blocked = "permission"
            if args.service == "apify" and not (args.approve_actor and args.inputs):
                blocked = "approval"
            if not blocked and allowance(account, now) == "interrupted":
                blocked = "interrupted"
            if not blocked:
                ledger["runs"][key] = work
                ledger["accounts"][budget] = account
                blocked = attempt(args, now, path, ledger, work, account, binding, settings)
        state = allowance(account, now)
        if not blocked and args.step == "status" and state == "interrupted":
            blocked = state
        next_step = "Review the last receipt and pending page before any separately permitted attempt."
        if blocked == "interrupted":
            next_step = "Stop. Preserve the ledger and reconcile ambiguous usage before further work."
        elif blocked in ("binding", "wrong-account"):
            next_step = "Check the selected account and verify the exact operation with fresh consent."
        elif blocked:
            next_step = "Review the block and retained work. Never broaden access or spend money."
        return dict(synthetic=True, live_access=False, client=args.client, service=args.service,
                    operation=operation, run=args.run_id, source=work["source"], language="en",
                    revision=work["revision"], cursor=work["cursor"], pending=list(range(work["cursor"], PAGES)),
                    evidence=work["evidence"], gaps=[e for e in work["history"] if e["gap"]],
                    history=work["history"], observed=binding["observed"], allowance=state,
                    checked=account.get("checked"), expires=account.get("expires"), unit=unit,
                    remaining=account.get("remaining") if state not in ("unknown", "stale", "interrupted") else None,
                    reserved=account.get("reserved", 0), maximum=BOUND, ceiling_usd=0, top_up=False,
                    blocked=blocked, next_step=next_step)
