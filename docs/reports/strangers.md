# Questions from independent writers

## Progress

The visitor's independent check was 29/50 with no wrong ready plans. I started again from the public names of the 491 eligible catalog targets. The initial live run used the application at `cf61ab9`. The first three [file hashes](../../tests/strangers/sha256.txt) were fixed before asking a separate model for dictionary suggestions. The remaining questions were generated using the same independent protocol. The entire fourteen-set manifest was locked before implementing the new search. Held-out text stayed unread until its round. No count was executed.

## Changes

[The live scorer](../../scripts/stranger_eval.py) creates a fresh local synthetic demo, registers an evaluation session and uses the authenticated draft endpoints. The test key stays in the scorer. It compares canonical plans including sex, formulation, groups, age, timing, repetitions, operators, values and units. It tries at most one real button. It recognizes the intended catalog terms in a visible choice, never tries another plan and gives no credit for an unfinished proposal. This models a visitor able to recognize the right choice. It does not measure how often a person picks that choice.

Separate calls to openai/gpt-oss-120b and muse-ember-1.1 received public clinical labels, ingredients and formulation facts, with randomly assigned sex, cutoffs or a second criterion in some questions. The writer saw no application code, synonym list, patient records or past questions. It was asked for three different English patient-count questions per target using ordinary speech, verbs and shorthand. A fixed shuffle (seed 78493) and rotation select the questions. Each group of three variants shares facts. Later rounds can revisit a target and question structure with fresh wording. Punctuation and case alone cannot distinguish two questions. The intended facts were fixed before writing. A writer can introduce an extra restriction or omit a distinction. The strict score retains those cases.

The age choice makes the first diagnosis explicit before a call, preserving the group and comparison. Age over 60 at that event means completed age 61 or higher. A low or high lab description now accepts a directionally consistent comparison immediately attached to that measurement. The validator still checks the cited value, unit and operator. The illness verb “suffer from” accepts a reviewed diagnosis, without allowing arbitrary place names. A later event needs the earlier event as its anchor.

### Local search

A separate series of gpt-6-luna calls wrote search terms for all 491 targets. This is also the planner model. Neither question writer saw these terms. The index contains 5,865 groups of unordered tokens after filtering, stored under catalog selectors. It cannot add outbound vocabulary or provide text for prompts, buttons or executable filters. Some terms are broad, associated with several records or imperfect. For example, an irregular heartbeat does not establish atrial fibrillation. Search can offer that specific diagnosis for review. It cannot diagnose someone or silently equate the two.

Local retrieval handles changed word order, inflection, body parts, specimen wording, ingredients and formulations. It compares the weighted overlap with each set of hints or public terms. Less common words carry more weight. A matching number alone is insufficient. The best matches become complete new questions made from catalog labels, fixed templates and checked comparisons. The server screens each proposed question and checks that it resolves back to the intended selectors. It sends nothing on the search request. Only a new submission can create a draft. The previous question and search terms are absent from the planner payload. Existing replies still pass the original local checks.

Local search is limited to one or two events. The buttons propose replacements and may differ from the original wording. Review the full text, especially the specimen, drug strength, age reference and time relationship. Concurrent use cannot be inferred from two prescriptions. The interface asks whether to count prescriptions at any time instead. No extra dependency, new data source or deployment.

## Run

Use only synthetic questions. Set the approved server key privately. Each live replay incurs costs and needs a fresh local directory. It creates invented records and never uses a hospital database.

```sh
uv run --locked pytest -q tests/test_stranger_eval.py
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

Round 01 exposed verbs and ordinary context competing with medical terms. Round 02 exposed formulation and specimen descriptions split into unrelated criteria. Fixes used the failure categories. The questions and original answer keys were unchanged.

Round 04 included 91 questions from the second writer. Longer test names and abbreviations often failed. The search now considers initials and complete public lab descriptions locally. Round 05 exposed slash-separated product glosses and the distinction between a lab named “elevated” and a comparison needing a cutoff. A person can select the explicitly labelled record or specify a comparison. A numeric limit stays subject to evidence checks.

Rounds 06 and 07 used the same planner. The second set broke the streak, so testing continued. Questions with a threshold in parentheses, first-degree injuries and a time reference written as “post-first” exposed gaps. The corrections preserve the quoted number and order. A request for a positive test cannot be silently reduced to the presence of a test.

The separate live regression for depression, knee arthritis and iron saturation passed 3/3 (two direct, one age choice). It does not contribute to the fresh scores.

In a separate check of twelve illustrative questions, 11 passed. The model asked for age on the named childhood attention disorder. After separating age words in catalog names from demographic restrictions, the combined example check passed 15/15 (two direct and thirteen with a choice). “Later” used a stroke as a reference, and the unqualified fever example selected degrees Celsius explicitly. These examples are development checks.

### Key discrepancies

* 01, question 7 specified men. The key omitted sex. The plan retained the restriction.
* 02, question 21 requested rocuronium. The key specified the injection. The plan selected the ingredient.
* 02, question 57 asked who ever had a myocardial infarction. The key specified the separate history code. The plan selected the diagnosis. The codes are not interchangeable.
* 03, question 47 said blood creatinine. The plan selected whole blood while the key required serum or plasma. This ambiguity should have prompted a choice. Related blood tests now offer specimen choices.
* 03, question 70 repeated an auto-injector ingredient in parentheses. The model added the ingredient as a redundant separate criterion. Only an exact ingredient gloss from the formulation dictionary is now absorbed into a single cited span. Partial and different ingredients stay separate.

The local checks covered the 491 original catalog probes, search terms, adversarial names, timing, altered cutoffs, stage choices, parenthetical ingredients and the locked question hashes (62 tests). A separate API test verified that a search does not dispatch and the original phrase is absent from the approved replacement.

## Coverage and limits

The first seven sets together cover all 491 targets at least once. The supplied folder determines this coverage denominator only. The application never looks up a person's name or reads raw descriptions to expand its vocabulary. Another folder can use the same catalog and the manual code path. A novel term still needs review. No search result says anything about whether a patient exists.

These are synthetic model-written questions. A writer sometimes asked about a partner, a child age group, overlapping medication use, a different specimen or a numeric BMI instead of a diagnosis. Some of those cannot be answered as written. No question was removed to reconcile the score. A strict plan match also cannot prove the key matched the writer's English.

## Remaining work

Measure fresh rounds after addressing recognition, age and cutoffs. A private visitor's question set and an independent model's set sample different populations.
