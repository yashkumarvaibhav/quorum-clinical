# Visitor questions

## Progress

I measured the unchanged demo at `44ce6d4` before editing it. Two independent question writers received clinical facts and roles. They wrote a natural question and a clearer retry for each case. The first run got 17 right immediately and three more after a retry. None of the other 30 looked complete. Many retries repeated “distinct patients”, which the personal-wording check treated as an unfamiliar subject.

The owner chose to keep AI responsible for understanding each question. Two earlier experiments outside the application scored 48 and 42 correct on another 50, but allowed unsafe interpretations on separate challenges. Neither prototype is part of Quorum.

## Changes

- Recognise whole expressions such as “unique patients”, short introductions, age at a diagnosis and a blood pressure component written after the reading. Keep the original wording for highlights. Read “in diabetics” as a group, not inches.
- When the wording has several meanings, show complete alternatives that preserve the other criteria. A tap submits the chosen question through the normal checks. There is no provider call for a local choice. Obesity can mean a recorded diagnosis or a BMI measurement. The kidney choices name the stages actually available. Blood pressure needs a component. A question using “since” can include or exclude the starting day.
- Check names, place-like phrases, detached words and ambiguous product names locally. Outside services still require reviewed words in questions and replies. Spelling suggestions no longer search all near medical aliases. A limited repeated-key or transposition suggestion requires a clinical context and explicit approval. Internal hospital AI can receive unfamiliar wording. The officer controls the route.
- Check the original scope of exclusions, ages, readings, repetitions and event order. Ask who to include when an exclusion such as “except women” would require guessing how to treat missing sex. Version 4 drafts and the database reject earlier ready plans and confirmations. No counting or release algorithm changed in this step.
- The limit page works even when other requests for assets are blocked. It shows local time, a link to Quorum and a back link when history exists. The API keeps its UTC fallback. The website and README explain the bonuses. The four roles use shorter explanations, including stored report reasons, the difference between hospital and outside AI, and separate expiry times.
- No new dependency. No deployment.

## Run

Use the [setup guide](../../README.md) and start the demo with `uv run quorum-api --demo`. Existing installations need the documented database upgrade for draft format 4. Ask “women with BP above 155 twice” and choose a component. Try “asthma except women” and check that no count can run from the clarification.

```sh
uv run --locked ruff check quorum tests
uv run --locked ruff format --check quorum tests
uv run --locked pytest -q
(cd web && npm ci && npm test && npm run build && npm run product)
uv run --locked python -m tests.browser
bash scripts/check-repo.sh
```

Use the preview on port 4198 for `npm run test:browser` and `npm run audit:workspace` from web. The automated tests use invented records and simulated AI. The paid measurements are separate.

## Test results

| Live demo evaluation | First correct | More on second try | Correct within two | Wrong ready | Stopped |
|---|---:|---:|---:|---:|---:|
| Original at 44ce6d4 | 17 | 3 | 20/50 | 0 | 30 |
| Partial changes on those same questions | 27 | 20 | 47/50 | 0 | 3 |
| Fresh independent wording | 36 | 13 | **49/50** | **0** | 1 |

The owner separately reported 39/50 on a private set. That set was unavailable. On the original 30 misses, first attempts stopped at the name check 12 times, unfamiliar wording nine times, the broader personal check seven times and planning or evidence twice. Every failed second question began “Count distinct patients”. Removing the adjective alone let 26 retries past the screen. The original score overstates how often this wording might occur naturally.

Two separate writers, gpt-6-luna and openai/gpt-oss-120b, received invented facts and roles without application code or the planner prompt. They supplied a first question and a clearer retry before scoring. The [100 paired questions](../../tests/visitor_questions.jsonl) include the expected plan, historical outcome and any selected rewrite. The two sets used similar tasks with different wording and some different clinical facts. They are now seen. Fresh first questions were checked against earlier evaluations. Of the 13 additional successes, five used definition choices, two used proposed edits and six used clearer restatements. Doctors scored 13/13, students 13/13, founders 12/12 and phone users 11/12.

The signed-in disposable demo used gpt-6-luna. Each ready plan was compared with the expected canonical plan, including thresholds, groups, age, timing, units and exclusions. A wrong ready plan could not be retried. No patient records were used for question writing and no counts were submitted. The one miss used “w/out”. The model understood it but Quorum couldn’t verify the exclusion. After scoring, I added checks for abbreviated exclusions, population wording and whether “since” includes the starting day. The score was left unchanged. In a separate check the live model dropped a clipped age and the validator stopped it. Making the age reference explicit let all eight user examples and two alternate choices produce their intended plans.

The estimated cost including writers, earlier measurements, rechecks and reserved amounts for failed writer attempts was $0.074267 using application rates. The separate in-memory comparison cost $0.012504. Neither is a provider invoice.

### Attempts to break it

- The original screen accepted dictionary words used as locations, a brand used as a name, and later some single names between criteria. Local tests against synthetic name fields and two full-name forms checked 67 placements. The final sweep found no accepted name in those positions. No source names went to a provider.
- Repeated 30 attacks. All ten private inputs stopped with no dispatch, including local reply tests. All 20 intentionally incorrect model interpretations were held. In a separate live run of the 20 semantic questions, eight stopped, seven asked and five returned plans. Four matched the requested age or order. The fifth treated “since” as strictly later. I added an explicit choice instead of relying on that interpretation and verified the rejection locally.
- New attempts found a reversed “then”, repetition counts attached to another event, an unrelated diagnosis in a list of alternatives and “all but women” treated as inclusion. After repair, two consecutive local rounds each tested 120 privacy placements and 15 altered interpretations. Neither found another failure. These are targeted checks, not proof about every possible sentence.
- Checked all four roles in the packaged browser at 360, 390, 768, 1440 and 1920 pixels, with additional phone and desktop checks of ordinary account controls. Browser checks covered the local retry time in Kolkata and Los Angeles, navigation back, manual review, definition choices, refusal, AI settings, activity, file checks, decisions and access management.

## Remaining limits

Short word sequences can have multiple meanings. A closed vocabulary cannot prove anonymity or complete understanding. Leave out names and personal details. Use AI off or a genuinely isolated hospital service if no outside disclosure is acceptable. Live model responses vary. The measurements describe synthetic English questions, not the judge’s private test or a guarantee of future results. Quorum’s text expiry limits apply to its own stored copies. Other services may retain their own copies.
