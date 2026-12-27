# Live planner comparison

## Progress

The independent [40 questions and expected plans](../../scripts/planner_forty.py) were frozen at `c5aa430` before changing the planner. The first live run used the restored planner. Ten answers matched exactly and six more were ready with different filter structures. All six repeated the anchor as a required event. Six questions were blocked locally, 13 requested clarification, three declined and two exhausted repairs.

I made one answer-key mistake. Question 5 asks in Spanish how many patients have diabetes. I had attached the asthma plan. Commit `1d24f51` changes only that diagnosis to diabetes. All question wording stayed fixed. The baseline screened out that question. The second command had already loaded the old key and printed 39/40. Comparing the saved draft with the correction gives 40/40.

## Changes

- OpenAI uses low reasoning effort with storage disabled. The instructions include a complete example with an age, an anchor, a required diagnosis and a timed measurement. No provider sees the answer key.
- A real contradiction goes back for up to two repairs. The server checks numeric excerpts against their original positions, including an inequality or unit cropped out of the quote. A clipped decimal, unsupported cutoff, altered sex, conflicting unit or incorrect strict age cannot pass those checks. A conflicting use of the same number also disqualifies that attempt from fallback.
- The server keeps a resolved filter when a synonym, a comparison or the scope of a timing cue needs review. The review page shows locally written hints above the existing editable filters. Select a filter to inspect its source. Only **Run count** submits the reviewed plan.
- The planner removes an exact duplicate of the required starting event and puts a single alternative in the required group. These equivalences are applied to the plan before review. Evaluation still compares the actual API plan with the expected structure.
- The privacy screen checks a copy with accents folded, keeps the original wording for highlights and still blocks suspect names, contacts, dates and identifiers. A known group or clinical term inside a possible lookup no longer triggers a refusal by itself.
- Only operator-registered evaluations get 160 daily starts. Researcher and reviewer starts remain at 30. The shared $1 daily and $5 total limits and the reservation per step are unchanged. No new dependency.

## Run

Use the existing loaded synthetic installation and a server-side provider key. Each live run can cost money. The extra ceiling below is an absolute total for the local spend ledger in millionths of a dollar. This comparison began at zero recorded microdollars. The database separately includes the existing pre-launch allowance in its shared limits.

```sh
uv run --locked python -m scripts.planner_eval --live --provider openai --forty --ceiling-micros 500000
```

The command starts signed-in evaluation drafts through the application. It never submits a count. Each plan must be ready with the expected clarification behavior, filters, units and values. Group order and decimal formatting do not affect the score. All 40 questions in this set have direct answers. A request for clarification counts as unanswered.

## Test results

OpenAI `gpt-6-luna`, same 40 questions in the same order. Costs use the application's recorded token rates and rounding.

| Run | Exact | Ready but different | No ready plan | With hints | Provider calls | Ledger cost |
|---|---:|---:|---:|---:|---:|---:|
| Restored planner | 10/40 | 6 | 24 | 0 | 41 | $0.003704 |
| After changes, corrected key | 40/40 | 0 | 0 | 2 | 40 | $0.006308 |
| Final repeat | 39/40 | 0 | 1 | 2 | 42 | $0.006683 |

The six baseline differences were redundant representations and may give identical counts. The final repeat asked for clarification on question 5. The script returns a nonzero status for any miss, including a clarification. The local ledger recorded $0.016695 across 123 calls. This is an estimate from service usage, separate from a billing statement.

Local checks passed for 249 Python tests, 13 web tests, lint, formatting, the connected build and browser checks at 360, 390, 768, 1440 and 1920 pixels. The browser checks use simulated responses and cover review hints after reload, source highlights, edits and explicit execution.

```sh
uv run --locked ruff check quorum tests scripts/planner*.py
uv run --locked ruff format --check quorum tests scripts/planner*.py
uv run --locked pytest -q
(cd web && npm test && npm run product)
uv run --locked python -m tests.browser
```

## Remaining work

These repeated measurements describe this set only. They do not measure the earlier 20 or 54 questions. Check a fresh sample before extrapolating. Exact quotes can still be assigned the wrong meaning. Unrecognized terminology, unfamiliar unit notation and translated wording need particular care. Local screening is a precaution for synthetic group questions and cannot certify anonymity.
