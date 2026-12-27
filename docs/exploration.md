# Quorum · exploring the synthetic clinical data

**66 distinct patients** meet the brief. Counting the first day gives 70. Asking the same strict question at two nearby thresholds exposes a group of one. Those are the two cases I would demonstrate first.

This is a baseline for the supplied folder, never a constant for the application. Source: MITRE Coherent Data Set, CC BY 4.0, four synthetic CSVs supplied for Dumroo Problem 3. I read the brief first, profiled all columns as strings in a temporary DuckDB store, then independently streamed the CSVs with Python using drug text and the last high test date. Both methods gave 66 strict and 70 inclusive. No data was added to the project. All counts below are before cleanup unless stated. The small counts here are internal quality checks, unsuitable for a researcher response.

## Reconstructing the answer

1. Find SNOMED 44054006 (Diabetes) anywhere in conditions. There are 382 rows for 382 people. Ignore STOP and do not require a prescription reason.
2. Take each person's minimum medication START calendar day across all metformin products. The only match here is RxNorm 860975, extended-release metformin hydrochloride 500 mg, with 28,065 prescriptions for 215 people. All 215 have the diagnosis. For 137 it precedes first use and for 78 it falls on that day.
3. Compare that first day to the 18th birthday, using completed calendar years. All 215 qualify. Filtering prescriptions to adults before taking the minimum could wrongly include someone who started as a minor in a new folder.
4. Require at least one numeric LOINC 4548-4 result in % strictly above 5.7 on a strictly later written day. There are 31,234 such tests before applying the threshold or time condition, covering 1,786 people, range 2.3–9.6%. Of the 215, nine have no later test, 140 have later tests but none above threshold, and **66** have at least one. There are 658 qualifying test rows. Count the people once.

| Change just this rule | People | Explanation |
|---|---:|---|
| Brief | 66 | Any later high test |
| Allow the same day | 70 | 17 high on day zero, 13 also high later. Three of the four additions have no later test |
| Compare full timestamps strictly | 66 | All 17 day-zero tests coincide exactly with first START here. A later hour that day would break this shortcut |
| Ignore test timing entirely | 70 | Same total as inclusive by coincidence |
| Allow exactly 5.7% on later days | 68 | Two more people peak at the boundary |
| Use only the first later result by timestamp | 48 | Misses 18 whose later history qualifies |
| Require diagnosis strictly before first use | 44 | Excludes 22 qualifying same-day diagnoses |
| Require diagnosis by first use, or omit the age check | 66 | Neither change matters here. Keep the brief's rules |
| Remove exact duplicate tests | 66 | One HbA1c copy disappears, all 658 qualifying rows remain |

## What is in the folder

Dates are literal calendar days. Validate the entire source field before taking its date. Do not convert through the host time zone. All populated dates parsed. Ranges below refer to birth or event start days.

| File and grain | Rows | People | Date fields and range | Empty fields with counts |
|---|---:|---:|---|---|
| patients.csv · demographics, identifiers, geography and costs, 25 columns | 3,539 | 3,539 | BIRTHDATE and DEATHDATE YYYY-MM-DD, births 1911-09-06 to 2003-07-15 | DEATHDATE 2,000, DRIVERS 55, PASSPORT 104, PREFIX 60, SUFFIX 3,477, MAIDEN 2,424, MARITAL 292, ZIP 1,660 |
| conditions.csv · diagnosis episodes, 6 columns, 152 codes | 35,874 | 3,535 | START and STOP YYYY-MM-DD, 1912-01-22 to 2021-07-21 | STOP 22,007 |
| medications.csv · prescriptions, payer, costs and reasons, 13 columns, 161 codes | 371,210 | 3,447 | START and STOP YYYY-MM-DDTHH:MM:SSZ, 1912-01-23 to 2021-07-22 | STOP 11,819, REASONCODE and REASONDESCRIPTION missing together 83,270 |
| observations.csv · measurements and text, 8 columns, 155 codes | 1,480,409 | 3,539 | DATE YYYY-MM-DDTHH:MM:SSZ, 1911-12-24 to 2021-07-24 | ENCOUNTER 69,531, UNITS 51,831 |

No other empty fields or whitespace-only cells. Keep missing optional values as unknown. An absent STOP cannot prove ongoing treatment. Never impute a diagnosis from a prescription. Missing birth or event dates should block dependent calculations and generate a reason.

**Joins.** Every child PATIENT matches exactly one patients.Id. Zero blank keys, duplicate parent keys or orphans. Four people lack conditions and 92 lack medications. No populated ENCOUNTER spans multiple patients across files. There is no encounter master. Use patient-level existence checks, since requiring a shared encounter would incorrectly tie later tests to the prescription visit. A many-to-many join also multiplies rows.

