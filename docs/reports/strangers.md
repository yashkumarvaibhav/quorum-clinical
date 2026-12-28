# Questions from independent writers

## Progress

**The goal of at least 95 correct answers out of 100 in two consecutive rounds was not reached.** Rounds 11–14 scored 93, 92, 97 and 92. None returned a wrong finished plan. The saved observations also include round 15, which scored 82 with one wrong finished plan. These measurements predate the ACL fix. No further rounds or model calls were made during the handoff.

In a separate test of the handoff version, the visitor reported 89/100 correct on their own questions, no wrong finished plan, no names sent out and a successful upgrade of an older database. These results come from the visitor. The private questions were not replayed.

The visitor's earlier independent check was 29/50 with no wrong ready plans. I started again from the public names of the 491 eligible catalog targets. The initial live run used the application at `cf61ab9`. The first three [file hashes](../../tests/strangers/sha256.txt) were fixed before asking a separate model for dictionary suggestions. The remaining questions were generated using the same independent protocol. The original fourteen-set manifest was locked before implementing the new search. After round 11, I locked additional sets before making the next changes. The manifest includes hashes for sets 16 and 17. The released questions and observations cover sets 00–15 only. These used a new shuffle (seed 120281) and new combinations of criteria. I asked muse-ember-1.1 for one fresh question per target and to check that its wording preserved the facts. The writer had no access to failures or to the search dictionary. Held-out text stayed unread until its round. No count was executed.

## Changes

[The live scorer](../../scripts/stranger_eval.py) creates a fresh local synthetic demo, registers an evaluation session and uses the authenticated draft endpoints. The test key stays in the scorer. It compares canonical plans including sex, formulation, groups, age, timing, repetitions, operators, values and units. It tries at most one real button. It recognizes the intended catalog terms in a visible choice, never tries another plan and gives no credit for an unfinished proposal. This models a visitor able to recognize the right choice. It does not measure how often a person picks that choice.

Separate calls to openai/gpt-oss-120b and muse-ember-1.1 received public clinical labels, ingredients and formulation facts, with randomly assigned sex, cutoffs or a second criterion in some questions. The writer saw no application code, synonym list, patient records or past questions. It was asked for three different English patient-count questions per target using ordinary speech, verbs and shorthand. A fixed shuffle (seed 78493) and rotation select the questions. Each group of three variants shares facts. Later rounds can revisit a target and question structure with fresh wording. Punctuation and case alone cannot distinguish two questions. The intended facts were fixed before writing. A writer can introduce an extra restriction or omit a distinction. The strict score retains those cases.

The age choice makes the first diagnosis explicit before a call, preserving the group and comparison. Age over 60 at that event means completed age 61 or higher. A low or high lab description now accepts a directionally consistent comparison immediately attached to that measurement. The validator still checks the cited value, unit and operator. The illness verb “suffer from” accepts a reviewed diagnosis, without allowing arbitrary place names. A later event needs the earlier event as its anchor.

### Local search

A separate series of gpt-6-luna calls wrote search terms for all 491 targets. This is also the planner model. Neither question writer saw these terms. The index contains 5,865 groups of unordered tokens after filtering, stored under catalog selectors. It cannot add outbound vocabulary or provide text for prompts, buttons or executable filters. Some terms are broad, associated with several records or imperfect. For example, an irregular heartbeat does not establish atrial fibrillation. Search can offer that specific diagnosis for review. It cannot diagnose someone or silently equate the two.

Local retrieval handles changed word order, inflection, body parts, specimen wording, ingredients and formulations. It compares the weighted overlap with each set of hints or public terms. Less common words carry more weight. A matching number alone is insufficient. The best matches become complete new questions made from catalog labels, fixed templates and checked comparisons. The server screens each proposed question and checks that it resolves back to the intended selectors. It sends nothing on the search request. Only a new submission can create a draft. The previous question and search terms are absent from the planner payload. Clarification replies still pass the original local checks.

With the outside route selected, the server can recognize a complete positive count template for one or two distinct catalog entries locally. A typed copy goes through the same checks. The planner verifies the full wording and evidence before returning a draft for review. Extra qualifiers such as “after first aspirin” prevent this shortcut.

The ACL failure was in the code. The renderer converted “ACL injury” to “acl injury”, and a case-sensitive comparison rejected the exact replacement. It fell through to the mocked service, which had no reply queued. The planner now compares the full predicate ignoring capitalization. The original regression passed after that change. The strengthened test also verifies the displayed replacement, the highlighted words, the female filter and the complete question sent to the mock for a separate, qualified request. Neither the original search nor the exact replacement dispatches a request.

