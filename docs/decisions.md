# Quorum data decisions · 27 December 2026

Decision record at the start of the data step. **Measured and agreed, not built at this checkpoint.** Later implementation and verification belong in [the data report](reports/data.md).

- Load four files from a configurable folder into PostgreSQL staging. Validate and reconcile every input record before atomically replacing one hospital's current data. Keep the previous snapshot on any failure. Start a local server by default and support an operator-supplied DATABASE_URL.
- Use random patient surrogates. Persist only a hospital-scoped keyed HMAC fingerprint of each source ID alongside the surrogate in the private identity map. Keep the key outside PostgreSQL. Preserve that key and map together across reloads. Losing either breaks linkage. Never retain the source crosswalk.
- Shift dates from day one. Compute completed years from original calendar days for each event before moving any dates. The user's trial saw 50 ages change after naive shifting around leap years. Check the cohort both ways. Stable shifts preserve intervals and still permit linkage, so the result remains sensitive.
- Keep every row hospital-scoped, including lineage, exceptions and identities. Cross-hospital identity matching is outside scope.
- Set aside uncertain data. Keep the original numeric measurements, units and paired panel evidence for later data-manager review. In 12,773 panels the median absolute protein discrepancy fell from 65.28 to 0.67 g/dL under a candidate scale correction. That is evidence, not approval.
- Independently recount from the files and check values by row position. The supplied baseline is 66 under strict later-day semantics. Use only invented fixtures in tests and CI. No API or UI in this step.
