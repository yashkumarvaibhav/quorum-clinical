# Asking about the full catalog

## Progress

Started from `8c551c1`. Grouping the supplied files by code and distinct patient gave 133 diagnoses, 115 prescription products and 143 observations at ten or more people. Splitting reviewed combination medicines and deduplicating patients per ingredient gave 100 ingredients. The visitor evaluation depended heavily on a much smaller group of diagnoses.

## Changes

Recognize two complete introductions and keep the group question intact. Accept “whose” after “patient” and “dx” after a diagnosis. The AI still reads the clinical question. No change to the count engine or dependencies.

## Run and checks

Run `uv run --locked pytest -q tests/test_everyday.py` for introduction, measurement and privacy examples. All 170 targeted checks across everyday, visitor, phrases and casual tests passed.

## Remaining work

Full catalog measurements, independent wording and adversarial checks are in progress.