Local search is limited to one or two events. The buttons propose replacements and may differ from the original wording. Review the full text, especially the specimen, drug strength, age reference and time relationship. Concurrent use cannot be inferred from two prescriptions. The interface asks whether to count prescriptions at any time instead. No extra dependency, new data source or deployment.

### Draft compatibility

An altered interpretation quoted a second filter from inside a product name. The validator now requires the full question to support each separate selector. An ingredient can still be requested separately. Schema 14 uses draft format 6. Reload the local installation with the usual launcher. For an external database use the upgrade steps in the README. Older approvals expire, even when submitted with the previous plan. The count, release and import algorithms did not change.

## Run

The following checks run without a model key. The optional catalog coverage command needs the supplied folder.

```sh
uv run --locked pytest -q
uv run --locked python -m scripts.catalog_coverage --data /path/to/folder --verbose
uv run --locked ruff check quorum tests scripts/stranger_eval.py
uv run --locked ruff format --check quorum tests scripts/stranger_eval.py
(cd web && npm test && npm run product)
uv run --locked python -m tests.browser
bash scripts/check-repo.sh
```

The following command is for a separate live replay only. It requires an approved server key, incurs costs and creates an invented hospital in a fresh local directory. It was not run during the handoff.

```sh
QUORUM_HOME="$PWD/.quorum/replay00" uv run --locked python -m scripts.stranger_eval --live --ceiling-micros 90000 tests/strangers/set00.jsonl .quorum/replay00.jsonl
```

The [observations](../../tests/strangers/observed.jsonl) record each selected button, resulting plan or stop reason in question order. The offline tests verify the question hashes, unique questions, writer, plan keys and outcomes. They do not contact a model. A live replay of released questions is a regression check.

## Results

| Round | Direct | One tap | Correct | Stopped | Ready but different from key |
|---|---:|---:|---:|---:|---:|
| 00, unchanged planner | 43 | 3 | 46/100 | 54 | 0 |
| 01, first local search | 37 | 43 | 80/100 | 19 | 1 |
| 02, context and units | 41 | 48 | 89/100 | 9 | 2 |
| 03, formulations and time references | 41 | 47 | 88/100 | 10 | 2 |
| 04, parenthetical ingredients and specimen choices | 39 | 46 | 85/100 | 15 | 0 |
| 05, lab descriptions and combined choices | 37 | 52 | 89/100 | 11 | 0 |
| 06, lab qualifiers and formulation checks | 42 | 54 | 96/100 | 4 | 0 |
| 07, unchanged from 06 | 41 | 52 | 93/100 | 7 | 0 |
| 08, comparison and event wording | 43 | 52 | 95/100 | 5 | 0 |
| 09, unchanged from 08 | 39 | 49 | 88/100 | 10 | 2 |
| 10, leading time clauses and rates | 40 | 44 | 84/100 | 15 | 1 |
| 11, clinical conjunctions | 39 | 54 | 93/100 | 7 | 0 |
| 12, units, specimen names and personal subjects | 49 | 43 | 92/100 | 8 | 0 |
| 13, additional lab and reference wording | 44 | 53 | 97/100 | 3 | 0 |
| 14 | 45 | 47 | 92/100 | 8 | 0 |
| 15 | 37 | 45 | 82/100 | 17 | 1 |

Round 01 exposed verbs and ordinary context competing with medical terms. Round 02 exposed formulation and specimen descriptions split into unrelated criteria. Fixes used the failure categories. The questions and original answer keys were unchanged.

Round 04 included 91 questions from the second writer. Longer test names and abbreviations often failed. The search now considers initials and complete public lab descriptions locally. Round 05 exposed slash-separated product glosses and the distinction between a lab named “elevated” and a comparison needing a cutoff. A person can select the explicitly labelled record or specify a comparison. A numeric limit stays subject to evidence checks.

Rounds 06 and 07 used the same planner. The second set broke the streak, so testing continued. Questions with a threshold in parentheses, first-degree injuries and a time reference written as “post-first” exposed gaps. The corrections preserve the quoted number and order. A request for a positive test cannot be silently reduced to the presence of a test.

Round 08 reached the target, but 09 did not. Clinical words in an otherwise complete name can be control words in a question. The validator now checks exclusions outside the entire named event. A leading time clause can also introduce the reference event. Round 10 included unsupported requests such as a positive test with no value definition and current smoking based on a status record. Those remain stops. The next change handled conjunctions and qualifying words within named diagnoses and observations.

