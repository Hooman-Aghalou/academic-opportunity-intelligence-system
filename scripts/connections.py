"""Offline settings for fictional accounts. Never resolve host credentials."""
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
import uuid

if __package__:
    from . import aois, onboarding, readiness, storage
else:
    import aois, onboarding, readiness, storage


# Deliberately synthetic permissions. No live routes or provider scope claims.
SERVICES = {
    "drive": ("Share private checkpoints", "Private bundle and folder selection",
              {"inspect": "folder.read", "readback": "file.read"}),
    "native": ("Inspect public sources", "Short query or public URL",
               {"search": "search.public", "inspect": "page.read"}),
    "openalex": ("Trace academic affiliations", "Public work or institution ID",
                 {"works": "works.read", "institutions": "institutions.read"}),
    "firecrawl": ("Map permitted sites", "Approved public URL", {"map": "site.map"}),
    "apify": ("Review fallback options for documented gaps", "Approved Actor ID and public page",
              {"inspect": "actor.read", "map": "actor.sample-map"}),
}
ACCOUNTS = ("alpha", "beta")
REMEDY = {
    "visible": "Select a fictional account and operation. Visibility grants no access.",
    "selected": "Review this selection and obtain explicit consent before authorizing.",
    "authorized": "Verify this specific operation before reporting a simulated check.",
    "verified": "Synthetic check only. Live access and allowance remain untested.",
    "disabled": "Local use stopped. Review permissions before reconnecting.",
    "unavailable": "Check availability on this client, then reconnect with consent.",
    "signed-out": "Confirm sign-in and reconnect with consent.",
    "wrong-account": "Stop and select the intended account again.",
    "wrong-scope": "Check the requested operation and reconnect with exact permissions.",
    "denied": "Respect the refusal. Reconnect only with new consent.",
    "expired": "Review the expired grant and reconnect with consent.",
    "revoked": "Access revoked in simulation. Reconnect only with new consent.",
    "interrupted": "Check incomplete. Review this selection and reconnect with fresh consent.",
    "failed": "Check the simulated adapter and reconnect with consent.",
}
FAILURES = ("unavailable", "signed-out", "wrong-account", "wrong-scope",
            "denied", "expired", "revoked", "failed")
GRANTED = ("authorized", "verified")


def register(commands):
    parser = commands.add_parser("connections", help="Manage offline synthetic connections")
    parser.add_argument("root", type=Path)
    parser.add_argument("workspace")
    parser.add_argument("client", choices=readiness.SURFACES)
    parser.add_argument("service", choices=SERVICES)
    steps = parser.add_subparsers(dest="step", required=True)
    steps.add_parser("status")
    for step in ("select", "authorize", "verify", "reconnect", "disable", "forget"):
        command = steps.add_parser(step, allow_abbrev=False)
        command.add_argument("--expected", required=True, help="Current settings revision or new")
        if step == "select":
            command.add_argument("account", choices=ACCOUNTS)
            command.add_argument("operation")
        if step in ("authorize", "reconnect"):
            command.add_argument("--consent", required=True, help="Confirmed fictional account reference")
        if step == "verify":
            command.add_argument("operation")
        if step in ("authorize", "verify", "reconnect"):
            command.add_argument("--simulate", choices=("success", *FAILURES), default="success")


def now():
    return datetime.now(timezone.utc).replace(microsecond=0)


def reference(context, label):
    return storage.digest(storage.encode([context, label]).encode())[:32]


def load(path, context, scopes):
    if not os.path.lexists(path):
        return None, "new"
    onboarding.private(path)
    doc = aois.load(path)
    data = doc["binding"]
    revision = storage.digest(storage.encode(data).encode())
    onboarding.require(path.read_bytes() == storage.encode(
        dict(binding=data, revision=revision)).encode())
    onboarding.require(set(data) == {"context", "account", "operation", "scope", "state",
                                     "checked", "expires", "nonce"} and data["context"] == context)
    storage.checked(data["nonce"])
    onboarding.require(data["account"] in [reference(context, label) for label in ACCOUNTS])
    onboarding.require(data["scope"] == scopes[data["operation"]])
    state = data["state"]
    onboarding.require(state in REMEDY and state != "visible")
    for field in ("checked", "expires"):
        stamp = data[field]
        if stamp is not None:
            parsed = datetime.fromisoformat(stamp)
            onboarding.require(parsed.tzinfo == timezone.utc and parsed.isoformat() == stamp)
    onboarding.require((data["checked"] is None) == (state in ("selected", "disabled", "interrupted")))
    onboarding.require((data["expires"] is not None) == (state in GRANTED or state == "expired"))
    if state in GRANTED:
        onboarding.require(data["expires"] > data["checked"])
    return data, revision


