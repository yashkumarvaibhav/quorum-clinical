# Data step · 27 December 2026

## Progress

For the current rules see [alternate-folder verification](portability.md). The rest of this report records the initial build.

Implemented the private operator CLI, local and external database paths, rules, independent checks, synthetic generator and CI workflow. No service, dashboard, user roles or correction approvals are part of this step.

## Running it

From the repository root run `uv run quorum --data /path/to/folder`. See [README](../../README.md) for operator configuration and isolated unshifted runs. Run `uv run pytest -q` for the synthetic suite. The supplied files are never required by the tests.

## Publication and lineage

The CSV reader checks headers and validates dates before projecting rows to PostgreSQL temporary staging with COPY. Staging never receives names, addresses, source identifiers, verbatim descriptions or arbitrary text. Only typed numbers, fixed vocabulary, generated identifiers, rule labels and dates pass through. Every row gets a hospital, file, one-based logical record position excluding the header, disposition, rule and reason. Wrong-width rows are exceptions. Unreadable CSV structure, unexpected headers and a complete absence of usable parents abort the load.

The private records table doubles as the current ledger. Only kept rows feed the answer. An exclusive transaction advisory lock serializes publishers. Replacement, identity additions, constraints and final verification commit together. A failed replacement rolls back. Prior successful snapshots and their ledgers are not archived. The identity map persists. Reloading an unchanged input with the same key and hospital preserves identifiers. A missing local key can cause a fresh file to be created, but the stored hospital key check prevents silent relinking.

The answer uses the earliest kept metformin day and minimum pre-shift exposure age, which is monotone for a single patient. It compares against the last high test day and accepts a diagnosis at any time. One grouped scan avoids repeated full-table scans on newly loaded data. An independent CSV reader builds an eligible set with a separate date parser, birthday comparison and product check. The only supported metformin product at present is RxNorm 860975. Clinical codes and thresholds are domain rules. Cohort counts and source patient identifiers are never lookup constants.

An anonymous temporary file holds the sanitized projection during a run. A second pass checks positions, patient links and retained measurements against the source. The loader then reads back every column from PostgreSQL in file and position order and compares it with the projection before commit. These checks detect value swaps even when totals and the research answer stay the same. They cannot certify the clinical validity of a measurement or detect an error already present in the original source without additional evidence.

## Rules and limits

- A random patient UUID links to a keyed SHA-256 HMAC of hospital, purpose and source key. The database never receives the secret. Separate purposes derive a stable nonzero offset of up to 365 days either way and a panel token covering the patient, encounter and timestamp. Events store completed years at the original start. A February 29 birthday reaches its anniversary on March 1 in a non-leap year. Published dates retain day precision.
- Exact source repeats are detected before stripping fields. Conflicting parent records invalidate the key. Missing stops stay unknown. Missing, invalid, reversed, pre-birth and post-death start dates are set aside as applicable. A later valid prescription can become the first usable exposure if the true first record is unusable. Counts describe the validated data.
- The checked-in clinical vocabularies are finite. New codes, text observations, unmatched products, brand-only proposals and unsupported units are set aside. The medication label check is a consistency guard, not full terminology resolution. Twenty-four-hour formulations and combination products retain a product code plus generic ingredient names. Doses, cost and payer fields are outside the clinical projection.
- Enzyme activity aliases are limited to three codes. Unindexed eGFR labels, fractional discrete counts, the flagged platelet width series and creatinine at or above 10 mg/dL await review. The latter threshold is a conservative source-specific review flag, not a diagnostic cutoff. Unknown unit strings never enter PostgreSQL.
- High-scale protein and g/L globulin retain their original numeric values and units in the exception ledger. The private protein_evidence view pairs unambiguous trios and calculates both absolute gaps. No candidate correction is applied. Albumin stays usable when chronology permits. If the same panel also fails chronology, retain the paired measurements for review and hold the whole panel.
- This is a trusted, synthetic-only loader. Hospital keys and composite constraints support future isolation. The operator has cross-site privileges. End-user authorization, differential privacy and protection against differencing are future work. Shifted dates, stable links, clinical values and source positions remain sensitive. Anyone with both the original CSVs and the private ledger can correlate positions. Keep both restricted.

## Dependencies

Psycopg provides PostgreSQL transactions and streaming COPY. Pixeltable-pgserver supplies local PostgreSQL without Docker. Hatchling installs the CLI and package resources. Pytest and Ruff are development-only dependencies for reproducible synthetic tests, linting and formatting.

## Verification

The two operator runs used the supplied synthetic folder in isolated PostgreSQL homes. Both the independent file calculation and the PostgreSQL calculation returned **66** with shifting on and off. This manual acceptance check is separate from automated testing.

| Input | Kept | Removed | Set aside | Total |
|---|---:|---:|---:|---:|
| patients.csv | 3,539 | 0 | 0 | 3,539 |
| conditions.csv | 35,874 | 0 | 0 | 35,874 |
| medications.csv | 369,568 | 0 | 1,642 | 371,210 |
| observations.csv | 1,319,756 | 1,249 | 159,404 | 1,480,409 |
| All files | 1,728,737 | 1,249 | 161,046 | 1,891,032 |

The first full query repeatedly scanned records. I cancelled it and used one grouped pass. The initial successful runs also revealed that a chronology rejection hid one three-measurement panel from review. The revised rule records both reasons for its two suspect measurements. It keeps the original values and excludes all three from research.

The nine synthetic tests passed locally, as did both generated-folder CLI modes, Ruff checks, formatting, the lockfile sync and the repository scan. The suite includes a failure after deleting the old rows, independent-count disagreement, value swaps on either side of staging, changed HMAC key, a leap-day boundary, hospital separation, external connection routing, identifier canaries, suppression and a panel after death. A wheel build included the SQL schema and JSON vocabularies. GitHub accepted pushes but Actions reported an account billing or spending-limit block before jobs started. No hosted test success is claimed.

Both full replays preserved all 3,539 fingerprint-to-UUID mappings within their respective databases. The concurrent full replays took approximately 167 seconds shifted and 170 seconds unshifted on this machine, including validation and readback. These are end-to-end runs under contention, not raw import benchmarks. The isolated unshifted cluster was removed after verification.

On this local key, recomputing age from the shifted dates would change 7,569 event ages across 623 people, including 7,426 kept events. This count depends on offsets and scope. It is separate from the earlier user trial. The private evidence view yielded 12,773 panels, with median absolute gaps of 65.28 and 0.67 g/dL. All 25,546 suspect results remain aside.

A manual case-insensitive exact-field scan of the shifted sites, identities, records and protein evidence found zero matches to nonempty patient IDs, first, last and maiden names, SSNs, driver and passport identifiers, street addresses or coordinates. The reconstructed operator report also had zero exact token matches. This checks the specified fields, not arbitrary substrings or every number. Clinical codes, measurements and aggregate counts intentionally remain. Synthetic canaries separately cover payer and encounter identifiers and failure output.
