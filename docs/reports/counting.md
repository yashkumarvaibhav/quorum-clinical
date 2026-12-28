# Counting on written calendar days

## Progress

The supplied data gave 66 for the brief, 325 for first systolic below 130 after first lisinopril, 1,323 for an HbA1c in the inclusive 6–6.5% range and 23 for first HbA1c above 6% after first metformin. I reproduced the three new totals with a separate CSV pass and then verified the released HTTP results. I found no tied first follow-up days in those two supplied first-result examples. Invented histories exercise the tie rule.

## Changes

Choose the time window first. For a numeric first or latest comparison, find the earliest or latest written day with a usable measurement in that window. All usable readings on that day must pass. No usable day means no match. This deliberately conservative rule avoids claiming a time order within a calendar day. Exclusion negates that whole match, so it can include people with missing history. Bare test occurrence can still include a held value with a valid date. A numeric starting event retains the earlier meaning of first **matching** day.

A range is one predicate. Both bounds use one unit and one reading. A required pair of positive numeric clauses for the same lab, window and selection is refused as ambiguous. Separate time scopes remain available. Record repetition counts retained matches after exact deduplication. Distinct days count only dated matches, with all matching records on a day contributing once. A repeated Boolean clause adds no information and is evaluated once within its group.

The primary count ranks the projected days and checks every tied result. For lifetime comparisons it indexes the raw boundary readings at publication, before seeing any question. The verifier reads original normalized records, uses signed differences for values and tests whether the first or last failed day coincides with the selected day. For lifetime comparisons the smallest and largest readings on the selected day are sufficient for the supported comparisons. The verifier seeks them independently, skipping people already settled by other clauses. The two mutable panel codes always take the full history route. The database compares sorted membership before release. Both paths rely on the same ingestion and reviewed vocabulary. Agreement cannot establish user intent or correct a shared input error.

The loader validates whole timestamps without shifting time zones, holds starts outside the known lifespan for diagnoses and medicines as well as tests, and preserves the written birth and death days as valid boundaries. In the supplied data it held 141 medication starts and 2,081 observations outside lifespan, including two protein exceptions. No product conflicts were found. Unparseable starts cannot establish order. Undated medication and diagnosis evidence still supports untimed occurrence. A known product with conflicting reviewed ingredients, a device label or an explicit negation goes on hold even for code-only questions. Blank labels can use a known code. The guard uses reviewed terms and selected wording, so unrecognized text can escape it. No new dependencies.

