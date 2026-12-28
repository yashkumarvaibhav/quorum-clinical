# Questions from independent writers

## Progress

The visitor's independent check was 29/50 with no wrong ready plans. I started again from the public names of the 491 eligible catalog targets. The initial live run used the application at `cf61ab9`. The first three [file hashes](../../tests/strangers/sha256.txt) were fixed before asking a separate model for dictionary suggestions. Held-out text stays unread until its round. No count was executed.

## Changes

[The live scorer](../../scripts/stranger_eval.py) creates a fresh local synthetic demo, registers an evaluation session and uses the authenticated draft endpoints. The test key stays in the scorer. It compares canonical plans including sex, formulation, groups, age, timing, repetitions, operators, values and units. It tries at most one real button. It recognizes the intended catalog terms in a visible choice, never tries another plan and gives no credit for an unfinished proposal. This models a visitor able to recognize the right choice. It does not measure how often a person picks that choice.

Separate calls to openai/gpt-oss-120b and muse-ember-1.1 received public clinical labels, ingredients and formulation facts, with randomly assigned sex, cutoffs or a second criterion in some questions. The writer saw no application code, synonym list, patient records or past questions. It was asked for three different English patient-count questions per target using ordinary speech, verbs and shorthand. A fixed shuffle and rotation select the questions. Punctuation and case alone cannot distinguish two questions. The intended facts were fixed before writing. A writer can introduce an extra restriction or omit a distinction. The strict score retains those cases.

The age choice makes the first diagnosis explicit before a call, preserving the group and comparison. Age over 60 at that event means completed age 61 or higher. A low or high lab description now accepts a directionally consistent comparison immediately attached to that measurement. The validator still checks the cited value, unit and operator. The illness verb “suffer from” accepts a reviewed diagnosis, without allowing arbitrary place names. A later event needs the earlier event as its anchor.

## Run

Use only synthetic questions. Set the approved server key privately. Each live replay incurs costs and needs a fresh local directory. It creates invented records and never uses a hospital database.

```sh
uv run --locked pytest -q tests/test_stranger_eval.py
QUORUM_HOME="$PWD/.quorum/replay00" uv run --locked python -m scripts.stranger_eval --live --ceiling-micros 90000 tests/strangers/set00.jsonl .quorum/replay00.jsonl
```

## Results

| Round | Direct | One tap | Correct | Stopped | Wrong ready |
|---|---:|---:|---:|---:|---:|
| 00, unchanged planner | 43 | 3 | 46/100 | 54 | 0 |

The separate live regression for depression, knee arthritis and iron saturation passed 3/3 (two direct, one age choice). It does not contribute to the fresh scores.

## Remaining work

Measure fresh rounds after addressing recognition, age and cutoffs. A private visitor's question set and an independent model's set sample different populations.
