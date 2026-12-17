"""Offline synthetic service settings. All identities and data are fictional."""
from contextlib import redirect_stderr, redirect_stdout
from datetime import datetime, timedelta, timezone
from io import StringIO
import json
import os
import subprocess
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import aois, connections


@unittest.skipUnless(os.name == "posix", "Workspace requires private POSIX files")
class Connections(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.secret = "fixture-credential-do-not-copy"
        self.output = StringIO()
        self.sockets = patch("socket.socket", side_effect=AssertionError)
        self.network = self.sockets.start()
        self.addCleanup(self.sockets.stop)
        self.addCleanup(self.network.assert_not_called)
        self.one = self.create("one")
        self.two = self.create("two")
        self.path = self.home / "one/.synthetic-local-a-drive.json"

    def create(self, name):
        root = str(self.home / name)
        result = aois.operate(["onboard", "create", root, "--no-cv"])["result"]
        self.assertEqual(len(result["options"]), 4)
        return root, result["workspace"]

    def call(self, step, *args, user=None, client="local-a", service="drive", current=None, error=None):
        command = ["connections", *(user or self.one), client, service, step, *args]
        if step != "status":
            command.extend(["--expected", current["revision"] if current else "new"])
        with redirect_stdout(self.output), redirect_stderr(self.output):
            reply = aois.operate(command)
        self.assertNotIn(self.secret, json.dumps(reply))
        self.assertEqual(self.output.getvalue(), "")
        self.assertEqual(reply["error"], {"code": error} if error else None, reply)
        self.assertTrue(reply["next_steps"])
        if reply["result"]:
            self.assertFalse(reply["result"]["live_access"])
            self.assertTrue(reply["result"]["synthetic"])
            self.assertEqual(reply["result"]["allowance"], "unknown")
        return reply["result"]

    def verified(self, operation="inspect", **kwargs):
        selected = self.call("select", "alpha", operation, **kwargs)
        grant = self.call("authorize", "--consent", selected["account"], current=selected, **kwargs)
        self.assertTrue(grant["authorized"])
        self.assertFalse(grant["verified"])
        verified = self.call("verify", operation, current=grant, **kwargs)
        self.assertTrue(verified["verified"])
        self.assertEqual(verified["expires"], grant["expires"])
        return verified

    def test_consent_operation_and_account_switch(self):
        visible = self.call("status")
        self.assertFalse(visible["authorized"])
        self.assertFalse(self.path.exists())
        selected = self.call("select", "alpha", "inspect")
        for field in ("benefit", "possible_data", "scope", "cost"):
            self.assertTrue(selected[field])
        self.call("authorize", current=selected, error="usage")
        self.call("authorize", "--consent", "other", current=selected, error="conflict")
        self.call("verify", "inspect", current=selected, error="conflict")
        grant = self.call("authorize", "--consent", selected["account"], current=selected)
        self.call("verify", "readback", current=grant, error="conflict")
        self.call("disable", current=selected, error="conflict")
        one = self.call("verify", "inspect", current=grant)
        two = self.call("select", "beta", "readback", current=one)
        self.assertNotEqual(one["account"], two["account"])
        self.assertEqual(one["selected"], "alpha")
        self.assertEqual(two["selected"], "beta")
        self.assertFalse(two["authorized"] or two["verified"])
        self.call("authorize", "--consent", one["account"], current=two, error="conflict")
        grant = self.call("authorize", "--consent", two["account"], current=two)
        self.assertTrue(self.call("verify", "readback", current=grant)["verified"])

    def test_isolation_and_local_removal(self):
        store = ["store", "--root", str(self.home / "one/storage")]
        graph = self.home / "graph.json"
        graph.write_bytes((aois.ROOT / "tests/fixtures/research-example.json").read_bytes())
        saved = aois.operate([*store, "new", str(graph)])["result"]
        before = {p: p.read_bytes() for p in (self.home / "one").rglob("*") if p.is_file()}
        other = self.verified(user=self.two)
        local = self.verified()
        self.assertNotEqual(local["account"], other["account"])
        self.call("status", user=(self.one[0], self.two[1]), error="conflict")
        for client in ("local-b", "dot-cloud", "chatgpt-work-web"):
            self.assertEqual(self.call("status", client=client)["observed"], "visible")
            self.assertNotEqual(self.verified(client=client)["account"], local["account"])
        research = self.verified("works", service="openalex")
        disabled = self.call("disable", current=local)
        self.assertFalse(disabled["enabled"] or disabled["verified"])
        with patch.object(connections, "simulate") as adapter:
            self.call("verify", "inspect", current=disabled, error="conflict")
            forgotten = self.call("forget", current=disabled)
            adapter.assert_not_called()
        self.assertIn("separate", forgotten["next_step"])
        self.assertIsNone(forgotten["account"])
        self.assertIsNone(forgotten["selected"])
        self.assertFalse(self.path.exists())
        self.assertEqual(self.call("status", service="openalex"), research)
        self.assertEqual(self.call("status", user=self.two), other)
        self.assertEqual({p: p.read_bytes() for p in before}, before)
        export = self.home / "findings.json"
        self.assertTrue(aois.operate([*store, "export", saved["institution"], str(export)])["ok"])
        self.assertEqual(json.loads(export.read_bytes()), json.loads(graph.read_bytes()))
        self.assertNotIn(local["account"], export.read_text())
        self.assertNotIn(self.secret, export.read_text())

    def test_failures_replace_success_and_require_consent(self):
        active = self.verified()
        research = self.verified("map", service="firecrawl")
        for reason in connections.FAILURES:
            with self.subTest(reason=reason):
                blocked = self.call("verify", "inspect", "--simulate", reason, current=active, error=reason)
                self.assertEqual(blocked, self.call("status"))
                self.assertFalse(blocked["authorized"] or blocked["verified"])
                self.assertEqual(blocked["blocked_operation"], "inspect")
                self.assertEqual(self.call("status", service="firecrawl"), research)
                self.call("reconnect", current=blocked, error="usage")
                denied = self.call("reconnect", "--consent", blocked["account"], "--simulate", "denied",
                                   current=blocked, error="denied")
                grant = self.call("reconnect", "--consent", denied["account"], current=denied)
                self.assertFalse(grant["verified"])
                active = self.call("verify", "inspect", current=grant)

    def test_expired_grant_never_probes(self):
        start = datetime(2026, 1, 1, tzinfo=timezone.utc)
        with patch.object(connections, "now", return_value=start):
            active = self.verified()
        with patch.object(connections, "now", return_value=start + timedelta(hours=1)), \
                patch.object(connections, "simulate") as adapter:
            self.assertEqual(self.call("status")["observed"], "expired")
            self.call("verify", "inspect", current=active, error="expired")
            adapter.assert_not_called()

    def test_redaction_and_damaged_settings(self):
        self.call("select", self.secret, "inspect", error="usage")
        self.call("select", "alpha", self.secret, error="invalid_input")
        selected = self.call("select", "alpha", "inspect")
        self.assertEqual(self.path.stat().st_mode & 0o777, 0o600)

        def reply(context, account, operation, scope, scenario):
            return dict(status="success", account=account, operation=operation, scope=scope,
                        credential=self.secret, url="https://example.invalid/" + self.secret)

        with patch.object(connections, "simulate", side_effect=reply):
            active = self.call("authorize", "--consent", selected["account"], current=selected)
        with patch.object(connections, "simulate", side_effect=RuntimeError(self.secret)):
            self.call("verify", "inspect", current=active, error="failed")
        for path in self.home.rglob("*"):
            if path.is_file():
                self.assertNotIn(self.secret.encode(), path.read_bytes())
        self.path.chmod(0o644)
        self.call("status", error="permission")
        self.path.chmod(0o600)
        other = self.home / "two" / self.path.name
        other.write_bytes(self.path.read_bytes())
        other.chmod(0o600)
        self.call("status", user=self.two, error="conflict")
        self.path.write_text(json.dumps({"binding": {"secret": self.secret}}))
        self.call("status", error="conflict")
        self.assertTrue(aois.operate(["onboard", "reopen", *self.one])["ok"])
        self.path.unlink()
        self.path.symlink_to(other)
        self.call("status", error="permission")

    def fresh_status(self):
        proc = subprocess.run([sys.executable, "-B", aois.ROOT / "scripts/aois.py", "--json",
                               "connections", *self.one, "local-a", "drive", "status"],
                              cwd=self.home, env=dict(HOME=str(self.home), PYTHONNOUSERSITE="1"),
                              capture_output=True, text=True, check=True, timeout=30)
        self.assertEqual(proc.stderr, "")
        return json.loads(proc.stdout)["result"]

    def test_failed_checkpoint_prevents_observation(self):
        active = self.verified()
        with patch.object(connections.os, "replace", side_effect=OSError), \
                patch.object(connections, "simulate") as adapter:
            self.call("verify", "inspect", "--simulate", "revoked", current=active, error="unavailable")
            adapter.assert_not_called()
        self.assertEqual(self.fresh_status(), active)

    def test_interrupted_observation_blocks_old_grant(self):
        active = self.verified()
        other = self.verified("works", service="openalex")
        replace = os.replace
        for step, reason in (("verify", "revoked"), ("verify", "denied"), ("reconnect", "denied")):
            with self.subTest(step=step, reason=reason):
                args = ("inspect",) if step == "verify" else ("--consent", active["account"])
                with patch.object(connections, "simulate", wraps=connections.simulate) as adapter:
                    def fail_after_observation(src, dst):
                        if adapter.called:
                            raise OSError
                        replace(src, dst)

                    with patch.object(connections.os, "replace", side_effect=fail_after_observation):
                        self.call(step, *args, "--simulate", reason, current=active, error="unavailable")
                    adapter.assert_called_once()
                blocked = self.fresh_status()
                self.assertEqual(blocked["observed"], "interrupted")
                self.assertFalse(blocked["verified"] or blocked["authorized"])
                self.assertIsNone(blocked["expires"])
                self.assertNotEqual(active["revision"], blocked["revision"])
                self.assertEqual(self.call("status", service="openalex"), other)
                with patch.object(connections, "simulate") as adapter:
                    self.call("verify", "inspect", current=active, error="conflict")
                    self.call("verify", "inspect", current=blocked, error="conflict")
                    self.call("reconnect", current=blocked, error="usage")
                    self.call("reconnect", "--consent", "other", current=blocked, error="conflict")
                    adapter.assert_not_called()
                grant = self.call("reconnect", "--consent", blocked["account"], current=blocked)
                self.assertFalse(grant["verified"])
                active = self.call("verify", "inspect", current=grant)

    def test_crash_during_reconnect(self):
        active = self.verified()
        with patch.object(connections, "simulate", side_effect=SystemExit), self.assertRaises(SystemExit):
            self.call("reconnect", "--consent", active["account"], current=active)
        self.assertEqual(self.fresh_status()["observed"], "interrupted")

    def test_interrupted_change(self):
        active = self.verified()
        with patch.object(connections.os, "replace", side_effect=OSError):
            self.call("disable", current=active, error="unavailable")
        self.assertEqual(self.call("status"), active)
        self.assertFalse(list(self.path.parent.glob(".pending-*")))
