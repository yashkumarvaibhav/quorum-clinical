# Single-call research planning

## Progress

Freeze additional synthetic questions before tuning. Keep the original eighty unchanged. Check outbound data, semantic mutations, live plans and the three review states separately.

The original 80 were retained. The additional 40 were committed at `499f67c` before implementation. They include English, Spanish, French, German, Portuguese and Latin-script Hindi. These are development cases. They cannot establish performance on independent authors.

## Changes

- Screen the complete question and every reply locally. Require approved clinical phrases, vocabulary, units, punctuation and quantities with a recognizable role. Recheck at serialization. Unknown text stays local, including on resumed drafts. Suggest a close reviewed name for a single unfamiliar term. The provider still receives accepted synthetic wording and quantities. This is a closed vocabulary restriction, not anonymization of arbitrary free text.
- Send only relevant names. Use one low-effort OpenAI interpretation by default. A draft cannot fall through to another model, retry after errors or send a failed plan back. Unambiguous clarification choices such as current versus ever prescribed are collected before the call. An isolated unit can be bound locally afterward.
- Keep typed, non-executable intent and local decimal conversions. A known synonym can recover a unique original clinical span when an excerpt was translated. Exclusions, age reference, direction, repetition, numbers, comparisons and associations are checked separately. An explicit minimum delay cannot become a maximum window.
- A checked draft still requires deliberate review and Run. A contradiction displays the original wording and asks the researcher to revise or build manually. A blocked operation explains what cannot be counted. A partial draft can never authorize a count. Previously compiled drafts must be recreated. Execution requires compiler version 2 both in Python and in the database.
- The query engine, release rules and attribution are unchanged. No dependencies added.

## Run

After stopping the local API, run `uv run --locked quorum-api --provision` for each existing hospital, with its usual hospital argument. Fresh loads already install the updated function.

```sh
uv run --locked ruff check quorum tests scripts/planner*.py
uv run --locked ruff format --check quorum tests scripts/planner*.py
uv run --locked pytest -q
(cd web && npm test && npm run product)
uv run --locked python -m tests.browser
```

Optional paid measurement on an isolated local synthetic load, with a cumulative ceiling in millionths of a dollar. This only creates evaluation drafts.

```sh
uv run --locked --env-file .env python -m scripts.planner_eval --live --provider openai --styles --effort low --ceiling-micros 100000
```

## Test results

The connected browser suite exercises the packaged app with simulated provider replies and a disposable synthetic hospital. Inspected Checked, Please confirm and Not possible at 360 and 1440 pixels. The browser suite also covers 390, 768 and 1920 pixels. All 13 web tests passed.

The permanent offline test replays one validated synthetic interpretation per original question from `tests/intent_cases.jsonl`. It alters sex, ages, individual conditions, exclusion, latest, record minimum, comparator and timing. All 312 changed answers stopped or required confirmation. Some mutations are structurally invalid. Additional tests cover crossed lab cutoffs, a wrong anchor, multilingual excerpts, privacy and one-call binding.

### Adversarial rounds

Each round used new invented text. Supported plans were checked against expected normalized definitions. For unsupported requests a stop or necessary question was required. An explicit current-use request received the local ever-prescribed choice before scoring. These rounds deliberately stress boundaries. They are separate from the 120 direct questions.

| Round | Cases | Findings |
|---|---:|---|
| 1 | 20 | Two confirmed current-use requests asked again. One request stopped at local vocabulary screening. Remove the confirmed qualifier before interpretation. |
| 2 | 20 | Wrong first-event anchor held for review. The adjacent-day request was declined. Added explicit first-event and one-day instructions and checks. |
| 3–4 | 40 | Expected outcomes. Separate offline probes exposed unassigned short numbers after broad prepositions. Restricted numeric contexts. |
| 5–6 | 40 | One translated German quotation failed despite correct intent. Recovered the unique matching source concept. Added reviewed aspirin spellings after a local vocabulary check. |
| 7–8 | 32 | Each round had nine correct plans, six stops and one clarification. No wrong ready result. The two batches also held 150 and 162 altered intents and rejected 80 invented personal-detail probes apiece before transport. |

Other issues found during development included a translated Portuguese quotation, a clipped repetition qualifier, a redundant one-day window on same-day timing and a range being treated as an unknown number. The range remains unsupported. Local screening now routes explicit unsupported constructs without sending them.

### Signed-in API measurements

The temporary harness used four concurrent requests, fresh local synthetic hospitals, a database spending ledger, gpt-6-luna and low reasoning. Timings cover draft creation and steps via the in-process HTTP API, excluding browser rendering. The CLI above is sequential. Prices use token usage and application rates. P95 is the nearest-rank percentile.

| Run | Right | Wrong ready | Median seconds | P95 seconds | Estimated USD |
|---|---:|---:|---:|---:|---:|
| First | 119/120 | 0 | 2.29 | 3.36 | 0.032915 |
| Second | 119/120 | 0 | 2.23 | 3.20 | 0.033559 |
| Third | 119/120 | 0 | 2.25 | 3.59 | 0.033714 |
| Final | 118/120 | 0 | 2.22 | 3.61 | 0.034289 |

The last two misses were unsupported responses for age at first aspirin with gout and a male age band at first metformin. Both are expressible. They were safe refusals but missed the expected answers. All 40 new questions passed on that run. It used one call per question and no clarification. Estimated cost was $0.286 per thousand at the application rates. 107 of 120 drafts completed in less than three seconds, with a maximum of 5.13 seconds. The first three runs respectively missed a Portuguese excerpt, a repetition before a quotation and age at first height measurement.

Including the first isolated 120 calls, 100 adversarial calls and 480 signed-in API calls, implementation measurements totaled 700 calls and an estimated $0.194628. Some challenges were decided locally and made no request.

## Remaining work

The median was below three seconds but the tail was not. Provider declines vary even on representable questions. A new independently authored set is needed for a generalization estimate. Unknown language can still require local rephrasing, and an identifier disguised as ordinary approved clinical wording cannot be distinguished in general. Use synthetic group questions only. No support was added for result ranges, first results after an anchor or treatment duration. No deployment.
