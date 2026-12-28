# Question engine and FastAPI

For current selection, tie, ingestion and disclosure rules see [Counting on written calendar days](counting.md). Measurements below describe the earlier engine.

## Progress

Profiling both count paths and the release lock on the existing database. Keeping the original concurrency, refusal and isolation tests intact.

## Changes

The old SQL and procedural recount both ran under the hospital lock. In one local measurement the brief took 2.933 and 2.320 seconds respectively, and metformin alone took 11.770 and 1.787 seconds. The new primary query uses a narrow, ordered projection indexed by hospital, kind and term. The independent verifier bypasses that projection, retrieves original normalized rows with a covering code index or ingredient array index, and combines each clause's patient set separately. The primary query groups event matches by person. Both must produce the same ordered membership. No answer cache. Using the actual criteria when PostgreSQL plans each request fixed a slow generic join plan.

The shared publication lock still pins the snapshot during both calculations. Only after both finish does the hospital's exclusive transaction lock serialize release comparison, decision logging and commit. Read committed isolation lets a waiting query see the preceding release. Clinical events and private releases remain inaccessible to the reader. The local operator provisions its login inside publication. After committing a changed local snapshot, vacuum updates the visibility map for index-only reads. Maintenance failure leaves the committed answer intact and PostgreSQL can vacuum later.

FastAPI provides the routes and OpenAPI schema. Pydantic validates the same strict plan for HTTP and loading. Uvicorn serves loopback HTTP. FastAPI Offline supplies local Swagger assets so trying questions does not need a CDN. A first offline bundle could not display OpenAPI 3.1 and was replaced. The JSON reader rejects duplicate keys and preserves decimal precision before validation. Errors omit request values, access logs are disabled, response caching is disabled and cross-origin requests are rejected.

## Run and ask

