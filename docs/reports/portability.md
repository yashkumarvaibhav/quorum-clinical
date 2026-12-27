# Alternate-folder verification · 27 December 2026

## Progress

This supersedes the finite diagnosis list, brand holds and row exclusions in [the first data report](data.md). The command remains `uv run quorum --data /path/to/folder`. Only synthetic records are supported. Run `uv run pytest -q` for the invented fixtures.

## How the old answer failed

In a generated group with 12 qualifying people, an invalid prescription end moved the answer to 11. Breaking the end of a minor's first prescription moved it to 13 because a later adult exposure became the first. The old SQL and file calculation agreed in both cases. A malformed death date, an undated diagnosis, a valid local offset timestamp, a scientific-notation measurement, a blank drug description with a known code and a new combination product also produced undercounts. An implausible 48% yielded a false inclusion. These are private fixture counts.

## What qualifies

- Retain each usable field. Null invalid stops and flag the row. Retain an undated diagnosis for code-only questions. Accept numeric diagnosis codes up to 18 digits without a folder-specific list. A diagnosis at any time qualifies. Treat code validity as structural, not proof of clinical coding accuracy.
- Use the first written metformin day before checking age, regardless of STOP. Ignore clock and offset for calendar comparisons. Pre-birth exposure cannot establish adulthood. Invalid birth dates prevent age-based inclusion, while valid linkage and other event data survive. Keep recognized source GENDER values F, M, O and U in the private patient row as sex. Missing, conflicting or unsupported values are unknown. Do not infer sex.
- Use whole ingredient words and reviewed aliases, including combination products. New numeric products retain their code. A recognized metformin label works with an unfamiliar or missing product code. An unresolved product is counted in the exception ledger and flagged for review. Generic labels list only recognized ingredients. Arbitrary drug descriptions never enter storage.
- The 16 brand-only products use the [ingredient table and linked sources](../exploration.md#generic-drug-rules). Keep the product code for formulation differences. Code-only metformin coverage includes [immediate release](https://www.dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=583dac53-65e7-4710-912a-ecd89d07ad03), [extended release](https://www.dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=4f5389d2-dbcf-4fcb-9048-05953eb1fb05) and [glyburide combinations](https://www.dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid=486fec17-ff83-3bab-e063-6394a90a5ef0). See also [MedlinePlus metformin aliases](https://www.medlineplus.gov/ency/patientinstructions/000989.htm) and [glyburide with metformin](https://www.medlineplus.gov/druginfo/meds/a699055.html). This is still a finite code-only dictionary.
- [The screening rules](../../quorum/measure.py) define broad inclusive bounds in the canonical unit for every supported numeric code. They are review heuristics for synthetic data, not clinical reference intervals. Unsupported units and numbers outside the bounds stay out of comparisons. Never guess a unit from the value. The linked protein and globulin exceptions still take precedence. Absolute filtration rates remain separate from indexed rates.
- For LOINC 4548-4, screen 2–15% inclusive and compare strictly above 5.7% without rounding. A recorded 48% is held. Explicit 48 mmol/mol becomes 6.54304% using the [NGSP master equation](https://ngsp.org/ifcc.asp). Other conversions use [CDC chemistry factors](https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2013/DataFiles/BIOPRO_H.htm) and explicit temperature, length, weight and mass-concentration rules. No universal conversion is applied across analytes.
- Report held HbA1c rows across the entire file, including orphans and unusable dates, separately from removed duplicates. These are results, not excluded people. The operator report also retains per-code held totals for recognized tests. Keep private counts and source locations away from researcher interfaces.

## Independent checks and operation

The file reader constructs a literal cohort from original dates, product evidence, diagnosis and percent values without calling the cleaner. It separately accounts for held measurements and explicit IFCC units, using the inverse threshold comparison. If those cohorts differ the CLI says so. The SQL result must match the independently adjusted patient membership as well as its size. The checks still depend on the clinical definitions and cannot prove that an unfamiliar brand is metformin without supporting evidence.

Staging uses buffered COPY, cached parsing and a digest of the complete projected snapshot. An unchanged projection skips replacement, while input verification, SQL recount and full readback still run. The digest does not replace the external identity key. The loader prints phase changes, record milestones, elapsed time and the first physical location for each recurring issue. Fatal input errors include a safe action. A quoting or encoding failure may only identify the record. Infrastructure failures have no CSV location.

## Verification

All 34 alternate-folder regression cases failed against the prior data build. The updated tests also check that a low IFCC value actually converted, that a wrong set of the right size fails and that a corrupted stored row is detected on an unchanged replay. The first IFCC boundary test originally checked the count alone, which passed even when the old loader dropped that measurement.

The supplied data yielded 66, with zero HbA1c holds and all 3,539 original surrogate mappings preserved. All 371,210 prescriptions remained usable, including 1,431 sourced brand products, 70 invalid end dates omitted and 141 flagged lifespan conflicts. The held measurement totals and 12,773 paired panels remained unchanged. No input file or private key is included.

With the same local acceptance harness, the first publication under the new snapshot digest took 115.6 seconds. An unchanged replay took 81.5 seconds including startup, identity comparisons, complete row checks and evidence counts. A small synthetic benchmark showed no consistent first-load speedup. These are individual runs under variable load.
