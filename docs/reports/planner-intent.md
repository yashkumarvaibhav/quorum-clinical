# Research intent and review

## Progress

Fixed the second set of 40 direct questions and expected plans before implementation. The existing 40 remain unchanged. The independent safety cases are additional checks. This change is limited to planning, review and evaluation.

## Changes

The provider returns a typed [research intent](../../quorum/intent.py). OpenAI uses a strict JSON schema and low reasoning by default. The other providers receive the schema as instructions and use the same server validator. Instructions include reviewed names grouped by kind, never patient rows, frequencies or the key. Screening still runs before sending a question or reply. It recognizes approved units and preserves original wording for highlights.

[Evidence checks](../../quorum/evidence.py) associate numbers with individual source occurrences, check operators and event scope, then compile the existing bounded count plan. [Unit handling](../../quorum/quantities.py) reads beyond a quoted number to catch clipped units. It uses reviewed aliases and the existing conversions with decimal arithmetic. Six feet and 72 inches both give 182.88 cm. Unrecognized units, missing units on height, weight or temperature, and conversions that cannot fit the existing decimal contract do not silently become canonical measurements. Other unitless lab thresholds follow the displayed catalog convention. Relative weeks use seven days. Existing approximations of 30 and 365 days remain for months and years.

Ordinary prescription wording includes any recorded prescription. Review displays this assumption and measurement conversions. The threshold reply **Any recorded result** requests occurrence without a cutoff. The same clarification cannot loop after that choice. An unresolved draft shows local explanations and cannot run. Transferring filters to a manual plan is explicit. The database consumes only a completed, unused, non-evaluation draft matching the submitted definition and the signed-in owner, site and applicable demo session. Earlier drafts must be recreated if they predate the compiler. The query engine and privacy release algorithm are unchanged.

## Run

For an existing local installation, stop the API, run `uv run --locked quorum-api --provision` for the selected hospital and restart it. Refresh each hospital after upgrading the draft function signature. A fresh local load already includes the change. Keep provider keys on the server.

```sh
uv run --locked --env-file .env quorum-api --demo
uv run --locked ruff check quorum tests scripts/planner*.py
uv run --locked ruff format --check quorum tests scripts/planner*.py
uv run --locked pytest -q
(cd web && npm test && npm run product)
uv run --locked python -m tests.browser
```

The following opt-in command spends money on synthetic drafts only. Choose the cumulative ledger ceiling for the installation in millionths of a dollar. Switch to `--effort medium` to compare the same questions. The command exits nonzero on any miss, including unnecessary clarification.

```sh
uv run --locked --env-file .env python -m scripts.planner_eval --live --provider openai --eighty --effort low --ceiling-micros 500000
```

## Test results

The [original set](../../scripts/planner_forty.py) and [additional set](../../scripts/planner_new.py) were frozen before implementation, the latter at `4cd6599`. All 80 require direct plans. The scorer compares the actual API plan to the expected plan, ignoring group order, omitted defaults and decimal formatting. No clarification, unsupported or privacy cases are counted toward the 80. A temporary harness ran four requests at a time through the signed-in API with the same scorer, a shared isolated PostgreSQL ledger and headroom for concurrent reservations. The repeat used another invented hospital in that installation. The CLI above runs sequentially, so timing may differ.

| gpt-6-luna run | Correct | Wrong ready | Unanswered | Calls | Median seconds | Estimated USD |
|---|---:|---:|---:|---:|---:|---:|
| Initial low | 79/80 | 0 | 1 | 88 | 2.39 | 0.067017 |
| Initial medium | 78/80 | 0 | 2 | 85 | 2.465 | 0.066711 |
| Final low | 80/80 | 0 | 0 | 81 | 2.46 | 0.061759 |

Both initial runs missed the short name for body temperature. Medium also asked about a question requesting both HbA1c and hemoglobin tests. Added the temperature alias and tightened handling of units, evidence and unsupported scopes before repeating low. The two initial runs had similar total cost. One comparison does not establish a general advantage for either effort.

A separate live API exercise used 20 invented questions. Four unsupported operations stopped locally, six unit or definition cases stopped or asked back, and ten returned the intended plans including two **Any recorded result** replies and an isolated unit reply. These 26 calls cost an estimated $0.020366. The total across all runs was $0.215853 at application rates, separate from a provider invoice. The earlier private question sets were unavailable.

Offline tests cover incorrect age direction, misassigned negation, timing and alternatives, clipped and incompatible units, repeated values, unsupported operations, unknown concepts, exact draft binding and incomplete drafts. Connected Chrome checks used simulated completions. Visually inspected clarification, incomplete, converted, prescription and unsupported screens at 360 and 1440 pixels. Site checks also ran at 390, 768 and 1920 pixels. The web suite passed 13 tests. No dependencies added.

## Remaining work

The results describe these synthetic cases. They cannot guarantee error-free intent recognition or safe handling of real patient text. Local heuristics still have language and scope limits. An explicit unit that produces a repeating decimal beyond the supported representation, such as glucose at 7 mmol/L, needs clarification. Ranges and first results after an anchor are unsupported. Same-day ordering, extra count semantics, release-history controls and scaling are separate engine tasks. No deployment.