Round 11 included the lab unit in parentheses and an unfamiliar spelling of a medicine. Exact bracketed units can help identify a record, while an unfamiliar spelling still cannot be sent. A separate placement test found that the local matcher suggested normal pregnancy for a sentence with “Normal” as a subject. The original did not reach dispatch. Checking the person's role before even proposing a search result closed this path. Round 12 included an abbreviation immediately followed by its expansion, which the interpreter sometimes counted twice. Exact expansions now preserve the whole span for the reviewed method.

The separate live regression for depression, knee arthritis and iron saturation passed 3/3 (two direct, one age choice). It does not contribute to the fresh scores.

In a separate check of twelve illustrative questions, 11 passed. The model asked for age on the named childhood attention disorder. After separating age words in catalog names from demographic restrictions, the combined example check passed 15/15 (two direct and thirteen with a choice). “Later” used a stroke as a reference, and the unqualified fever example selected degrees Celsius explicitly. These examples are development checks.

### Key discrepancies

* 01, question 7 specified men. The key omitted sex. The plan retained the restriction.
* 02, question 21 requested rocuronium. The key specified the injection. The plan selected the ingredient.
* 02, question 57 asked who ever had a myocardial infarction. The key specified the separate history code. The plan selected the diagnosis. The codes are not interchangeable.
* 03, question 47 said blood creatinine. The plan selected whole blood while the key required serum or plasma. This ambiguity should have prompted a choice. Related blood tests now offer specimen choices.
* 03, question 70 repeated an auto-injector ingredient in parentheses. The model added the ingredient as a redundant separate criterion. Only an exact ingredient gloss from the formulation dictionary is now absorbed into a single cited span. Partial and different ingredients stay separate.
* 09, question 91 explicitly specified women and question 94 explicitly specified BMI of at least 30. The keys omitted the sex filter and used a diagnosis in place of the measurement, respectively. The returned plans followed the questions.
* 10, question 96 specified women while its key omitted sex. The returned plan kept it.
* 15, question 60 asked for sacubitril valsartan tablets. The plan required separate ingredient records. That can include people who never received the combination tablet. The stored result remains a wrong finished plan.

The offline catalog replay matched 133/133 diagnoses, 100/100 ingredients, 115/115 formulations and 143/143 observations using the supplied files. A separate privacy test placed 20 synthetic names or ambiguous words in 16 sentence patterns as both first questions and replies. All 640 attempts were blocked before dispatch. The test also rejects local suggestions containing those inserted names. A separate API test verified that a search does not dispatch and the original phrase is absent from the approved replacement.

### Handoff verification

The original ACL regression reproduced the missing plan and passed unchanged after the case comparison fix. All 13 web unit tests passed. The production build left the packaged assets unchanged. The local CLI checks passed with date shifting on and off. The reviewer launch check verified readiness and a signed-in count of 12 on invented records. The 50 local HTTPS questions passed in both orders. Ruff, formatting and repository checks passed.

[CI for the handoff commit](https://github.com/yashkumarvaibhav/quorum-clinical/actions/runs/52296222218) passed all 719 Python tests on Linux, including the strengthened ACL test. Connected browser checks passed on Linux, macOS and Windows. The standalone browser, accessibility and connected browser checks also passed locally. After the complete Linux run passed, two duplicate local pytest groups were stopped. The third finished with 250 passes.

The local HTTPS burst returned 200 for all 60 page requests on each attempt. The first two took 4.635 and 1.548 seconds, exceeding the 1.4-second limit. After the duplicate tests stopped, the same check passed in 1.119 seconds and the rest of the burst suite passed. The 360-pixel mobile page also missed its timing limit on the first local run and passed on retry. CI passed the burst, all three public browser widths, update, rollback and restart checks. Local history survived update, rollback and restart. These tests use isolated fixtures and do not measure the live website.

## Coverage and limits

The first seven sets together cover all 491 targets at least once. The supplied folder determines this coverage denominator only. The application never looks up a person's name or reads raw descriptions to expand its vocabulary. Another folder can use the same catalog and the manual code path. A novel term still needs review. No search result says anything about whether a patient exists.

These are synthetic model-written questions. A writer sometimes asked about a partner, a child age group, overlapping medication use, a different specimen or a numeric BMI instead of a diagnosis. Some of those cannot be answered as written. No question was removed to reconcile the score. A strict plan match also cannot prove the key matched the writer's English.

## Remaining work

The two-round target remains unmet. The product and ingredient distinction in round 15 illustrates why the full plan needs review. The stored scores describe the versions tested at the time. They do not establish the accuracy of the final code or predict performance on private questions.
