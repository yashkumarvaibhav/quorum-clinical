# Checking plain-language plans against the question

This is the historical tool-based planner report. See [Draft, check and repair](planner-draft.md) for the current implementation.

## Progress

The researcher and reviewer flows now share the same planner. Fake-service and browser checks cover the new behavior. Live provider accuracy is unmeasured. No new dependencies.

## Changes

- [Screening](../../quorum/screening.py) checks the question and each follow-up locally. Ordinary words no longer have to appear on an approved list. Personal lookup patterns, record references, full dates, contact details and addresses stop before any provider call. A possible name prompts a local rephrase. The suspect text is discarded from the provider conversation. Rephrasing is necessary even if the person says it is safe.
- [Planning](../../quorum/planner.py) reconstructs tool calls from the current draft. Search results carry reviewed terms and units. Failed checks include a bounded copy of the attempted plan and specific corrections. Replies are paired with their questions. Arbitrary assistant prose, provider errors, credentials, patient rows, earlier answers and release refusals stay out. A short model question can ask for missing criteria. A fixed prompt remains available if a plan tries to guess an undefined high or low cutoff.
- The former `grounding.py` compares both directions. For example, “women under 40 at first insulin prescription” requires female sex and an inclusive upper age of 39 at that anchor. Dropping either constraint or adding a lower age fails. Recognized selectors, timing, windows, repeats, lab operators, units, exclusions, latest values and alternatives are also checked. Search alone cannot justify adding a filter. Unsupported combinations can require clarification or manual editing.
- Plain hemoglobin now excludes HbA1c from its results. The blood test already ranked first in the local checkout but the model could still select the other code. “Hemoglobin A1c” remains searchable. A smoking status observation records that the question was asked. It cannot establish that the person smokes. The daily tobacco diagnosis is narrower, so ask whether that definition is intended.
- [Draft storage](../../quorum/drafts.sql) keeps the screened question visible on fallback and binds demo access to the sign-in session in addition to account and hospital. The shared demo account keeps one 30-start daily cap. Normal researchers can resume drafts from another session of their own account. Run still consumes the reviewed draft in the release transaction. Drafts that have not run can retain screened question text and replies. No automatic deletion policy has been added.
- Muse gets up to 13 seconds. OpenAI and Groq each get up to seven, subject to the same 20-second active deadline and six-step limit across attempts. The outer timer controls the entire HTTP call. The HTTP client’s shorter default read timeout is disabled. Spending reservations and the three-follow-up cap are unchanged.
- The officer test compares parsed instants, so equivalent fractional-second and UTC representations compare equal.

## Run

On an existing local installation, run `uv run quorum-api --provision` as the operator once for the new schema and grants. Start `uv run quorum-api --demo` with the provider keys in the environment. Use only made-up group questions. The [README](../../README.md#evaluate-the-planner-with-real-services) describes the one-command live evaluation.

```sh
uv run --locked python -m scripts.planner_eval --live
```

This command makes billable requests with configured keys. It uses an in-process FastAPI client on a loaded local synthetic database. It provisions the hospital and signs in as a demo researcher. Only the operator can mark that temporary session for evaluation. The 30-start evaluation allowance is separate from reviewers, with the same database-wide spend ledger. Logout removes the session marker. Evaluation drafts cannot be consumed by Run. The harness never posts to the counting endpoint.

The [30 cases](../../scripts/planner_eval.py) include 27 plan questions and three local privacy checks. Three plan questions expect a clarification and have a scripted answer. The runner compares typed plans, ignoring event order inside each group, equivalent decimal spellings and default fields. Missing or extra clarifications fail. A plan with the wrong grouping, timing, sex, age, threshold or code fails. A service outage or exhausted allowance can also cause a failure. The harness exits with 0 for all passed, 1 for case failures and 2 for setup failure.

## Verification

```sh
uv run --locked pytest -q
uv run --locked ruff check quorum tests scripts/planner_eval.py
uv run --locked ruff format --check quorum tests scripts/planner_eval.py
(cd web && npm test && npm run product)
uv run --locked python -m tests.browser
```

All 30 scripted cases passed with a fake service. The test supplied expected tool outputs, checked 57 simulated requests against the shared expense ledger and verified no change in the decision or release ledgers. Separate negative tests remove and invent constraints, change operators, swap anchor and event, inject personal details and exercise the repair exchange. Browser checks passed at 360, 390, 768, 1440 and 1920 pixels. All 13 web unit tests passed.

## Remaining work and expected misses

These are predictions for the live run, not observed failures.

| Case | Why it may fail |
|---|---|
| 1 | “How common” can ask for a proportion. The expected output is a count. A reasonable clarification will fail the strict comparison. |
| 14 | “Twice or more” could be interpreted as exactly twice or treated as a list request because the sentence starts with “Who”. |
| 23 | The model needs to preserve a strict age boundary, sex, repeated readings, lab cutoff and relative window together. Repairs can exhaust the step limit. |
| 26 | The model may propose the daily diagnosis without asking, or confuse it with a recorded smoking status. |
| 27 | The first clarification may ask only for age and miss the reference event. The script allows one reply. |

The local patterns cannot identify every name, particularly unfamiliar lowercase names, and some capitalized words will need rephrasing. Free text cannot be certified anonymous. Clinical synonyms and grammatical constructions are open-ended. The checker can reject a valid paraphrase or miss an unrecognized condition. Check the visible plan before Run. Provider latency and live success rates require the operator’s real-service run.
