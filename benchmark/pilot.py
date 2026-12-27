"""Audit declared I09.3 usage and coverage from three private arm summaries."""
import argparse
import json
from pathlib import Path
import sys

if __package__:
    from .readiness import private_path, save_report
    from .run import decode, pinned
else:
    from readiness import private_path, save_report
    from run import decode, pinned


ARMS = ("A", "B", "C")
CRITERIA = ("map", "people", "history", "opportunities", "recovery", "profile")
LIMITS = {
    "requests": 40,
    "pages": 30,
    "retries": 2,
    "elapsed_seconds": 1800,
    "metered_or_paid_requests": 0,
}
FIELDS = {"schema_version", "arm", "status", "coverage", *LIMITS}
REQUEST_SUBCOUNTERS = ("pages", "retries", "metered_or_paid_requests")


def read_summary(path, expected=None):
    path = private_path(path)
    raw = path.read_bytes() if expected is None else pinned(path, expected)
    row = decode(raw)
    if not isinstance(row, dict) or set(row) != FIELDS:
        raise ValueError("Invalid arm fields")
    if type(row["schema_version"]) is not int or row["schema_version"] != 1:
        raise ValueError("Unsupported schema version")
    if row["arm"] not in ARMS or row["status"] not in ("completed", "partial", "untested"):
        raise ValueError("Invalid arm or status")
    usage = {key: row[key] for key in LIMITS}
    if any(type(value) is not int or not 0 <= value < 2**53 for value in usage.values()):
        raise ValueError("Invalid usage counter")
    if any(usage[key] > usage["requests"] for key in REQUEST_SUBCOUNTERS):
        raise ValueError("Inconsistent request counters")
    coverage = row["coverage"]
    if (not isinstance(coverage, dict) or set(coverage) != set(CRITERIA)
            or any(value not in ("covered", "missing", "untested") for value in coverage.values())):
        raise ValueError("Invalid coverage")
    if row["status"] == "untested" and (
        any(usage.values()) or any(value != "untested" for value in coverage.values())
    ):
        raise ValueError("Untested arm has reported usage or coverage")
    return row


def index(rows):
    by_arm = {row["arm"]: row for row in rows}
    if len(by_arm) != len(rows):
        raise ValueError("Duplicate arm")
    return by_arm


def audit(rows, snapshots):
    finals = index(rows)
    checkpoints = index(snapshots)
    if set(finals) != set(ARMS):
        raise ValueError("Supply all three arm summaries")
    arms = {}
    for arm in ARMS:
        final = finals[arm]
        checkpoint = checkpoints.get(arm)
        if checkpoint is not None and (
            checkpoint["status"] != "partial" or final["status"] == "untested"
            or checkpoint["coverage"]["recovery"] == "covered"
            or any(checkpoint[key] > final[key] for key in LIMITS)
            or any(final[key] - checkpoint[key] > final["requests"] - checkpoint["requests"]
                   for key in REQUEST_SUBCOUNTERS)
        ):
            raise ValueError("Inconsistent interruption checkpoint")
        usage = {key: final[key] for key in LIMITS}
        arms[arm] = {
            "status": final["status"],
            "usage": usage,
            "coverage": final["coverage"],
            "budget_violations": [key for key, limit in LIMITS.items() if usage[key] > limit],
            "checkpoint": "pinned-counters-consistent" if checkpoint is not None else "not-supplied",
        }
    checkpoint_request_counts = {checkpoint["requests"] for checkpoint in checkpoints.values()}
    return {
        "schema": "aois-live-pilot-audit/1",
        "basis": "declared-arm-summaries",
        "limits_per_arm": LIMITS,
        "arms": arms,
        "warnings": ["unequal-checkpoint-request-counts"] if len(checkpoint_request_counts) > 1 else [],
    }


def performance(report, snapshots):
    """Describe declared resource differences without inferring quality or effectiveness."""
    arms = report["arms"]
    stops = {row["arm"]: row["requests"] for row in snapshots}
    comparisons = {}
    for later, earlier in (("B", "A"), ("C", "B")):
        pair = (earlier, later)
        ran = all(arms[arm]["status"] != "untested" for arm in pair)
        if not ran:
            parity = "untested"
        elif any(arm not in stops for arm in pair):
            parity = "missing"
        elif stops[later] != stops[earlier]:
            parity = "unequal"
        else:
            parity = "equal-request-counts"
        comparisons[f"{later}-{earlier}"] = {
            "usage_delta": {
                key: arms[later]["usage"][key] - arms[earlier]["usage"][key] if ran else None
                for key in LIMITS
            },
            "checkpoint_parity": parity,
        }
    return {
        **report,
        "schema": "aois-pilot-performance/1",
        "checkpoint_requests": {arm: stops.get(arm) for arm in ARMS},
        "comparisons": comparisons,
        "unavailable_from_declarations": [
            "verified_recall", "incremental_verified_yield", "false_merges", "false_open",
            "wrong_identities", "stale_as_open", "unsupported_claims", "bad_citations",
            "lost_evidence", "secret_exposure", "unauthorized_actions", "reviewer_minutes",
            "observed_spend", "country_and_language_coverage",
        ],
        "conclusion": "Incremental benefit undetermined. Retain the current method pending retest.",
    }


class PilotArguments(argparse.ArgumentParser):
    def error(self, _):
        self.exit(1, "Invalid pilot audit command. Use --help for accepted arguments.\n")


def main():
    parser = PilotArguments(description=__doc__, allow_abbrev=False)
    parser.add_argument("arms", type=Path, nargs=3, help="Three owner-only JSON summaries outside Git and plugins")
    parser.add_argument("--checkpoint", action="append", nargs=2, default=[], metavar=("PATH", "SHA256"),
                        help="Optional same-format interruption summary and its previously recorded digest")
    parser.add_argument("--performance", action="store_true",
                        help="Include I09.4 descriptive resource comparisons and evidence limits")
    parser.add_argument("--output", type=Path, help="Optional fresh owner-only report file")
    args = parser.parse_args()
    try:
        rows = [read_summary(path) for path in args.arms]
        snapshots = [read_summary(Path(path), digest) for path, digest in args.checkpoint]
        report = audit(rows, snapshots)
        if args.performance:
            report = performance(report, snapshots)
        if args.output is not None:
            save_report(args.output, report)
        print(json.dumps(report, sort_keys=True))
    except (OSError, ValueError, RecursionError, RuntimeError):
        print("Pilot audit input or output rejected. See the I09.3 runbook.", file=sys.stderr)
        return 1
    return 2 if any(arm["budget_violations"] for arm in report["arms"].values()) else 0


if __name__ == "__main__":
    sys.exit(main())
