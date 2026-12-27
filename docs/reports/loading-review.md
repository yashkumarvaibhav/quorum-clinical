# Loading review

## Progress

Reproducing precision, code whitespace, scale screening and unfamiliar product and test cases with invented records. The earlier portability report describes the previous rules.

## Changes

Seven invented regression cases failed on the previous build. A shared lexical rule now accepts signed ASCII decimal numbers up to 128 characters with an optional one- or two-digit exponent. This bounds fixed-point expansion. Longer tokens, non-finite values, underscores and malformed numbers get a private exception instead of aborting the folder. Percent values stay exact. Conversions use 256 significant digits, including room for the IFCC offset. The file check still evaluates its own inverse IFCC predicate and original-day membership.

Strip surrounding whitespace on clinical codes after exact duplicate detection, warn operators and use the trimmed code in source checks too. Never trim or conflate source patient keys. Preserve unfamiliar numeric products and structurally valid new test codes (one to eight digits, a hyphen and a check digit) for occurrence searches. No check-digit verification or inferred ingredients, units or values. Preserve the exception disposition and omit unconstrained labels.

Reviewed all numeric codes against the canonical unit table. These are broad synthetic screening decisions, with no universal clinical cutoff. The HbA1c screen is now 2–25% inclusive, including converted measurements. This admits high results while retaining the earlier hold on a suspected wrong-scale 48%. A [published extreme result](https://researchonline.jcu.edu.au/77924/) illustrates that even this screen can hold a real extreme. Do not infer a different unit from a large number.

Removed the special creatinine exclusion at 10 and expanded both creatinine screens to 100 mg/dL. [Reported high values](https://pmc.ncbi.nlm.nih.gov/articles/PMC8531789/) motivate review of the old threshold. Also widened glucose, urea nitrogen, phosphate, potassium, sodium, temperature and BMI screens. Retained other scale checks including platelet width, unexplained protein pairs, physically bounded proportions and discrete counts. See [the per-code rules](../../quorum/measure.py). This is a mechanical coverage review and selected corrections. It does not validate every interval clinically.

## Run and verification

Run `uv run pytest -q` on invented records and `uv run quorum --data /path/to/folder` locally for a private recount. The 54 tests passed, including exact threshold neighbors, exponent limits, code padding, unfamiliar tests and both units for high HbA1c.

## Remaining work

Have a data manager review scale flags for a new source. More product and test mappings need reviewed evidence. The API report covers use of partial evidence.
