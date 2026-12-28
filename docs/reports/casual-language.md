# Casual questions and evidence

## Progress

The last 72 synthetic questions produced **61 correct outside (84.7%)** and **66 correct with simulated hospital AI (91.7%)** within two tries. No incorrect plan reached ready on either route in this run. The outside route needed 62 to meet 85%. The simulated route needed 65 to meet 90%.

Earlier work froze separate sets before changing the code. The initial 72 had 32 correct outside and 40 in the first hospital simulation, with one wrong ready plan each. A generic instruction competed with the synthetic example in that simulation. Later fixture requests explicitly asked for the example's interpretation. The early misses included reversed Hindi event order. On another 72 the earlier two-try scores were 65 outside and 64 inside, with one wrong ready plan each. A Spanish feminine plural lost its sex filter.

The handoff also reported 209 outside and 206 inside on 301 questions in one try, with no wrong ready plans, and a hospital regression from 221 to 189 on an older 276. Those figures are historical. I did not open independent audits or repeat those evaluations.

## Changes

- The planner now checks the entire question and replies against the proposed filters. It checks age groups, sex, current use, exclusions, timing, repetitions, strict and inclusive limits, separate days and repeated descriptions of the same time window. It refuses unsupported operations such as changes in dose. A saved draft must pass version 3 checks to be consumed. Earlier confirmation screens also expire.
- A deliberately weakened answer to “How many kids have asthma?” used to count all patients with asthma. Both routes now ask for the age range and the event used to measure age. There is no all-ages shortcut. A minimum alone cannot satisfy a child cohort. With an explicit answer of under 18 at first asthma diagnosis, the test plan has maximum completed age 17 at that diagnosis.
- Hospital input bypassed the outside spelling review. Later the shared checker stopped on unfamiliar tokens, including numbers after “btw”. The hospital route now offers a local rewrite before the model call when one is available. “ppl” can become “people” and “btw” can become “between” in a two-number range. Only the exact choice replaces that line. Earlier criteria stay in place and the corrected question goes through the full checks. Unexplained wording in a proposed plan is highlighted for revision.
- Added reviewed short forms and multilingual phrases, including AFib, CHF and Plavix. Source highlights point to the original words. Typo suggestions require an unambiguous correction and the user sees the proposed text. A reply cannot be shortened to an approved prefix by dropping an unfamiliar clinical term.
- Screening checks original and normalized wording. The initial diff skipped the original grammar check and made an exception for an ambiguous abbreviation. Restored both protections. A local probe also found a single-word name could survive after “AFib with”. Tightened subject and end-of-clause checks. Tests caught false alarms for “ladies got”, “on record” and “with arthritis”. A word safe to send can still lack a matching catalog entry. A draft that ignores arthritis, ferritin, antibiotics, a beta blocker or a rescue inhaler now needs revision.
- The question page shows a short destination line with expandable model, endpoint and retention details. Times use the browser's zone. Durations show days and remaining hours. The connected browser test exercises both the hospital rewrite and the children clarification without running a count.
- No new dependencies, service configuration or deployment.

## Run

Use the local installation described in the [setup guide](../../README.md). Run the following from the repository root with the locked environment and web dependencies installed.

```sh
uv run --locked ruff check quorum tests scripts/planner*.py
uv run --locked ruff format --check quorum tests scripts/planner*.py
uv run --locked pytest -q
(cd web && npm test && npm run build && npm run product)
uv run --locked python -m tests.browser
bash scripts/check-repo.sh
```

For the standalone sample, run `npm run preview -- --port 4198` in `web` after building, then `npm run test:browser` and `npm run audit:workspace` in another terminal there. The browser tests use invented records and simulated AI. The local paid evaluation is complete. Its frozen inputs, temporary harness, receipts and scores remain in the ignored working directory. No paid calls are required for the test suite.

## Test results

### Last 72, one evaluation

| Route | First try correct | Added on second try | Correct within two | Wrong ready | Unresolved |
|---|---:|---:|---:|---:|---:|
| Outside | 54 | 7 | 61/72 | 0 | 11 |
| Simulated hospital | 59 | 7 | 66/72 | 0 | 6 |