The minimum of ten and historical pairwise checks still run. While holding the same hospital release lock, the database also considers the candidate with every pair of earlier released or background groups. For each placement of the minus sign in A + B − C it counts people with nonzero signed contributions. One through nine blocks the release. A total difference greater than 18 in magnitude cannot come from nine people, since each contributes at most two. A count alone never proves safety. Researchers get the same refusal and no extra fields. Longer combinations, outside knowledge and refusal patterns remain risks. The comparison work can grow quadratically with the number of distinct groups. See [release decisions](../decisions.md#research-releases-across-loads).

## Running it

Stop older API processes. Reload each hospital with its existing key and home, keeping the original hospital option. Provisioning alone cannot replace the projection. These examples use the default local hospital.

```sh
uv sync --locked
uv run quorum --data /path/to/folder
uv run quorum-api --demo
```

Select **Researcher** and **Build a plan**. For first follow-up, select the medicine first. Add the lab, its comparison and value, then choose **On a later calendar day** and **First usable day**. For a range select **between**. For separate dates, set **At least** above one and choose **distinct days**. Review the filters on the answer page. A plain-language draft requires its own review before execution.

Each line is a separate authenticated POST to `/questions`.

```jsonl
{"anchor":{"drug":"lisinopril"},"all":[{"lab":"8480-6","unit":"mm[Hg]","when":"after","first":true,"op":"<","value":"130"}]}
{"all":[{"lab":"4548-4","unit":"%","op":">=","value":"6","upper_op":"<=","upper_value":"6.5"}]}
{"anchor":{"drug":"metformin"},"all":[{"lab":"4548-4","unit":"%","when":"after","first":true,"op":">","value":"6"}]}
{"all":[{"lab":"4548-4","min_count":2,"distinct_days":true}]}
```

## Test results

I loaded all four files in reverse order without shifting and compared both lists privately against the ordinary shifted load. After the performance change I compared 19 plans in both directions of counting, using the same identity map across replacements. Every membership matched. The supplied data also gave 1,757 for tests on at least two distinct HbA1c days. After tightening timestamp and label checks I rescanned the four files and found no additional exclusions. The independent file answer remained 66.

| Attempt | What happened and what changed |
|---|---|
| Different readings satisfy opposite bounds | The old two-clause approach could include both. One reading must meet both limits. Including only the lower endpoint gave 1,322, only the upper gave 1,283 and excluding both gave 1,282 in the CSV pass. |
| First low then high, high then low, opposite results tied on one day, held units at both ends, repeated and shuffled rows | First and latest choose the day before comparison. The day tie rule, exact decimals, signed windows, grouped alternatives and separate days are exercised against hand-derived results and a Python oracle. |
| Impossible start with a bad stop, unknown product by code, pre-birth diagnosis, named ingredient or brand differing from the code | The stop warning and unresolved-product exception could bypass chronology. Start validity now takes precedence. The separate file calculation distinguishes the literal question from validated eligibility. |
| Product label describing an insulin pump, refusal or allergy, or a plausible day followed by a broken time | Those could survive a known code or date prefix. The loader now holds this evidence or removes unusable timing. |
| Release two groups of 12 and a union of 23 in different orders | Initial implementation missed the largest group requested last. All three sign placements now run. An existing panel-review example also exposed one person via 11 + 12 − 22. Its last release is now refused. |
| Delete the primary first-day projection, simulate an outdated installation or swap members while preserving the count | Withheld on disagreement or unavailable installation. A failed verification does not publish a count. |
| Drop “first”, misread “first two”, “second”, “strictly between” or “more than two distinct days”, or use the first-ever test and borrow another high result | Earlier drafts could silently broaden these. The planner checks ordinal scope, endpoints, units and day counts against the source and blocks unsafe confirmation. The offline example parser declines first-lab requests. |
| Run eight common latest-lab alternatives | Initial database time was about 2.04 s. Boundary indexing and skipping settled alternatives brought the two calculations to about 0.21 s in a subsequent local measurement. No answer cache. |

### Final adversarial rounds

I ran the generated-history oracle again with fresh seeds and separately sent malformed HTTP plans and simultaneous requests to a disposable invented hospital. The two rounds used new cases after the last scope fix.

- **Round 1** used seed 47 for 40 plans. I tested five signed timing boundaries with readings just outside 100 and 105 by one unit in the twentieth decimal place. I tried a backwards upper operator, an oversized exponent, integer truth values, a day count without repetition and explicit null. With a previous group of 20, I raced a disjoint 20 against a total of 49 covering both. One released and one was refused. No new failure.
- **Round 2** used seed 83 for 40 plans. I tested five leap-day windows at 27, 28, 29 and 30 days. I tried first and latest together, numeric exclusion, equality as a lower bound, a reversed interval and a wrong unit. When the competing total was 50, both requests released as expected at the ten-person boundary. No new failure.

### Reproduction

```sh
uv run --locked ruff check quorum tests
uv run --locked ruff format --check quorum tests
uv run --locked pytest -q
(cd web && npm ci && npm test && npm run product)
uv run --locked python -m tests.browser
```

Use a disposable local home for the [HTTP benchmark](../../scripts/benchmark.py). It writes real release history. The measurements exclude load, startup, AI drafting and human review.

```sh
unset DATABASE_URL QUORUM_API_DATABASE_URL QUORUM_KEY_FILE
export QUORUM_HOME="$(mktemp -d)"
uv run --locked quorum --data /path/to/folder
uv run --locked python scripts/benchmark.py
```

Five sequential passes over 19 plans used new HTTP connections. Four more batches each synchronized six requests. All returned a verified release or privacy refusal. The slowest of the 95 sequential requests was 311 ms. The slowest of the 24 concurrent requests was 320 ms. A timing sample cannot guarantee the same limit for every plan, machine, file size, history or workload.

| Plan | Sequential median | Maximum |
|---|---:|---:|
| Brief | 125 ms | 173 ms |
| First systolic | 224 ms | 242 ms |
| Inclusive range | 112 ms | 126 ms |
| First HbA1c | 121 ms | 131 ms |
| Two distinct days | 133 ms | 135 ms |
| Eight latest alternatives | 199 ms | 225 ms |
| Eight first alternatives | 267 ms | 311 ms |

The connected Chrome test passed at widths 360, 390, 768, 1,440 and 1,920. I inspected the form and released answer images at 360 and 1,440 and regrouped the mobile comparison controls after the first inspection. Browser tests use invented patients and simulated model responses. Thirteen web unit tests passed. The two live draft-only runs each matched five expected plans from screened group questions, including both spellings of the range with and without percent signs. The application ledger recorded $0.003633 total for ten calls. These are application cost estimates. No source rows or count results went to the model.

## Remaining work

Selections use calendar days only. We cannot infer the order of measurements within one day, the true first exposure before records begin, a medication course from a start date, or arbitrary sequences such as the second result. Review unfamiliar vocabulary locally. A correct count for a reviewed plan cannot prove a natural-language interpretation. Exact release checks have the composition limits above.

The supplied synthetic data is credited to MITRE, Coherent Data Set, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Aggregates here use normalized dates, reviewed product mappings and measurement rules.