def save(path, data):
    revision = storage.digest(storage.encode(data).encode())
    temp = path.with_name(".pending-" + uuid.uuid4().hex)
    aois.create(temp, storage.encode(dict(binding=data, revision=revision)))
    try:
        onboarding.private(temp)
        os.replace(temp, path)
        storage.sync_dir(path.parent)
    finally:
        temp.unlink(missing_ok=True)
    return revision


def simulate(context, account, operation, scope, scenario):
    """Untrusted reply. Only explicitly checked fields may influence settings."""
    if scenario == "wrong-account":
        account = next(ref for label in ACCOUNTS if (ref := reference(context, label)) != account)
    if scenario == "wrong-scope":
        scope = "other"
    if scenario == "failed":
        raise OSError
    return dict(status="success" if scenario.startswith("wrong-") else scenario,
                account=account, operation=operation, scope=scope)


def observe(args, data):
    try:
        reply = simulate(data["context"].copy(), data["account"], data["operation"],
                         data["scope"], args.simulate)
        if reply["status"] != "success":
            return next((code for code in FAILURES if reply["status"] == code), "failed")
        if reply["account"] != data["account"]:
            return "wrong-account"
        if reply["operation"] != data["operation"] or reply["scope"] != data["scope"]:
            return "wrong-scope"
        return "verified" if args.step == "verify" else "authorized"
    except Exception:
        # Never pass through a provider message, URL or opaque response.
        return "failed"


def change(args, context, scopes, data, moment, path):
    if args.step == "select":
        return dict(context=context, account=reference(context, args.account),
                    operation=args.operation, scope=scopes[args.operation],
                    state="selected", checked=None, expires=None)
    onboarding.require(data is not None)
    if args.step == "disable":
        data.update(state="disabled", checked=None, expires=None)
        return data
    if args.step == "verify":
        onboarding.require(args.operation == data["operation"])
        if data["state"] == "expired":
            return data
        onboarding.require(data["state"] in GRANTED)
    else:
        onboarding.require(args.consent == data["account"])
        onboarding.require((args.step == "authorize") == (data["state"] == "selected"))
    # Publish and sync a blocked revision under the same lock before the
    # adapter can contradict a previous grant. If interrupted, only fresh
    # consent can resume this binding. Keep the old expiry in memory for verify.
    save(path, dict(data, state="interrupted", checked=None, expires=None, nonce=uuid.uuid4().hex))
    outcome = observe(args, data)
    if outcome == "authorized":
        data["expires"] = (moment + timedelta(hours=1)).isoformat()
    elif outcome == "expired":
        data["expires"] = moment.isoformat()
    elif outcome != "verified":
        data["expires"] = None
    data.update(state=outcome, checked=moment.isoformat())
    return data


def settings(args, path, *, moment=None):
    context = dict(schema="aois-synthetic/1", workspace=args.workspace,
                   client=args.client, service=args.service)
    benefit, payload, scopes = SERVICES[args.service]
    data, revision = load(path, context, scopes)
    moment = moment or now()
    if data and data["state"] in GRANTED and not (
            data["checked"] <= moment.isoformat() < data["expires"]):
        data["state"] = "expired"
    if args.step != "status":
        onboarding.require(args.expected == revision)
        if args.step == "forget":
            onboarding.require(data is not None)
            path.unlink()
            storage.sync_dir(path.parent)
            data, revision = None, "new"
        else:
            data = change(args, context, scopes, data, moment, path)
            data["nonce"] = uuid.uuid4().hex
            revision = save(path, data)
    state = data["state"] if data else "visible"
    remedy = ("Local selection removed. Provider revocation is separate." if args.step == "forget"
              else REMEDY[state])
    selected = next((label for label in ACCOUNTS
                     if data and reference(context, label) == data["account"]), None)
    return dict(**context, synthetic=True, live_access=False, revision=revision,
                benefit=benefit, possible_data=payload, sent="Nothing in simulation",
                permissions=scopes.copy(), cost="$0 incremental maximum. No purchases or top-ups.",
                allowance="unknown", choices=list(ACCOUNTS), selected=selected, observed=state,
                enabled=state not in ("visible", "selected", "disabled"),
                authorized=state in GRANTED, verified=state == "verified",
                blocked_operation=data["operation"] if data and state != "verified" else None,
                next_step=remedy, **{k: (data or {}).get(k) for k in
                                     ("account", "operation", "scope", "checked", "expires")})


@contextmanager
def locked(args):
    if os.name != "posix":
        raise PermissionError
    import fcntl
    root = onboarding.location(args.root)
    onboarding.reopen(root, args.workspace, None)
    # Existing immutable workspace marker provides a stable lock across atomic
    # replacements and forget. Status creates no settings or lock files.
    with (root / ".aois-local").open("rb") as marker:
        try:
            fcntl.flock(marker, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise storage.StorageError from exc
        yield root / f".synthetic-{args.client}-{args.service}.json"


def run(args):
    with locked(args) as path:
        return settings(args, path)