**Repeats.** Comparing every original field, only observations repeat. There are 1,249 pairs, each with one excess copy, leaving 1,479,160 observations. Seven codes each contribute 177 copies (20565-8, 2339-0, 49765-1, 2069-3, 6299-2, 2947-0, 6298-4), plus 8 creatinine (38483-4), one HbA1c and one pain score (72514-3). Keep the first and record each removed source position. Deduplicate before truncating timestamps or dropping private columns.

- Patient + encounter + full timestamp + code gives 8,035 repeated observation groups with 9,327 excess rows. In 6,786 groups the values differ. Preserve them. Even HbA1c repeats on 19 patient-days.
- The analogous START key repeats in zero condition groups and 3,166 prescription pairs, including 95 metformin pairs. All pairs differ in total cost, 3,100 also differ in STOP. Preserve them. Separately, 1,709 medication rows have different start and stop times on one day.

**Chronology.** No events start before birth. No death precedes birth. Conditions have no reversed intervals or post-death starts. Medications have 70 reversed intervals (up to six days) and a separate 141 starts one day after death. One of those is metformin, never the first. Quarantine reversed intervals, flag post-death events for review and preserve written dates. Of 2,081 observations after death, 1,502 record cause of death, 525 are DALY/QALY/QOLS and none are HbA1c. Administrative recording can lag. Do not discard a person's entire history.

**Observation types.** All 1,372,101 numeric rows (117 codes) parse and have units. The 108,308 text rows (38 codes) account for every blank unit. Another 1,539 cause-of-death rows use the literal string `null` as unit. Treat it as missing. The rest use {nominal} (54,892) or ratio (46). Keep text out of numeric comparisons and free text out of responses. All absent encounters are DALY, QALY and QOLS, 23,177 each. Those plus 29303009 (2,144) and 417181009 (5) lack the usual hyphenated LOINC form. Preserve code systems separately.

## Generic drug rules

Map all 161 product codes to reviewed ingredient lists. Preserve strengths, salt, release, route and pack composition separately. Match any ingredient for exposure and count a prescription once. Unknown codes and conflicting names need review, especially on a different folder. The 164 distinct descriptions collapse to 161 on case folding. Counts overlap across rules.

| Rule | Affected prescriptions |
|---|---|
| Unify case variants within a code | Paclitaxel 583214 (5,011 + 148), medroxyprogesterone acetate 1000126 (55 + 160), acetaminophen + oxycodone 1049221 (316 + 344). Together 6,034 |
| Separate leading quantities | 22,751 start with a numeric mL volume, 28,180 with hours including all metformin, 12,171 with actuation counts. Separately handle NDA-prefixed albuterol 7,359 and epinephrine 84, nicotine 24hr 133 and abuse-deterrent oxycodone 305 |
| Normalize whitespace and spelling | Double spaces 42,326 including human insulin 42,284, heparin 10, nitrofurantoin 15 and modified cyclosporine 17. Review amiodarone “hydrocholoride” 64 |
| Separate bracketed brands | Humulin 42,284 (isophane + regular human insulin), Epogen 21,331 (epoetin alfa), Enovid 78 (mestranol + norethynodrel), Humalog 73 (insulin lispro), Tegretol 62 (carbamazepine). Total 63,828. Pulmozyme separately gives dornase alfa in parentheses once |
| Preserve combinations | 50,464 contain a spaced slash, plus 36 unspaced acetaminophen/hydrocodone. The other 51,701 slash-containing labels include concentrations and dose ratios. A slash alone cannot identify ingredients |

**Brand-only lookup candidates.** These 1,431 rows include 1,177 day packs. The following references explain the proposed names. No external clinical records or lookup datasets were imported. Confirm the product codes before adopting a dictionary and retain phase-specific pack details.

