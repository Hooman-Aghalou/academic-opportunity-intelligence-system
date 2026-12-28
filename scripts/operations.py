"""Shared offline command parsing, dispatch and redacted operation results."""
import argparse
import json
from hashlib import sha256
from pathlib import Path
import subprocess
from xml.etree import ElementTree
from zipfile import BadZipFile

if __package__:
    from . import investigation, opportunities, research_audit, researchers
    from . import aois, cases, connections, dossiers, handoff, health, institution_map, onboarding, planner, profiles, providers, readiness, sources, storage, vocabulary
else:
    import investigation, opportunities, research_audit, researchers
    import aois, cases, connections, dossiers, handoff, health, institution_map, onboarding, planner, profiles, providers, readiness, sources, storage, vocabulary


class UsageError(ValueError):
    pass


class Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse embeds raw arguments (sometimes private paths) in its errors.
        raise UsageError


class MachineParser(Parser):
    def print_help(self, file=None):
        raise UsageError  # Never write or exit in the Python interface.


def parse(argv, *, human=False):
    if not isinstance(argv, (list, tuple)) or not all(isinstance(s, str) for s in argv):
        raise UsageError
    parser = (Parser if human else MachineParser)(
        prog="aois.py", description=aois.__doc__,
        epilog="Put --json before the command for one machine-readable response.")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("resources", help="Report offline data versions and SHA-256 digests")
    commands.add_parser("setup").add_argument("config", type=Path)
    commands.add_parser("status")
    dossier = commands.add_parser("dossier", help="Project a private research directory offline")
    dossier.add_argument("file", type=Path)
    dossier.add_argument("output", type=Path)
    dossier.add_argument("--evidence", action="store_true", help="Include private evidence and dates")
    render = commands.add_parser("panel")
    render.add_argument("snapshot", type=Path)
    render.add_argument("output", type=Path)
    doctor = commands.add_parser("doctor", help="Run local readiness checks without network access")
    doctor.add_argument("--offline", action="store_true", required=True)
    doctor.add_argument("--surface", choices=("local-a", "local-b"), required=True)
    doctor.add_argument("--private-root", type=Path, required=True)
    verify = commands.add_parser("verify-probe", help="Check a downloaded synthetic probe set")
    verify.add_argument("directory", type=Path)
    validate = commands.add_parser("validate", help="Check a private research graph offline")
    validate.add_argument("file", type=Path)
    expand = commands.add_parser("expand", help="Build a private, unsearched vocabulary ledger")
    expand.add_argument("request", type=Path)
    expand.add_argument("output", type=Path)
    expand.add_argument("--pack", type=Path)
    for module in (storage, handoff, onboarding, cases, connections, health, providers, profiles, sources,
                   planner, institution_map, researchers, opportunities, research_audit, investigation):
        module.register(commands)
    return parser.parse_args(argv)


def resources(args):
    registry, country = sources.catalog()
    field = vocabulary.technical()
    vocabulary.index(field)
    readiness.verify_probe(readiness.FIXTURES)
    names = ("config/defaults.json", "config/countries/no.json", "config/fields/technical.json",
             "config/sources/registry.json", "panel/index.html",
             *("tests/fixtures/readiness/" + name for name in (*readiness.PROBES, "SHA256SUMS")))
    return dict(source_sha=aois.BUILD[0] if aois.PACKAGED else readiness.read_revision(),
                plugin_version=aois.BUILD[1] if aois.PACKAGED else None,
                versions=dict(policy=aois.DEFAULTS["plan"], panel=aois.DEFAULTS["snapshot_schema"],
                              registry=registry["version"], country=country["version"], field=field["version"]),
                sha256={name: sha256((aois.ROOT / name).read_bytes()).hexdigest() for name in names})


def validate(args):
    storage.records.validate(aois.load(args.file))
    return dict(valid=True, schema=storage.records.SCHEMA)


def verify_probe(args):
    readiness.verify_probe(aois.external(args.directory))
    return dict(verified=len(readiness.PROBES))


def panel(args):
    if args.output.suffix.lower() != ".html":
        raise ValueError
    snapshot = aois.load(args.snapshot)
    html = aois.report(snapshot)
    if snapshot["schema"] == aois.PORTFOLIO:
        onboarding.location(args.output)
    if snapshot["schema"] in (dossiers.SCHEMA, dossiers.EVIDENCE, health.SCHEMA):
        dossiers.private_path(args.snapshot, source=True)
        dossiers.private_path(args.output)
    aois.create(args.output, html)
    return dict(created=True, schema=snapshot["schema"])


