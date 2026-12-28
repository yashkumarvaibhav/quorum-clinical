# Asking about the full catalog

## Progress

I grouped the supplied files by distinct patient per code. For ingredients, I split each reviewed combination prescription and deduplicated patients again across products. The ten-person cutoff gave 491 targets. The test includes all observations, even nonnumeric records such as a smoking-status entry. A prescription for an ingredient and a particular formulation are separate questions.

I saved the starting version at `8c551c1` and tested one fixed everyday expression per target against that version and the revised planner. I also ran a separate model evaluation through the authenticated local demo. No live site, private questions or patient records were used for the AI evaluation.

## Changes

- [Reviewed phrases](../../quorum/everyday.txt) bind complete expressions to a kind and a catalog entry. The first label after the code is the spoken label. A product can include its strength or formulation. The system never infers a daily dose. Generic ingredient requests still include combination prescriptions. Local search uses the same spellings.
- [Ambiguous names](../../quorum/alternatives.txt) offer complete questions. A choice preserves the other criteria and goes through screening again. For example, high cholesterol can mean a diagnosis, a high total cholesterol measurement or high LDL. Measurements still need a threshold. A specific phrase such as “arthritis of the knee” takes precedence over “arthritis”. Both hormone receptor codes with the same official description have distinct labels.
- The AI still interprets the full screened question. The server checks its structured response against the source, including original spans, quantities, group membership and event order. The new vocabulary does not expand the spelling corrector. Name-like brands require explicit product wording and use non-name formulation labels outside. Both the question and replies go through local privacy checks. No CSV descriptions, patient-name index or live event frequencies feed these rules.
- Unknown terms prompt a local catalog message or a privacy warning. A missing catalog match means no reviewed entry could be found for that wording. It cannot establish that zero people have a condition. Zero and other counts under ten remain private. An unfamiliar folder still loads and can be queried by supported codes. New clinical names need review before outside AI can see them.
- No new dependency or deployment. The container includes the two reviewed text files. Schema 13 uses draft format 5 so old approvals cannot bypass revised evidence checks. Run the loader for a local upgrade. For an external database follow the operator upgrade steps in the README.

## Run

```sh
uv run quorum --data /path/to/folder --open
uv run --locked python -m scripts.catalog_coverage --data /path/to/folder --verbose
uv run --locked pytest -q tests/test_everyday.py tests/test_catalog_scope.py tests/test_planner.py
uv run --locked pytest -q
uv run --locked ruff check quorum tests scripts/catalog_coverage.py
uv run --locked ruff format --check quorum tests scripts/catalog_coverage.py
(cd web && npm test && npm run product)
uv run --locked python -m tests.browser
bash scripts/check-repo.sh
```

Omit `--data` from the coverage command to replay the [fixed list](../../tests/everyday.json) without files. The command makes no network calls. It checks screening, a possible explicit selection or correction, the actual outbound question and shortlist, then simulates an interpretation that quotes the unique term. Only a validated ready plan with exactly the expected kind and selector passes. A generic name such as ibuprofen does not get credit for a particular tablet. Some short official names are already common speech. The list was curated alongside the dictionary. It measures reachability, not the probability of understanding an arbitrary visitor.

## Results

| Check | Starting version | Intermediate | Final |
|---|---:|---:|---:|
| **Everyday expression reaches the right selector** | **61/491 (12.4%)** | | **491/491 (100%)** |
| Diagnoses | 15/133 | | 133/133 |
| Ingredients | 34/100 | | 100/100 |
| Prescription products | 1/115 | | 115/115 |
| Tests and other observations | 11/143 | | 143/143 |
| Live AI correct immediately | 18/50 | 36/50 | 48/50 |
| Live AI correct within two attempts | 23/50 | 47/50 | 50/50 |
| Wrong ready plans | 0 | 0 | 0 |
| Unresolved after two attempts | 27 | 3 | 0 |
| Owner examples, live AI | | | 13/13 with one choice |
| Last two challenge rounds, privacy failures | | | 0/480 and 0/544 |
| Last two challenge rounds, wrong plans accepted or offered for confirmation | | | 0/93 and 0/91 |

Two writers received synthetic facts, a role and a request for a natural first question and a clearer retry. They had no application code, dictionary, planning instructions or records. Separate calls to openai/gpt-oss-120b wrote 30 and gpt-6-luna wrote 20. The latter is also the planner model. The [50 pairs and scoring keys](../../tests/catalog_questions.jsonl) cover 22 distinct diagnoses, 19 ingredients, five formulations and 14 observations. The first questions were unique and checked against earlier question fixtures. The owner's separate private 24/50 result is not part of this comparison.

I scored the first ready response by comparing canonical plans including sex, grouping, thresholds, units, order and repetition. No count was requested. A wrong ready response ends that case. I corrected two expected plans to reflect wording added by the writers. Both versions of the clopidogrel question specified men, and both ALT questions specified the latest result. The first correction explains the original apparent wrong plan. The original questions are unchanged. The intermediate misses involved a combination tablet, an allergy test and heart-rate units. The final two local choices replaced “folks” with “people” and chose hyperlipidemia. Neither used a second AI answer. The later runs reused inspected questions and are regression results, not a fresh estimate of accuracy.

The application ledger recorded 138 planning calls costing an estimated $0.044700. Writer calls added $0.002930 for **$0.047630 total** at the configured rates. This is an estimate, not a bill.

## Attempts to break it

The initial challenge accepted 66 of 112 deliberately altered or ambiguous interpretations. Minor connectors could move an unrelated condition into an “or” list or swap the anchor. Verifying adjacent terms and scope stopped those attempts. The next set exposed nine more cases out of 186 involving leading time clauses and alternatives mixed with timing. Both sets passed after repair. The validator asks for clarification when scope is uncertain.

Local tests also placed words from synthetic name and city fields in subject, address, greeting, aside and reply positions. Some dictionary words escaped after “hi” or “tell”. Grammar checks now require a group or a supported question in those positions. The repeat found no accepted placements in those templates. No source names were sent or saved as test fixtures. The [last two rounds](../../tests/test_catalog_scope.py) used fresh combinations and deliberately incorrect model responses with no network traffic.

## Remaining limits

A short alias can be less precise than its catalog record. Check the displayed diagnosis, specimen and formulation before counting. In particular, miscarriage here refers to the recorded first-trimester diagnosis. A closed vocabulary and these probes cannot prove anonymity or complete understanding of all possible text. Use synthetic questions only. If no question-dependent disclosure is acceptable, use the manual form with AI off or an isolated hospital service.
