# I04 · Review packet

15 December 2026. Review the second task commit against I10 at 6a3edf5c3d8c5913e8bcb539a9b412b717edef29. The owner requested both tasks in sequence. Independent review is pending.

Follow the [field vocabulary runbook](../runbooks/field-vocabulary.md). Run `python3 -B -m unittest discover -s tests` and inspect the [technical pack](../../config/fields/technical.json) against Plan §4 and F03–F08. Confirm the absence of a cross-topic requirement, ranking cutoff, applicant assumptions and provider calls. Check multilingual collisions, contextual acronyms, reverse links, uncertain translations, private proposals and handoff readback.

The synthetic full-catalog example produced 711 candidates across 60 concepts, including one unmapped proposal. There were 655 research phrases and 56 possible unit searches, with 90 requested translation gaps, one acronym check and one unmapped seed. The 502-input regression initially expected a single language for repeated abbreviations. Inspection confirmed that the fixture contains two languages. The corrected test checks every origin count by language. The suite passed locally.

The pack is an initial set of suggestions. Local-language coverage is partial. No investigation ran and no recall estimate is available. I05 private background intake follows owner acceptance. Actual second-computer and fresh cloud handoff tests remain open.