Load once with `uv run quorum --data /path/to/folder`. Then run `uv run quorum-api` and open [the docs](http://127.0.0.1:8080/docs). External database setup remains separate. [The README](../../README.md#local-count-api) has the command-line example. Use `GET /search?q=insulin` or add `&kind=diagnosis`, `drug`, `product` or `lab` to narrow a search. Search returns up to 30 matches from a reviewed dictionary. It never queries current descriptions, patient rows or usage frequencies. A hit indicates vocabulary support only.

The reviewed names cover 152 diagnosis codes and 155 observation codes from the supplied data. Search includes normalized ingredient names, known product mappings and selected brand aliases. The original data is credited to MITRE under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Names were reviewed, simplified and given selected aliases. New descriptions are never published automatically. Unmapped structurally valid codes can still be queried directly. The search dictionary is shared across hospitals, so even a malicious description repeated throughout a new folder cannot add a name to the response.

The insulin group covers the recorded mixture and lispro, plus explicitly recognized insulin forms. A mixture is one prescription even when two ingredients match. Search shows the expansion. Other reviewed selectors include human insulin, penicillin G or V under penicillin, norethindrone with its acetate form and fluticasone propionate under fluticasone. These selectors describe recorded ingredients. They do not imply clinical interchangeability. See the [ingredient and brand rules](../exploration.md#generic-drug-rules), [insulin overview](https://www.medlineplus.gov/ency/patientinstructions/000965.htm) and [glyburide synonyms](https://pubchem.ncbi.nlm.nih.gov/compound/3488).

### Example POST bodies

Each line below is a complete request to `POST /questions`.

```jsonl
{"all":[{"drug":"insulin","exclude":true}]}
{"any":[{"drug":"metformin"},{"drug":"insulin"}]}
{"anchor":{"drug":"metformin"},"all":[{"lab":"4548-4","when":"after","within_days":90}]}
{"all":[{"lab":"4548-4","min_count":2}]}
{"all":[{"lab":"4548-4","unit":"%","op":">","value":"5.7","latest":true}]}
```

- A patient must meet all required clauses and at least one alternative when `any` is supplied. Both lists together allow eight clauses. There is no arbitrary nesting.
- Exclusion means no recorded match under that clause. Missing history, unrecognized ingredients or an incomplete observation period can change the interpretation. A released exclusion carries this warning.
- `within_days` limits the specified direction inclusively. Strictly after with 90 days means days 1 through 90. Use `on_or_after` to include day zero. The same rule applies backwards.
- `min_count` counts retained matching records after exact deduplication. Two different retained results on the same day can qualify. A single prescription containing multiple matching ingredients contributes once.
- A numeric latest comparison first chooses the last usable reading inside the window, then checks its value. A later low result defeats an earlier high result. The updated engine requires all usable readings tied on the selected day to pass. A bare lab means occurrence, including a held value with usable timing. A latest lab occurrence can also anchor other events. No value filter on a latest anchor. Latest and exclusion each require a minimum of one.

## Verification and performance

I compared both database lists with a third, separate pass over the four supplied CSVs. That pass recognized medication names by whole words in the original descriptions, used unshifted written days, calculated adulthood from birth, removed exact repeated observation rows, and selected the latest by written day and file position. It compared sets through the local private linkage without emitting identifiers. All twelve cases in [the benchmark](../../scripts/benchmark.py) agreed, including the five new forms, latest after an anchor, and two later tests with no insulin recorded. The files contained 42,357 insulin prescriptions across two products. The brief returned 66 by HTTP. Raw agreement was checked privately even when a count was refused by the API.

Reproduce the HTTP timing with a separate home. Running the benchmark creates release history. It exercises the actual local server, using new HTTP connections, five passes over twelve plans and four synchronized batches of six. It reports seconds through a verified release or privacy refusal, excluding server startup. No timing assertions run in shared CI.

```sh
unset DATABASE_URL QUORUM_API_DATABASE_URL QUORUM_KEY_FILE
export QUORUM_HOME="$(mktemp -d)"
uv run --locked quorum --data /path/to/folder
uv run --locked python scripts/benchmark.py
```

The final isolated local run after index maintenance gave the following results in seconds.

| Question | Sequential median | Sequential maximum |
|---|---:|---:|
| Brief | 0.354 | 0.794 |
| Metformin | 0.251 | 0.293 |
| Insulin | 0.422 | 0.682 |
| No recorded insulin | 0.400 | 0.578 |
| Metformin or insulin | 0.558 | 0.630 |
| Above threshold within 90 days | 0.300 | 0.394 |
| Two or more tests | 0.255 | 0.314 |
| Latest above threshold | 0.374 | 0.397 |
| Latest after metformin | 0.374 | 0.422 |
| Sex alone | 0.085 | 0.118 |
| Diagnosis alone | 0.099 | 0.123 |
| Repeated later tests and exclusion | 0.545 | 0.594 |

The maximum among six simultaneous brief requests was 0.703 seconds. Six metformin requests peaked at 0.352. Across the two mixed batches the maximum was 0.766. Before post-load visibility maintenance under concurrent machine load, one mixed batch took up to 1.417 seconds and one brief reached 1.201 seconds. A single run cannot guarantee a latency ceiling across all hardware, workloads, plans or growing release histories.

In a separate instrumented run on an isolated database, I timestamped the point immediately after the hospital lock was granted and measured through the client's return after commit and connection close. Across 24 requests the median was 5.4 ms and the maximum 18.2 ms. This slightly overstates lock duration. No timing field or private reason is exposed in the API.

I exercised the docs through Chrome, ran the default plan using Try it out and saw 66 with no third-party requests. All 89 Python tests passed. Lint and formatting passed. All automated patient fixtures are invented. The original refusal, simultaneous-process restart, mismatched membership and database denial tests are unchanged.

## Remaining work

Keep arbitrary free-text predicates, patient-level drill-downs and unbounded nested Boolean expressions out of this version. They make it harder to bound work and reason about disclosure. Pairwise history cannot prevent all multiple-question attacks. No randomized privacy guarantees, end-user sign-in, AI integration or changes to the sample application. “Never” means no qualifying evidence in these files. Ambiguous products and previously unseen terms need vocabulary review. Faster reads add index storage and work at load time. External database operators should maintain visibility and statistics after bulk replacements.
