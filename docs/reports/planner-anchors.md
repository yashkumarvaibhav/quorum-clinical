# Starting events and age ranges in AI drafts

## Progress

Reproduced all three reported failures. In a controlled replay, the same 26 saved plans succeeded without an explicit first flag on the starting event and all 26 failed with it. Age ranges using “between” failed separately even with a correct starting event.

## Changes

An anchor already means the earliest dated event unless the plan explicitly requests the latest lab. When the provider marks a plain anchor as first, the compiler now emits the same plan it would emit without the redundant flag. The model instructions explain this convention. A first result in a follow-up window still keeps its own selector. Contradictory first and latest flags, first plus an anchor value comparison, unsupported repetitions, exclusions and relative timing on the anchor remain invalid. The public count language and SQL have not changed.

The planner now accounts for each “between” separately. A statement about age must supply both inclusive limits and quote their positions. A lab interval still requires both comparisons on one measurement. A question can ask for both. The screen expands “between the ages of” and “between ages” locally with a map back to the original wording.

A bare first lab can set the date for another event. It cannot supply the value of a different reading of the same test. A first-ever event must agree with the starting event. The first 30 days after a prescription can form a time window. The first two tests still require an unsupported ordered sequence. A date used to establish age alone does not imply that an additional result occurred that same day.

No new dependencies, database migration, reload of clinical data, privacy change or automatic count execution. Restart the local API process to pick up the Python changes.

## Running the checks

```sh
uv run --locked pytest -q tests/test_anchors.py
uv run --locked pytest -q
uv run --locked ruff check quorum tests
uv run --locked ruff format --check quorum tests
```

The automated tests use simulated model responses. The first test replays the 26 applicable responses in the existing 80-question corpus after setting the flag on every plain anchor. Other tests cover both flag values, a product, a lab used as a date, time windows, source highlights, mixed age and measurement ranges, conflicting claims and missing evidence.

## Test results

The controlled replay improved from 0/26 to 26/26 with the explicit first flag. The unmodified starting-event cases also remained 26/26. The focused planner, screening, wording, grounding and review tests passed 230/230.

In a live draft-only check the three reported examples produced the following definitions.

| Request | Reviewed criteria |
|---|---|
| Stroke within 30 days after first aspirin | First aspirin prescription, then stroke on calendar days 1 through 30 |
| Under 40 when first taking simvastatin | At most 39 completed years at the first simvastatin prescription |
| Women between 45 and 55 at first hypertension diagnosis | Female, 45 through 55 completed years inclusive, first hypertension diagnosis |

The first live pass matched 11 of 12 expected plans. For a question containing both age at first aspirin and an HbA1c range, the model added an unsupported same-day condition. I clarified the instruction and added checks for missing and explicit timing. The second pass matched all 12 plans. The draft tests did not submit any counts.

A broader live check matched 28/29 plans, including all three reported examples. The miss was glucose above 140 mg/dL during the seven days before starting insulin. In three diagnostic repetitions, the model incorrectly marked the lab itself as first. The validator correctly refused each narrowed interpretation. I clarified that a window alone means any matching record, and added tests for both directions, including invented first and latest flags. The same three live trials then matched 3/3. The cumulative ledger through these diagnostic runs recorded $0.021019. The application estimates cost from reported tokens.

## Remaining work

The user's 251-question set is held out. The replay and live checks here use the repository's synthetic cases and new regression examples. They do not establish an updated score for that set. Generation can vary across runs. The source checks still refuse unsupported event sequences, missing numbers, mismatched units and ambiguous timing. A researcher must review the filters before counting.
