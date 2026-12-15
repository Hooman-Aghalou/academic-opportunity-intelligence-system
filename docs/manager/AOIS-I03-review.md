# AOIS-I03 · Research contract review

15 December 2026. The owner accepted I02 at 82ae33a6cd7b0228ab0ad4bd68575ad4006afa31. PR #3 merged at 24be3a7dcec20be71fb90bcaf3a3129571bf8692. Review the exact I03 pull request head against that merge. Independent review is pending.

[Record map and operating instructions](../runbooks/research-records.md) · [Synthetic fixture](../../tests/fixtures/research-example.json)

Run `python3 -B -m unittest discover -s tests -v` and `git diff --check 24be3a7dcec20be71fb90bcaf3a3129571bf8692 HEAD`. Exercise validation with a private copy of the fixture. Inspect typed references, evidence scope, duplicate keys, unknowns, cycle dates, same-name people, decision reversals, profile boundaries and direct export refusal. Confirm rejected writes do not advance the manifest.

This change uses only fictional data and offline checks. It does not certify external truth, automatic identity resolution, client portability or live collection. No automatic task is enabled. The next approved roadmap dependency after review is I10 private transfer.
