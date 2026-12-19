"""Offline synthetic contracts. No personal inputs, provider calls or installation."""
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import json
import os
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

from scripts import aois, connections, providers, storage


@unittest.skipUnless(os.name == "posix", "Workspace needs private POSIX files")
class Providers(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "owner"
        self.secret = "fixture-credential-do-not-copy"
        sockets = patch("socket.socket", side_effect=AssertionError)
        network = sockets.start()
        self.addCleanup(sockets.stop)
        self.addCleanup(network.assert_not_called)
        self.workspace = self.call("onboard", "create", str(self.root), "--no-cv")["workspace"]
        self.ledger = self.root / ".synthetic-provider/ledger.json"

    def call(self, *args, error=None):
        reply = aois.operate(list(args))
        self.assertEqual(reply["error"], {"code": error} if error else None, reply)
        self.assertNotIn(self.secret, json.dumps(reply))
        return reply["result"]

    def connect(self, service="firecrawl", client="local-a", alias="alpha", operation=None):
        op = operation or providers.ROUTES[service][0]
        prefix = ["connections", str(self.root), self.workspace, client, service]
        old = self.call(*prefix, "status")
        selected = self.call(*prefix, "select", alias, op, "--expected", old["revision"])
        grant = self.call(*prefix, "authorize", "--consent", selected["account"],
                          "--expected", selected["revision"])
        return self.call(*prefix, "verify", op, "--expected", grant["revision"])

    def command(self, grant, step, run="one"):
        service = grant["service"]
        args = ["provider", str(self.root), self.workspace, grant["client"], service,
                providers.ROUTES[service][0], run, step]
        if service in ("apify", "native"):
            args.extend(["--fallback-from", "firecrawl"])
        return args

    def status(self, grant, run="one", error=None):
        return self.call(*self.command(grant, "status", run), error=error)

    def attempt(self, grant, previous=None, scenario="success", error=None, run="one", extra=()):
        args = self.command(grant, "attempt", run)
        return self.call(*args, "--binding", grant["revision"], "--permit", "--simulate", scenario,
                         "--cursor", str(previous["cursor"]) if previous else "0", "--expected",
                         previous["revision"] if previous else "new", *extra, error=error)

    def health(self, client="local-a", error=None, *, private=()):
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        target = self.root.parent / f"{len(list(self.root.parent.glob('*.json')))}.json"
        with patch.object(providers, "retrieve") as retrieve, patch.object(connections, "simulate") as check:
            reply = self.call("health", str(self.root), self.workspace, client, str(target), error=error)
            retrieve.assert_not_called()
            check.assert_not_called()
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})
        if error:
            self.assertFalse(target.exists())
            return
        doc = json.loads(target.read_bytes())
        self.assertEqual(target.stat().st_mode & 0o777, 0o600)
        self.assertEqual(doc["revision"], reply["revision"])
        self.assertTrue(doc["synthetic"])
        self.assertFalse(doc["live_access"] or doc["top_up"] or doc["ceiling_usd"])
        for value in (self.workspace, str(self.root), self.secret, "alpha", "beta", "cursor", "history",
                      "sample-public", '"account":', "evidence", "nonce", *private):
            self.assertNotIn(value, target.read_text())
        return {r["service"]: r for r in doc["services"]}

    def test_health_wrong_account_is_visible_but_reference_is_private(self):
        grant = self.connect()
        self.attempt(grant, scenario="wrong-account", error="wrong-account")
        row = self.health(private=(grant["account"],))["firecrawl"]
        self.assertEqual(row["observed"], "wrong-account")
        self.assertEqual(row["gaps"], ["wrong-account"])
        self.assertEqual(row["readiness"], "blocked")
        self.assertFalse(row["authorized"] or row["verified"])

    def test_health_permissions_and_isolation(self):
        self.assertEqual({r["observed"] for r in self.health().values()}, {"visible"})
        self.assertEqual(set(self.health()), set(connections.SERVICES))
        grant = self.connect()
        self.assertEqual(self.health()["firecrawl"]["allowance"], "unknown")
        page = self.attempt(grant)
        self.attempt(grant, page, scenario="paid", error="paid")
        row = self.health()["firecrawl"]
        self.assertEqual((row["used"], row["remaining"], row["readiness"], row["gaps"]),
                         (1, 3, "blocked", ["paid"]))
        self.assertEqual(self.health("local-b")["firecrawl"]["used"], 0)
        second = self.connect(client="local-b")
        self.attempt(second, run="two")
        self.assertEqual(self.health("local-b")["firecrawl"]["gaps"], [])
        self.assertEqual(self.health()["firecrawl"]["used"], 2)
        self.connect(alias="beta")
        self.assertEqual(self.health()["firecrawl"]["used"], 0)
        self.assertIsNone(self.health()["firecrawl"]["remaining"])
        self.connect("drive", operation="inspect")
        wrong = self.health()["drive"]
        self.assertEqual((wrong["scope"], wrong["route"], wrong["readiness"]),
                         ("folder.read", "readback", "blocked"))
        self.call("connections", str(self.root), self.workspace, "local-b", "firecrawl",
                  "disable", "--expected", second["revision"])
        disabled = self.health("local-b")["firecrawl"]
        self.assertFalse(disabled["enabled"] or disabled["authorized"] or disabled["verified"])
        self.assertEqual(disabled["readiness"], "blocked")

    def test_health_time_and_interruption(self):
        moment = connections.now()
        with patch.object(connections, "now", return_value=moment):
            grant = self.connect()
            self.attempt(grant)
            self.assertEqual(self.health()["firecrawl"]["readiness"], "review")
        with patch.object(connections, "now", return_value=moment + timedelta(hours=1)):
            row = self.health()["firecrawl"]
            self.assertEqual((row["observed"], row["allowance"], row["remaining"]), ("expired", "stale", None))
        with patch.object(connections, "now", return_value=moment - timedelta(seconds=1)):
            self.health(error="invalid_input")
        self.attempt(grant, scenario="interrupted", error="interrupted", run="two")
        row = self.health()["firecrawl"]
        self.assertEqual((row["allowance"], row["remaining"], row["reserved"]), ("interrupted", None, 2))
        with patch.object(providers, "proof", side_effect=OSError):
            self.attempt(self.connect("drive"), error="unavailable")
        row = self.health()["drive"]
        self.assertEqual((row["allowance"], row["remaining"], row["reserved"]), ("interrupted", None, 0))

    def test_health_limits_and_damaged_ledger(self):
        for service, scenario, left in (("drive", "unknown", None), ("openalex", "insufficient", 1),
                                        ("firecrawl", "exhausted", 0)):
            self.attempt(self.connect(service), scenario=scenario, error=scenario)
            row = self.health()[service]
            self.assertEqual((row["allowance"], row["remaining"], row["readiness"]), (scenario, left, "blocked"))
        self.ledger.write_text(self.secret)
        self.health(error="invalid_input")

    def test_health_private_paths_and_closed_projection(self):
        grant = self.connect()
        args = ["health", str(self.root), self.workspace, "local-a"]
        target = self.root.parent / "health.json"
        self.call(*args, str(self.root / "private.json"), error="permission")
        self.call(*args, str(target))
        self.call(*args, str(target), error="exists")
        html = target.with_suffix(".html")
        self.call("panel", str(target), str(html))
        self.assertNotIn(grant["account"], html.read_text())
        self.assertNotIn(self.workspace, html.read_text())
        self.assertEqual(html.stat().st_mode & 0o777, 0o600)
        for key, bad in (("scope", self.secret), ("verified", 1), ("remaining", 4), ("readiness", "review"),
                         ("gaps", [self.secret]), ("operation", ["map"]), ("checked", ""), ("account", self.secret)):
            doc = json.loads(target.read_bytes())
            doc["services"][3][key] = bad
            del doc["revision"]
            doc["revision"] = storage.digest(storage.encode(doc).encode())
            with self.assertRaises((ValueError, TypeError)):
                aois.report(doc)
        target.chmod(0o644)
        self.call("panel", str(target), str(target.with_suffix(".new.html")), error="permission")

    def test_workspace_isolation_and_final_page(self):
        grant = self.connect()
        result = None
        for _ in range(3):
            result = self.attempt(grant, result)
        self.assertEqual(result["pending"], [])
        self.attempt(grant, result, error="complete")
        other = self.root.parent / "second"
        workspace = self.call("onboard", "create", str(other), "--no-cv")["workspace"]
        args = self.command(grant, "status")
        args[1] = str(other)
        self.call(*args, error="conflict")
        self.root, self.workspace = other, workspace
        second = self.connect()
        self.attempt(grant, error="conflict")
        own = self.attempt(second)
        self.assertEqual(own["remaining"], 3)
        self.assertEqual(len(own["evidence"]), 1)

    def test_proofs_and_wrong_operation(self):
        with patch.object(providers, "retrieve", wraps=providers.retrieve) as fetch:
            for service, wrong, failures in (
                    ("drive", "inspect", ("shared-root", "shared-child", "changed-bytes")),
                    ("openalex", "institutions", ("anonymous", "pagination")),
                    ("firecrawl", None, ("top-up", "paid", "uncertain", "terms", "unavailable"))):
                if wrong:
                    self.attempt(self.connect(service, operation=wrong), error="binding")
                grant = self.connect(service)
                result = None
                before = fetch.call_count
                for failure in failures:
                    result = self.attempt(grant, result, failure, failure)
                    self.assertEqual(result["pending"], [0, 1, 2])
                    self.assertIsNone(result["remaining"])
                self.assertEqual(fetch.call_count, before)
                result = self.attempt(grant, result, extra=["--refresh"])
                self.assertEqual(result["cursor"], 1)
                self.assertEqual(result["history"][-1]["released"], 1)
                self.assertFalse(result["live_access"])

    def test_superseded_gap_and_mismatch(self):
        primary = self.connect()
        native = self.connect("native")
        gap = self.attempt(primary, None, "rate-limit", "rate-limit")
        terms = self.attempt(primary, gap, "terms", "terms")
        self.attempt(native, terms, error="no-gap")
        mismatch = self.attempt(primary, terms, "wrong-account", "wrong-account")
        self.assertEqual(mismatch["observed"], "wrong-account")
        self.attempt(native, mismatch, error="no-gap")
        self.attempt(primary, run="two", error="conflict")
        status = self.call("connections", str(self.root), self.workspace, "local-a", "firecrawl", "status")
        self.attempt(status, run="two", error="binding")
        self.assertEqual(self.attempt(self.connect(), mismatch)["cursor"], 1)

    def test_damaged_receipts_are_not_printed(self):
        grant = self.connect()
        self.attempt(grant)
        data = json.loads(self.ledger.read_text())["binding"]
        data["runs"]["firecrawl-one"]["evidence"][0]["finding"] = self.secret
        connections.save(self.ledger, data)
        self.status(grant, error="conflict")

    def test_revoke_reconnect_and_forget(self):
        grant = self.connect()
        first = self.attempt(grant)
        base = ["connections", str(self.root), self.workspace, "local-a", "firecrawl"]
        revoked = self.call(*base, "verify", "map", "--simulate", "revoked",
                            "--expected", grant["revision"], error="revoked")
        blocked = self.attempt(revoked, first, error="binding")
        self.assertEqual(blocked["evidence"], first["evidence"])
        self.assertEqual(blocked["pending"], [1, 2])
        self.attempt(grant, first, error="conflict")
        new = self.call(*base, "reconnect", "--expected", revoked["revision"],
                        "--consent", grant["account"])
        self.attempt(new, first, error="binding")
        checked = self.call(*base, "verify", "map", "--expected", new["revision"])
        limited = self.attempt(checked, first, "rate-limit", "rate-limit")
        timeout = self.attempt(checked, limited, "timeout", "timeout")
        self.assertEqual(timeout["cursor"], 1)
        self.assertEqual(timeout["remaining"], 2)
        self.attempt(checked, limited, error="conflict")
        self.call(*base, "forget", "--expected", checked["revision"])
        other = self.connect(alias="beta")
        self.status(other, error="conflict")
        self.assertEqual(self.status(other, "two")["allowance"], "unknown")
        resumed = self.attempt(self.connect(), timeout)
        self.assertEqual(resumed["remaining"], 1)
        self.assertEqual(resumed["cursor"], 2)
        self.assertEqual(resumed["evidence"][:1], first["evidence"])

    def test_allowance_does_not_reset_across_runs(self):
        a, b = self.connect(), self.connect(client="local-b")
        with patch.object(providers, "retrieve") as fetch:
            result = self.attempt(a, None, "unknown", "unknown")
            self.attempt(b, error="unknown", run="two")
            result = self.attempt(a, result, "stale", "stale", extra=["--refresh"])
            self.assertEqual(self.status(b, "two")["allowance"], "stale")
            result = self.attempt(a, result, "insufficient", "insufficient", extra=["--refresh"])
            result = self.attempt(a, result, "exhausted", "exhausted")
            self.attempt(a, result, error="exhausted", extra=["--refresh"])
            fetch.assert_not_called()

    def test_mismatch_cannot_refresh_shared_allowance(self):
        for service, state in (("firecrawl", "unknown"), ("openalex", "stale")):
            a, b = self.connect(service), self.connect(service, "local-b")
            first = self.attempt(a, None, state, state)
            with patch.object(providers, "observe") as observe:
                mismatch = self.attempt(a, first, "wrong-account", "wrong-account", extra=["--refresh"])
                observe.assert_not_called()
            for key in ("allowance", "checked", "expires", "remaining"):
                self.assertEqual(mismatch[key], first[key])
            self.assertEqual(self.status(b, "two")["allowance"], state)
            blocked = self.attempt(b, run="two", error=state)
            self.assertFalse(blocked["evidence"])
            self.assertEqual(self.attempt(b, blocked, run="two", extra=["--refresh"])["cursor"], 1)

    def test_failed_proofs_cannot_recertify_stale_allowance(self):
        for service, failures in (("openalex", ("unavailable", "anonymous", "pagination")),
                                  ("drive", ("shared-root", "shared-child", "changed-bytes")),
                                  ("firecrawl", ("terms", "paid", "uncertain", "top-up"))):
            a, b = self.connect(service), self.connect(service, "local-b")
            previous = self.attempt(a, None, "stale", "stale")
            with patch.object(providers, "observe") as observe:
                for failure in failures:
                    previous = self.attempt(a, previous, failure, failure, extra=["--refresh"])
                    self.assertEqual(self.status(b, "two")["allowance"], "stale")
                observe.assert_not_called()
            self.attempt(b, run="two", error="stale")

    def test_failed_observation_barrier_prevents_probe(self):
        a = self.connect()
        gap = self.attempt(a, None, "rate-limit", "rate-limit")
        with patch.object(providers, "save", side_effect=OSError), patch.object(
                providers, "proof") as proof, patch.object(connections, "simulate") as simulate:
            self.attempt(a, gap, "wrong-account", "unavailable")
            proof.assert_not_called()
            simulate.assert_not_called()
        self.assertEqual(self.status(a)["revision"], gap["revision"])

    def test_observation_failure_freezes_gap_and_shared_account(self):
        for reason in ("wrong-account", "terms", "unknown", "exhausted"):
            with self.subTest(reason=reason):
                self.root = self.root.parent / reason
                self.workspace = self.call("onboard", "create", str(self.root), "--no-cv")["workspace"]
                a, b = self.connect(), self.connect(client="local-b")
                native, other = self.connect("native"), self.connect("drive")
                before = self.attempt(other)
                first = self.attempt(a)
                gap = self.attempt(a, first, "rate-limit", "rate-limit")
                save = providers.save

                def fail_observation(path, data):
                    if data["runs"]["firecrawl-one"]["history"][-1]["gap"] == reason:
                        raise OSError(self.secret)
                    save(path, data)

                with patch.object(providers, "save", side_effect=fail_observation):
                    self.attempt(a, gap, reason, "unavailable", extra=["--refresh"])
                frozen = self.status(b)
                self.assertEqual(frozen["allowance"], "interrupted")
                self.assertIsNone(frozen["remaining"])
                self.assertEqual(frozen["reserved"], 0)
                self.assertEqual(frozen["pending"], gap["pending"])
                self.assertEqual(frozen["evidence"], gap["evidence"])
                self.attempt(native, gap, error="conflict")
                self.attempt(native, frozen, error="interrupted")
                self.attempt(b, run="two", error="interrupted", extra=["--refresh"])
                self.assertEqual(self.status(other), before)
                self.assertEqual(self.attempt(other, before)["cursor"], 2)
                beta = self.connect("firecrawl", "dot-cloud", "beta")
                self.assertEqual(self.attempt(beta, run="two")["remaining"], 3)

    def test_real_clock_expiry(self):
        grant = self.connect()
        result = self.attempt(grant)
        now = connections.now()
        with patch.object(connections, "now", return_value=now + timedelta(minutes=6)):
            stale = self.attempt(grant, result, error="stale")
            self.assertIsNone(stale["remaining"])
            refreshed = self.attempt(grant, stale, extra=["--refresh"])
            self.assertEqual(refreshed["remaining"], 2)
        with patch.object(connections, "now", return_value=now + timedelta(hours=1)):
            self.attempt(grant, refreshed, error="binding", extra=["--refresh"])

    def test_only_documented_permitted_fallback(self):
        original = self.connect()
        actor = self.connect("apify")
        native = self.connect("native")
        approval = ["--approve-actor", "sample-map", "--inputs", "sample-public"]
        self.attempt(actor, extra=approval, error="no-gap")
        self.attempt(native, error="no-gap")
        gap = self.attempt(original, None, "failed", "failed")
        self.attempt(actor, gap, error="approval")
        self.attempt(actor, gap, extra=approval[:2], error="approval")
        self.attempt(actor, gap, extra=[*approval[:3], self.secret], error="usage")
        self.attempt(self.connect("apify", "local-b", "beta"), gap, extra=approval, error="conflict")
        blocked = self.attempt(actor, gap, "paid", "paid", extra=approval)
        result = self.attempt(actor, blocked, extra=[*approval, "--refresh"])
        self.assertEqual(result["history"][-1]["actor"], "sample-map")
        self.assertEqual(result["cursor"], 1)
        self.assertEqual(self.status(original)["evidence"], result["evidence"])
        self.attempt(native, gap, error="conflict")
        self.attempt(native, result, error="no-gap")
        gap = self.attempt(original, result, "exhausted", "exhausted")
        args = self.command(native, "attempt")
        self.call(*args, "--binding", native["revision"], "--cursor", "1",
                  "--expected", gap["revision"], error="permission")
        self.assertEqual(self.attempt(native, gap)["cursor"], 2)
        self.assertNotIn(self.secret, self.ledger.read_text())

    def test_contending_clients_and_replay(self):
        a, b = self.connect(), self.connect(client="dot-cloud")
        first = self.attempt(a, scenario="full-use")
        inside, finish = threading.Event(), threading.Event()

        def wait_for_second(_):
            inside.set()
            self.assertTrue(finish.wait(10))
            return 2, None

        with patch.object(providers, "retrieve", side_effect=wait_for_second), ThreadPoolExecutor(1) as pool:
            future = pool.submit(self.attempt, a, first)
            try:
                self.assertTrue(inside.wait(10))
                self.attempt(b, run="two", error="storage")
            finally:
                finish.set()
            self.assertEqual(future.result()["remaining"], 0)
        self.attempt(a, first, error="conflict")
        blocked = self.attempt(b, run="two", error="exhausted")
        self.assertEqual(blocked["evidence"], [])

    def test_crash_before_final_save(self):
        a, b = self.connect(), self.connect(client="local-b")
        one = self.attempt(a)
        save = providers.save

        def fail_final(path, data):
            if data["runs"]["firecrawl-one"]["history"][-1]["gap"] is None:
                raise OSError(self.secret)
            save(path, data)

        with patch.object(providers, "save", side_effect=fail_final):
            self.attempt(a, one, error="unavailable")
        frozen = self.status(b)
        self.assertEqual(frozen["evidence"], one["evidence"])
        self.assertEqual(frozen["pending"], [1, 2])
        self.assertEqual(frozen["reserved"], 2)
        self.assertEqual(frozen["gaps"][-1]["gap"], "interrupted")
        self.attempt(b, run="two", error="interrupted", extra=["--refresh"])
        self.assertEqual(self.status(b, "two")["history"], [])
        self.attempt(self.connect(), frozen, error="interrupted")
        self.ledger.write_text(self.secret)
        self.status(b, error="invalid_input")
        self.ledger.unlink()
        self.attempt(a, error="missing")

    def test_ambiguous_receipt_never_released(self):
        for service, failure in (("drive", "overrun"), ("openalex", "interrupted")):
            grant = self.connect(service)
            frozen = self.attempt(grant, scenario=failure, error="interrupted")
            self.assertEqual(frozen["reserved"], 2)
            self.assertEqual(self.status(grant, "two")["allowance"], "interrupted")
