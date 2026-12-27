# Draft, check and repair

## Progress

See the [live follow-up](planner-live.md) for the current reasoning setting, review hints, evaluation allowance and measured results. This report describes the original draft implementation.

Replaced the planning tools and independent English parser in the researcher and reviewer flows. The 30-question command still uses the real draft API. Local checks used simulated provider responses and invented records. No new dependencies.

## Changes

### Two-minute walkthrough

1. Ask a group question. The server checks it for personal details. One model call returns a draft with plain clinical names. Every event, age and sex filter quotes the words that support it. A filter can cite both the question and a later reply.
2. The server looks up reviewed names, fills units and validates the count plan. For example, “under 40” becomes an inclusive maximum age of 39. Selecting the age filter highlights “under 40”. The model cannot query records.
3. A failed check sends a specific reason and a bounded copy of the attempt. An unknown or ambiguous term gets nearby names. After two repairs the form shows the checked parts with an incomplete warning. Missing definitions go to the person. The server supplies the question and clickable options, so generated text cannot suggest a medical limit.
4. Review or edit. Only **Run count** starts independent counts and the existing privacy decision. A reviewed draft can be consumed once.

### Implementation

- [Planner](../../quorum/planner.py) requests JSON, handles ask and decline, and keeps service failures separate from plan errors. The order is OpenAI, Muse, Groq, then the form. Missing keys are skipped. The six-step, three-clarification and 20-second active limits still apply across providers. OpenAI and Groq get up to seven seconds each and Muse up to 13, subject to time left. The two-repair cap applies across the draft. Service failures, spending or time limits can end planning earlier.
- [Evidence](../../quorum/evidence.py) checks exact excerpts against the locally normalized text. Source offsets, reviewed labels and typed filters are separate. A supplied conflicting unit fails. Suggestions never silently resolve a fuzzy match. Checks cover explicit names, sex, age, lab values, comparisons, repetition, negation, alternatives and relative timing. The day-window convention uses seven days per week, 30 per month and 365 per year. Check these approximations in the form.
- [Drafts](../../quorum/drafts.sql) preserve partial filters on fallback without marking a failed draft ready. The same owner, hospital, demo session, revision, evaluation restrictions and consumption transaction apply. A screened question and its replies may remain on an unused draft. Existing ready drafts without excerpts remain editable. Edits are local until Run.
- [Clarifications](../../web/src/Planning.tsx) use the ordinary screened reply endpoint. [Review](../../web/src/Builder.tsx) uses native buttons, highlighted text and a screen reader announcement. Editing a rule drops its link. The displayed question remains the source even after an edit.

## Run

On an existing local synthetic installation, refresh the database functions as the operator. Start the app with server keys set in the environment. Omit `--demo` for ordinary sign-in.

```sh
uv run --locked quorum-api --provision
uv run --locked quorum-api --demo
```

To evaluate with your own configured keys, run this single command on a loaded local installation. It provisions the local functions itself.

```sh
uv run --locked python -m scripts.planner_eval --live
```

This can incur provider charges. Optional flags include `--provider openai`, `--provider muse`, `--provider groq` and `--hospital UUID`. The 30 starts per UTC day for evaluation are separate from reviewer starts. All calls share the same daily and total spend limits. No evaluation draft can run a count. [Cases and scoring](../../scripts/planner_eval.py) are unchanged.

## Test results

- All 30 scripted cases passed with simulated completions. The 27 plan questions, three of which needed replies, used 30 simulated requests. Three local privacy checks used none. The decision and release ledgers were unchanged. This tests integration with known drafts. It cannot measure model accuracy.
- Negative cases cover partial or invented quotes, misplaced or dropped numbers, altered units and operators, unwanted filters, unknown names, unsupported requests and unsafe suggestions. API tests cover metering, session boundaries, reload, simultaneous claims and single-use Run for complete and incomplete drafts.
- Connected browser checks cover 360, 390, 768, 1440 and 1920 pixel widths. A touch-enabled 360 pixel viewport exercises a one-tap clarification, source highlights, edits and partial recovery. Keyboard checks include Enter and Space. The web unit suite has 13 passing tests.

```sh
uv run --locked ruff check quorum tests scripts/planner_eval.py
uv run --locked ruff format --check quorum tests scripts/planner_eval.py
uv run --locked pytest -q
(cd web && npm test && npm run product)
uv run --locked python -m tests.browser
```

## Remaining work

Measure live provider accuracy, latency and failures separately. The [54-question comparison](../decisions.md#why-the-planner-drafts-first) predates this implementation. Quoted text proves what was written. It cannot guarantee semantic equivalence. A repeated phrase may highlight its first occurrence. An unfamiliar synonym can prompt a repair and an unrecognized criterion can still disappear. Check grouping, timing and units before Run. Local screening cannot certify free text anonymous. Use synthetic group questions only.