def settings(args):
    path = aois.location()
    config = aois.load(args.config if args.action == "setup" else path)
    aois.check(config)
    if args.action == "setup":
        if not path.exists():
            aois.create(path, json.dumps(config, indent=2) + "\n")
        if aois.load(path) != config:
            raise ValueError("A different configuration already exists. Review it first.")
    return dict(valid=True, policy=aois.DEFAULTS["plan"], automation=config["automation"])


# Both modes use exactly these handlers. No callback names or arbitrary paths from JSON.
HANDLERS = {
    "case": cases.run, "dossier": dossiers.run,
    "connections": connections.run,
    "provider": providers.run, "health": health.run,
    "onboard": onboarding.run,
    "setup": settings, "status": settings, "panel": panel, "validate": validate,
    "resources": resources, "verify-probe": verify_probe,
    "doctor": lambda args: readiness.diagnose(args.surface, args.private_root),
    "store": storage.run, "handoff": handoff.run, "profile": profiles.run,
    "audit": research_audit.run, "investigate": investigation.run,
    "map": institution_map.run, "researchers": researchers.run, "opportunities": opportunities.run, "sources": sources.run, "plan": planner.run, "expand": vocabulary.run,
}

NEXT = {
    "investigate": "Retain the checkpoint digest privately. Verify pending stages and partial coverage.",
    "health": "Open privately in the offline panel. Review setup before any separate rehearsal.",
    "dossier": "Open the private JSON offline or use panel for a private HTML copy.",
    "case.portfolio": "Open the private JSON offline or build a private copy with panel.",
    "case": "Verify the selected IDs and revisions privately. Review stale assessments before reuse.",
    "onboard": "Verify the workspace, profile and revision privately. Review facts individually.",
    "onboard.create": "Reopen in a fresh process with the returned workspace ID and revision.",
    "setup": "Check status locally. Drive access remains unverified.",
    "status": "Verify storage access separately before any transfer.",
    "panel": "Open the private HTML offline and verify its revision.",
    "validate": "Review source accuracy separately.",
    "resources": "Compare versions and hashes with the approved revision.",
    "verify-probe": "Record the verified probe set privately.",
    "doctor": "Review the private readiness report and any untested surfaces.",
    "store": "Check status and preserve the accepted revision before another write.",
    "store.restore": "Verify the restored state and confirm the sole writer before resuming.",
    "profile": "Review this profile revision privately before using approved facts.",
    "handoff": "Confirm the current writer and epoch before any changes.",
    "handoff.prepare": "Verify the downloaded bytes and destination before release.",
    "handoff.release": "Keep the sender frozen. Verify both hashes at the recipient.",
    "audit": "Review incomplete branches, identity and evidence before using the private findings.",
    "opportunities": "Review routes, deadlines, dependencies, history and unresolved evidence privately.",
    "researchers": "Review the private inventory, author affiliations, roles and remaining checks.",
    "map": "Review the private map, unresolved branches and source checks before any separately authorized work.",
    "sources": "Review unresolved sources and language gaps before live work.",
    "plan": "Review pending and blocked work. Live research needs separate approval.",
    "expand": "Review candidate terms and missing translations before planning.",
}


def failure(exc):
    """Fixed codes and remedies only. Never serialize exception text, paths or argv."""
    if isinstance(exc, UsageError):
        return "usage", "Check command syntax with --help outside JSON mode."
    if isinstance(exc, FileExistsError):
        return "exists", "Preserve the existing file and choose a fresh private destination."
    if isinstance(exc, FileNotFoundError):
        if exc.filename == "pdftotext":
            return "pdf_reader", "PDF extraction needs pdftotext from Poppler. Try text or DOCX."
        return "missing", "Check the private input, configuration and selected revision."
    if isinstance(exc, (aois.PrivatePathError, PermissionError)):
        return "permission", "Use an owner-only private location outside Git and the installation."
    if isinstance(exc, storage.RevisionConflict):
        return "conflict", "Check ownership and reconcile with the current revision before retrying."
    if isinstance(exc, storage.StorageError):
        return "storage", "Check the writer, root permissions, revision and verified backup or transfer."
    if isinstance(exc, storage.records.Invalid):
        return "invalid_graph", "Check the research schema, references, dates and evidence."
    if isinstance(exc, (OSError, subprocess.SubprocessError)):
        return "unavailable", "Check local files, permissions and required offline tools."
    if isinstance(exc, (ValueError, KeyError, TypeError, IndexError, OverflowError, RecursionError,
                        BadZipFile, ElementTree.ParseError)):
        return "invalid_input", "Check the input format, required fields, decisions and revision."
    return "failed", "Preserve private files and check the last saved revision before retrying."
