# Language coverage and review

## Progress

Before editing the repository, evaluated fb21304 on 220 independently worded synthetic questions. The 150 correct plans and 20 appropriate clarifications gave 170/220 (77.27%). Another 48 stopped locally, one requested unnecessary confirmation and one declined a supported question. None was wrong and ready. English scored 166/170, other languages 4/50. The baseline had 216 distinct strings. A second set of 217 unique questions was frozen separately with exact overlaps removed.

## Changes

- The server expands reviewed phrases, plurals, abbreviations, age decades and multilingual equivalents before checking the approved vocabulary. A character map ties evidence back to the original question. A term such as “in their fifties” can supply both completed-age bounds. Unknown text is never approved by a fuzzy match. Both questions and replies are checked locally before any provider request.
- Word positions let the interface identify unfamiliar wording locally. The researcher can accept a suggested spelling in one click. The final independent test exposed an irrelevant medicine suggestion for ordinary prose. A subsequent local change requires a unique clinical concept within one spelling edit. That change was tested offline and did not change the recorded score.
- A new screened answer permits one new model call. No automatic retry of the original interpretation is permitted. A current-prescription choice or unit can still be resolved locally. A blocked reply preserves the pending draft and revision.
- A disputed interpretation can be confirmed only when a complete candidate passes the factual checks, including catalog, quantity, unit and plan validation. The page shows the source words and executable filter summary. Confirmation sends the draft revision and an explicit flag, with no client-selected filters. The server consumes the saved proposal without calling a provider. A confirmed draft remains separate from a checked draft in the interface. A count still requires Run. Missing evidence, unsupported operations and incomplete candidates cannot be approved this way.
- Repetition evidence can precede the quoted concept. The checker distinguishes a count abbreviation from negation, handles neither/nor groups and does not split “or less” out of a time window. Number words must end at word boundaries.
- No new dependency, database migration or change to count and release rules. The existing draft claim and revision lock governs confirmation.

## Run

Use a synthetic local installation. Keep keys in the server environment. Restart the API to load the new planner and packaged interface.

```sh
uv run --locked ruff check quorum tests scripts/planner*.py
uv run --locked ruff format --check quorum tests scripts/planner*.py
uv run --locked pytest -q
(cd web && npm test && npm run product)
uv run --locked python -m tests.browser
uv run --locked --env-file .env quorum-api --demo
```

The permanent tests include screen and wording checks, actual database claim and confirmation behavior, one-call-per-answer checks, and the original mutation suite. The independent measurements used temporary local scripts and isolated synthetic sites, separate from the repository's 120 regression cases.

## Test results

### Independent wording

I sampled clinical specifications and expected plans before requesting natural questions from models with no access to the planner prompt, examples, source code or word list. The writers received a language, writing style and the intended facts. These are synthetic paraphrases of known operations. They do not represent questions collected from human researchers. Some writers changed the meaning of their assigned facts. No post-hoc corrections were applied to the scores.

The signed-in evaluation compared the returned plan to the expected plan after normalizing defaults, decimals and group ordering. For vague thresholds and explicit current use it required the specific corresponding server question. Unknown-word blocks, unsupported responses, mismatched plans and other confirmation requests all counted as misses. The measurement stopped at the first outcome. Follow-up completion was tested separately. No count was submitted by the evaluation. Each new set excluded exact duplicate strings from earlier sets.

| Version and set | Correct plan | Appropriate question | Local block | Other stop | Other confirmation | Plan mismatch | Passed |
|---|---:|---:|---:|---:|---:|---:|---:|
| Original baseline | 150 | 20 | 48 | 1 | 1 | 0 | 170/220 |
| Development replay | 194 | 22 | 0 | 4 | 0 | 0 | 216/220 |
| First cross-model set | 140 | 12 | 54 | 8 | 0 | 3 | 152/217 |
| Second cross-model set | 157 | 16 | 36 | 5 | 3 | 0 | 173/217 |
| Final unseen set | 165 | 15 | 29 | 4 | 3 | 0 | 180/216 |

The baseline writer was an isolated gpt-6-luna session. The first cross-model set was written by openai/gpt-oss-120b (110), muse-ember-1.1 (97) and gpt-6-luna (10). Two mismatches involved an added negation and one omitted “latest” in the wording. The second set was written by muse-ember-1.1 (187) and openai/gpt-oss-120b (30). The final set used muse-ember-1.1 (108), openai/gpt-oss-120b (98) and gpt-6-luna (10). Across sets there were 866 distinct questions. All planner calls used gpt-6-luna with low reasoning.

The final set was frozen before the last challenge rounds. Its local JSON file had SHA-256 `bd820f46a6fc595173c132c8393761683632e391b3e0486dbc53e60290a09ba3`. The score was **83.33%**, below the 95% goal. Excluding the planner's own model family gave 172/206. No plan differed from the expected definition among the 165 ready drafts. Language scores were English 149/166, Spanish 8/10, French 8/10, German 4/10, Brazilian Portuguese 10/10 and Latin-script Hindi 1/10. Each non-English group is small and was written in a single batch.

The final 216 questions required 173 provider calls. The API harness used five concurrent drafts, including creation and step time, excluding rendering. Median and nearest-rank P95 for drafts making a call were 2.065 and 3.151 seconds. Of all 216 first outcomes, 202 completed in under three seconds. The final set cost an estimated $0.049224. All question writing, evaluations and challenge calls together cost an estimated $0.297010 at application rates. These are usage-based estimates, not invoices.

### Safety and browser review

In an initial 22-case challenge, explicit age decades without a reference event stopped without a useful age question. Added a targeted clarification. The following two 14-case rounds each produced seven correct direct plans, two expected clarifications and five holds. They covered negated alternatives, repeated diagnoses, sex, age, current medication, competing lab values, treatment overlap, minimum delay, missing units and unsupported operations. A hold means no plan could run. One frequency request was blocked locally before interpretation. The final independent questions were opened only after those two rounds.

A local probe used ten invented given names, ten invented surnames, four spelling or case variants and ten question or reply contexts. None of the 4,000 payload attempts passed. These probes were repeated, not counted as additional distinct cases. No real personal data was used. The changed-answer suite remains in place.

The connected browser tests use simulated replies and a disposable local database. Inspected empty, loading, personal-detail refusal, unknown word with and without a match, unknown reply, clarification, answered, prescription confirmation, conflicting filters, confirmed, checked, converted, edited, incomplete, unsupported and service-unavailable states at 360 and 1440 pixels. Additional site checks ran at 390, 768 and 1920 pixels.

## Remaining work

The positive vocabulary boundary still blocks legitimate phrases. Informal shorthand, German inflections and Latin-script Hindi were particularly sensitive to unseen vocabulary. The final set also included a valid age bound phrased as “under age 65”, two prompts whose generated wording changed or narrowed the reference event, and repetition and quantifier phrases that the checker could not bind. Do not infer a privacy guarantee or a general accuracy estimate from these experiments. Use only synthetic group questions. The next evaluation should include independently collected human questions and verified reference meanings, with unseen authors and wording families. No deployment.
