"""Read-only projection of synthetic connections and shared rehearsal receipts."""
from argparse import Namespace
from datetime import datetime
from pathlib import Path

if __package__:
    from . import aois, connections, dossiers, providers, readiness, storage
else:
    import aois, connections, dossiers, providers, readiness, storage


SCHEMA = "aois-health/1"
GAPS = set(providers.SCENARIOS) - {"success", "overrun", "full-use"}


def register(commands):
    parser = commands.add_parser("health", help="Export private offline connection health")
    parser.add_argument("root", type=Path)
    parser.add_argument("workspace")
    parser.add_argument("client", choices=readiness.SURFACES)
    parser.add_argument("output", type=Path)


def require(condition):
    if not condition:
        raise ValueError


def stamp(value):
    providers.timestamp(value)
    require(len(value) == 25)
    return datetime.fromisoformat(value)


def row(service, observed, operation, checked, expires, balanceChecked, balanceExpires,
        used, reserved, remaining, allowance, gaps, *, now):
    """Derive all labels from closed vocabularies. Also used to check imports."""
    route, unit = providers.ROUTES[service]
    scopes = connections.SERVICES[service][2]
    require(observed in connections.REMEDY)
    require(operation in scopes if observed != "visible" else operation is None)
    require((checked is None) == (observed in ("visible", "selected", "disabled", "interrupted")))
    require((expires is not None) == (observed in (*connections.GRANTED, "expired")))
    if checked is not None:
        require(stamp(checked) <= now)
    if expires is not None:
        require(stamp(expires) > now if observed in connections.GRANTED else stamp(expires) <= now)
        require(expires >= checked)
    require((balanceChecked is None) == (balanceExpires is None))
    if balanceChecked is not None:
        require(stamp(balanceChecked) <= now and stamp(balanceExpires) > stamp(balanceChecked))
    require(isinstance(gaps, list) and gaps == sorted(set(gaps)) and set(gaps) <= GAPS)
    require(type(used) is int and type(reserved) is int and reserved in (0, providers.BOUND))
    require(0 <= used <= providers.LIMIT - reserved)
    if operation is None:
        require(not gaps and not used and not reserved and allowance == "unknown")
    if allowance == "interrupted":
        require(remaining is None)
    else:
        require(not reserved and "interrupted" not in gaps)
        if balanceChecked is None or balanceExpires <= now.isoformat():
            require(remaining is None)
        else:
            require(type(remaining) is int and 0 <= remaining <= providers.LIMIT - used)
        require(allowance == providers.allowance(dict(checked=balanceChecked, expires=balanceExpires,
                                                     remaining=remaining), now))
    blocked = observed != "verified" or operation != route or allowance != "sufficient" or bool(gaps)
    return dict(service=service, observed=observed, operation=operation, scope=scopes.get(operation),
                enabled=observed not in ("visible", "selected", "disabled"),
                authorized=observed in connections.GRANTED, verified=observed == "verified",
                checked=checked, expires=expires, route=route, unit=unit, used=used, reserved=reserved,
                balanceChecked=balanceChecked, balanceExpires=balanceExpires, remaining=remaining,
                allowance=allowance, maximum=providers.BOUND, gaps=gaps,
                readiness="blocked" if blocked else "fallback-only" if service in ("native", "apify") else "review")


def snapshot(client, as_of, services):
    require(client in readiness.SURFACES)
    data = dict(schema=SCHEMA, client=client, asOf=as_of, services=services,
                synthetic=True, live_access=False, ceiling_usd=0, top_up=False)
    return dict(data, revision=storage.digest(storage.encode(data).encode()))


def validate(data):
    now = stamp(data["asOf"])
    rows = data["services"]
    require(isinstance(rows, list) and len(rows) == len(connections.SERVICES))
    fields = ("observed", "operation", "checked", "expires", "balanceChecked", "balanceExpires",
              "used", "reserved", "remaining", "allowance", "gaps")
    expected = [row(service, *(record[key] for key in fields), now=now)
                for service, record in zip(connections.SERVICES, rows)]
    require(storage.encode(data) == storage.encode(snapshot(data["client"], data["asOf"], expected)))


def project(service, binding, ledger, now):
    alias = binding["selected"]
    account = ledger["accounts"].get(f"{service}-{alias}", {})
    state = providers.allowance(account, now)
    remaining = account.get("remaining") if state in ("sufficient", "insufficient", "exhausted") else None
    used, gaps = 0, set()
    for work in ledger["runs"].values():
        if work["alias"] != alias:
            continue
        # Costs are shared across clients. Only show this client's unresolved
        # errors on the pending page, never run IDs, page numbers or raw events.
        gap = None
        for event in work["history"]:
            if event["service"] != service:
                continue
            require(stamp(event["checked"]) <= now)
            if event["used"] is not None:
                require(type(event["used"]) is int)
                used += event["used"]
            if event["client"] == binding["client"] and event["cursor"] == work["cursor"]:
                gap = event["gap"]
        if gap:
            gaps.add(gap)
    return row(service, binding["observed"], binding["operation"], binding["checked"],
               binding["expires"], account.get("checked"), account.get("expires"),
               used, account.get("reserved", 0), remaining, state, sorted(gaps), now=now)


def run(args):
    require(args.output.suffix.lower() == ".json")
    dossiers.private_path(args.output)
    # The same workspace marker serializes every service, run and client.
    status = Namespace(**vars(args), step="status", service="drive")
    with connections.locked(status) as path:
        now = connections.now()
        ledger = providers.load(path.parent / ".synthetic-provider" / "ledger.json", args.workspace)
        rows = []
        for service in connections.SERVICES:
            status.service = service
            settings = path.with_name(f".synthetic-{args.client}-{service}.json")
            binding = connections.settings(status, settings, moment=now)
            rows.append(project(service, binding, ledger, now))
        data = snapshot(args.client, now.isoformat(), rows)
        validate(data)
    aois.create(args.output, storage.encode(data))
    return dict(created=True, schema=SCHEMA, revision=data["revision"], synthetic=True, live_access=False)