| Labels and row counts | Proposed generic ingredients |
|---|---|
| Camila 154, Errin 120, Jolivette 203 | [Norethindrone](https://www.medlineplus.gov/druginfo/meds/a602008.html) |
| Kyleena 30, Liletta 26, Mirena 109 | [Levonorgestrel](https://medlineplus.gov/druginfo/meds/a613047.html) |
| Levora 128, Seasonique 123 | [Levonorgestrel + ethinyl estradiol](https://www.drugs.com/pregnancy/ethinyl-estradiol-levonorgestrel.html), keep schedules separate |
| Ortho Tri-Cyclen 26, TriNessa 122 | [Norgestimate + ethinyl estradiol](https://www.drugs.com/cons/trinessa.html) |
| Estrostep Fe 7 | [Norethindrone acetate + ethinyl estradiol](https://www.drugs.com/pro/estrostep-fe.html), track ferrous fumarate tablets separately |
| Natazia 137 | [Estradiol valerate + dienogest](https://www.drugs.com/natazia.html) |
| Norinyl 1+50 27 | [Norethindrone + mestranol](https://www.drugs.com/imprints/watson-265-9481.html) |
| NuvaRing 77 | [Etonogestrel + ethinyl estradiol](https://www.medlineplus.gov/druginfo/meds/a604032.html) |
| Yaz 130 | [Drospirenone + ethinyl estradiol](https://www.drugs.com/pro/yaz.html) |
| Verzenio 12 | [Abemaciclib](https://www.medlineplus.gov/druginfo/meds/a617049.html) |

## Units and suspect values

Five numeric codes have multiple unit strings. Use a per-code allowlist and retain the original unit in restricted provenance. Admit only one approved scale per code to the query store. Hold uncertain results out of comparisons and report coverage. No HbA1c conversion is needed.

| Code | Observed groups | Proposed handling |
|---|---|---|
| 1742-6 ALT | 14,574 U/L, 10 [iU]/L | Map the 10 enzyme activity labels to U/L at factor 1 after source convention review |
| 1920-8 AST | 14,574 U/L, 10 [iU]/L | Same for 10 |
| 6768-6 alkaline phosphatase | 14,574 U/L, 10 [iU]/L | Same for 10. Limit this alias to these three tests |
| 33914-3 estimated filtration rate | 17,164 mL/min/{1.73_m2}, 14,640 mL/min | The shorter label's description explicitly says per 1.73 square metres. Verify that omission before relabelling 14,640 unchanged. Absolute and indexed rates are different quantities |
| 10834-0 globulin | 10 g/dL at 2.4–4.0, 12,773 g/L at 2.0–3.5 | Target g/dL. A literal conversion of the latter gives 0.20–0.35. Hold those 12,773 pending the paired check below |

**The strongest anomaly hides behind a single unit.** Total protein 2885-2 has 14,584 rows labelled g/dL. Of these, 1,811 are 6.0–8.5 and 12,773 are 60.0–80.0. Every high-scale result has exactly one matching g/L globulin and g/dL albumin (1751-7) at the same patient, encounter and timestamp. No ambiguous matches.

[Total protein comprises albumin and globulin](https://www.medlineplus.gov/ency/article/003483.htm). Taking the labels literally, the median absolute gap between protein and the sum of its components is **65.28 g/dL**. Dividing the high protein values by ten and treating the paired globulin numbers as already in g/dL reduces that gap to **0.67 g/dL**. This supports a label swap across **25,546 measurements**. It does not prove individual corrections. Quarantine both sets until confirmed. If approved, scope the correction to this source and panel pattern, version it, and preserve the original values. Never apply a global magnitude shortcut.

**Other review flags.** Fractional counts occur in 187/204 visit-history results (46240-8), 14/15 macrometastatic node counts (85343-2) and 11/11 micrometastatic counts (85344-0). Never silently round them. Platelet distribution width (32207-3) spans 150.0–519.9 fL over 9,684 rows. Creatinine (38483-4) reaches 89.2 mg/dL, with 455 of 43,577 at least 10. Check specimen and generator semantics before declaring unit errors. All 4,733 urine specific gravity results are 1.0 and all 1,801 troponins are zero. These may reflect limited precision. Extreme or constant values alone do not establish an incorrect unit.

## What two allowed answers reveal

Use the same adult, diagnosis, first-drug and later-day filters on one snapshot. Change only the strict HbA1c threshold.

| Question | Distinct people |
|---|---:|
| Any later result above 5.7%? | 66 |
| Any later result above 5.8%? | 65 |

The second set is contained in the first, so subtraction reveals exactly **one** person whose maximum later result is in (5.7, 5.8], here 5.8 at source precision. Both answers pass the minimum of 10. The difference alone gives no name. Someone who already knows who the sole extra member is can infer a lab fact. Comparing arbitrary unrelated counts one apart would not establish this.

For the brief, suppress every count from zero through nine with the same response and no exact totals, previews, charts, exports, debug details or alternate endpoints that undo suppression. Apply the check to distinct people after all filters, including each subgroup. Do not expose the exploration funnel or small quality counters to researchers. The brief asks for a written approach to combined queries. A live guarantee against differencing would require more.

## Build choices for the 24-hour challenge

My pick is **PostgreSQL bulk loading, a narrow exact-count interface and a structured question builder**. Keep Python/FastAPI and React/TypeScript. Quorum fits the minimum-group rule. Explain its limits alongside the result. Correctness and privacy together carry 50 of 100 points, so prove one end-to-end answer and failure cases before spending time on four dashboards.

### Loading

| Option | Benefit | Cost or failure mode |
|---|---|---|
| **Python CSV reader, PostgreSQL COPY into restricted text staging, then set-based checks** | One database for validation, publication and queries. A configurable folder and one launcher can work locally or against a supplied database | More setup. A malformed CSV can abort a bulk load. Validate record shapes first and fail the snapshot if record boundaries are uncertain |
| DuckDB alone with a versioned read-only snapshot | Simplest local analytics and fast reloads in your test | Need to design isolation, concurrent publishing and access control around the service. Less attractive for independently managed hospital users |
| DuckDB preparation, PostgreSQL serving | Useful if repeated profiling or conversion becomes the bottleneck | Two engines, an extra transfer and two places for date, null and numeric semantics to diverge |

Your 5 s versus 10 s measurement is a useful local signal. I did not reproduce that benchmark. Compare complete validated loads and concurrent queries before making a scaling claim. Try [pixeltable-pgserver](https://pypi.org/project/pixeltable-pgserver/) as a local launcher, test a clean install and restart on the judging OS early, and support an existing PostgreSQL connection. Do not make the embedded launcher the hospital deployment plan.

Accept the folder as an argument. Assign a batch, file and logical record number before transformation. Validate parents first, then child keys, dates, values, units and products. Separate corrections and warnings from mutually exclusive final outcomes. Reconcile input = accepted + duplicate copies removed + quarantined for every file. Record each excluded position, rule version and reason privately without copying raw content into logs. Publish a validated snapshot atomically. A failed reload leaves the prior snapshot live. Replaying a folder must not double counts.

### Privacy

All options need the same foundation. Replace source identifiers with stable, opaque random surrogates from a restricted mapping keyed by hospital, identifier type and source ID. Reuse the patient mapping across files and reloads. Drop names, addresses, government numbers, geography, payer detail and unused text before publication. Remap encounter and other retained keys separately. Treat linkage as reversible pseudonymization. A person attending two hospitals can be counted twice without an approved cross-site linkage policy. State that scope explicitly.

Enforce hospital and role on the server and in PostgreSQL. Give the API only approved aggregate operations, no unrestricted table reads. Test isolation using a non-owner role without bypass privileges under [PostgreSQL row security](https://www.postgresql.org/docs/16/ddl-rowsecurity.html). Researchers request counts, data managers inspect load quality, privacy officers review releases and admins manage access. Share a shell with role-specific permissions. Avoid an admin shortcut to patient details.

| Option | Tradeoff |
|---|---|
| **Approved count templates, minimum 10 and reviewed filter combinations** | Delivers exact answers. Restrict public thresholds and breakdowns to reviewed releases, suppress complementary cells when subtraction would recover a small count. The floor alone fails the example above |
| Add shared release history | Inside the trusted service compare candidate membership with previous releases across users and overlapping snapshots. Block or review small nonempty differences in either direction, including subsets formed by prior releases. Serialize check and release. Pairwise checks miss multi-query attacks and refusals can leak information |
| Budgeted differential privacy | Better suited to repeated flexible analysis with bounded per-person contributions, coordinated budgets and reviewed noise. Noisy answers conflict with the exact benchmark. Keep exact releases separately controlled and account for their disclosure. See the [Census disclosure avoidance handbook](https://www2.census.gov/adrm/FSRDC/Resources/FSRDC-Disclosure-Avoidance-Methods-Handbook.pdf) |

For the demo, document the attack and keep the threshold fixed for the published benchmark. Require review for new overlapping releases. Rate limits and audit trails help detect abuse but cannot prevent subtraction. Defer optional date shifting. A common day offset preserves within-person order but can change birthday comparisons around leap years. Compute age eligibility before shifting and test invariance.

### Questions

| Option | Tradeoff |
|---|---|
| Fixed research templates | Fastest reliable benchmark, weak for the surprise live question |
| **Typed plan with a visual editor** | Let users choose diagnosis timing, first ingredient exposure, age at exposure, lab, unit, comparator and temporal relation. A little more UI work buys a visible definition that can be edited live |
| Optional LLM translating language into the same plan | Convenient phrasing, but it can pick the wrong drug, date anchor or inequality even when every number comes from SQL. Requires ambiguity handling and a working offline fallback |

I would show the interpreted question before execution, including “strictly later calendar day” and “above 5.7%”. Validate codes, units, operator combinations, scope and complexity on the server. Compile only approved operations to parameterized queries. Reject unsupported plans. The model sees the vocabulary and question only, never records, database credentials or results. Render the approved database count directly with the definition and snapshot version. The model cannot invent a displayed count, but a wrong plan can still produce a convincing wrong answer.

**First demo and test plan, still unbuilt.** Show the answer and editable definition, then inject a wrong HbA1c unit, an impossible date and an orphan patient reference into separate synthetic fixtures. Expect three distinct quarantine reasons and an unchanged baseline. Verify nine distinct people with many repeated tests are suppressed and ten are allowed. Add same-day later-hour, exactly 5.7, first use before age 18 followed by adult use, diagnosis after treatment, cross-hospital denial and repeat-load checks. A useful original feature would be a private panel-consistency report that detects the protein discrepancy even when the unit never varies.