| Requested language | Outside, out of 12 | Simulated hospital, out of 12 |
|---|---:|---:|
| English | 11 | 11 |
| Spanish | 12 | 12 |
| French | 11 | 11 |
| German | 9 | 11 |
| Brazilian Portuguese | 11 | 12 |
| Hindi in Latin letters | 7 | 9 |

The inputs were synthetic, independently worded from fixed clinical facts. The expected plans and clearer second attempts were sealed before scoring. SHA-256 for the first questions was `aae830442969701d6d5c145c8466fa6ab4aedadfc6cd552cfe1ac841bc2226db`. For the paired restatements it was `84f3d7b3ff89af4604a3a71f9134ee39529a6dc4994a3882cd7f003b096ca5a8`.

The outside route used the signed-in demo draft API with gpt-6-luna. The hospital route replayed model interpretations of the synthetic fixtures through the internal planner. These interpretations came from separate external fixture-writing requests using the same model family. There was no installed hospital model. Neither path submitted a count. The benchmark compared canonical plans, including thresholds, units, timing, exclusions and grouping. Only unresolved cases were eligible for one second attempt. A proposed correction would spend that attempt. Here all added successes came from the prewritten restatements. A wrong ready plan could not earn a retry. Unresolved cases stayed in the denominator.

The last progress line said 24. The saved file contained 25 pairs. Two more outside results were ready in the ledger. Three requests had been sent with no recorded response, two for simulated fixtures and one outside. I counted those attempts as stops, retained their full reservations and resumed only unsent work. The second pass covered 21 distinct question indices, with eligibility checked separately by route.

The interrupted portion cost an estimated $0.035909 including $0.018000 in unresolved reservations. The resumed portion added $0.037539 across 96 responses. **Total estimated evaluation cost was $0.073448** against the $0.15 cap, using the application's token rates. This excludes earlier question generation and unrelated experiments. It is not a provider invoice.

### Verification

The final local Python run passed all 520 tests in 226.50 seconds. The stale-draft integration test downgraded a saved plan to version 2, saw it expire in the API and verified that submission returned HTTP 409 without a history entry. Rebuilding the connected app reproduced the committed static files.

The privacy sweep used the supplied synthetic first, last and maiden fields and two full-name forms locally. It checked questions and replies in 20 placements. Across 305,420 row-weighted placements, zero contained the tested name in outgoing question text. A separate 27-pattern check of tokenizable names and ambiguous words included the short forms and trailing courtesy words. It found no surviving name after the fix. These were local serialization checks. No names, records or patient identifiers from the supplied data were sent for evaluation.

Reviewed phone and desktop screenshots of the question page, expanded destination, rewrites, age clarification, AI permissions, activity and receipts, connections, load history, unit review and decision log. Connected browser coverage included 360, 390, 768, 1440 and 1920 pixels. The separate sample workflows covered six widths from 360 to 1920. All 13 web unit tests, both builds, browser and motion checks, 11 accessibility snapshots, formatting, lint and installed CLI checks with and without date shifting passed.

## Remaining work and limits

The outside result fell one question short. Hindi in Latin letters and German had the most outside misses. Five of the 11 outside stops ended at the personal-wording screen and six at vocabulary review. Longer lab spellings and unfamiliar count phrases still challenge both routes. The hospital score measures the planner with simulated responses. The writers and the model supplying interpretations are related, and the study does not measure real hospital users.

The run spans the handoff. The saved portion used the earlier code. After scoring, regression tests led to narrower name checks, explicit direction checks on age bounds, recognition of hyphenated lipoprotein names and protection for unresolved clinical terms. The paid score was left unchanged. The last set is now seen. A fresh blind set and an authorized internal model would be needed for a new estimate.

The checks cover known restrictions. They cannot establish complete understanding of arbitrary language or anonymity of every possible word sequence. Review the highlighted wording before running. Keep outside AI off where external disclosure is unacceptable.
