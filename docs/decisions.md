# Quorum data decisions · 27 December 2026

Decision record at the start of the data step. **Measured and agreed, not built at this checkpoint.** Later implementation and verification belong in [the data report](reports/data.md).

- Load four files from a configurable folder into PostgreSQL staging. Validate and reconcile every input record before atomically replacing one hospital's current data. Keep the previous snapshot on any failure. Start a local server by default and support an operator-supplied DATABASE_URL.
- Use random patient surrogates. Persist only a hospital-scoped keyed HMAC fingerprint of each source ID alongside the surrogate in the private identity map. Keep the key outside PostgreSQL. Preserve that key and map together across reloads. Losing either breaks linkage. Never retain the source crosswalk.
- Shift dates from day one. Compute completed years from original calendar days for each event before moving any dates. The user's trial saw 50 ages change after naive shifting around leap years. Check the cohort both ways. Stable shifts preserve intervals and still permit linkage, so the result remains sensitive.
- Keep every row hospital-scoped, including lineage, exceptions and identities. Cross-hospital identity matching is outside scope.
- Set aside uncertain data. Keep the original numeric measurements, units and paired panel evidence for later data-manager review. In 12,773 panels the median absolute protein discrepancy fell from 65.28 to 0.67 g/dL under a candidate scale correction. That is evidence, not approval.
- Independently recount from the files and check values by row position. The supplied baseline is 66 under strict later-day semantics. Use only invented fixtures in tests and CI. No API or UI in this step.

## Research releases across loads

A hospital keeps the membership of every distinct released group across snapshot replacements. A researcher can retain an old answer. Clearing history on reload would let them subtract a new answer and learn about a small change. Compare stable hospital-specific surrogate sets. Count each person in exactly one set once (symmetric difference). A swap can matter even when totals match. Zero change is repeatable, one through nine changes are refused, and ten or more changes pass this particular comparison. Always require ten members in the candidate.

Evaluate the brief in the publication transaction on every load, including unchanged replays. Seed a permitted release even before the first API request. A close replacement still commits the data. Store the exact decision privately, refuse the researcher and show the count only in the operator report marked as unreleased. Below ten, hide the number in both. Refusals do not create releases. Separate hospitals have independent histories. Preserve the key, linkage and release ledger together. Reassigned or changed source identifiers break the membership assumption.

In addition, test each candidate with every pair of distinct known or released memberships, using all three placements of the minus sign in A + B − C. Sum the signed contributions by patient. Refuse when one through nine people remain with nonzero contributions, even if positive and negative changes cancel in the total. A 12-person group and a second 12-person group with a union of 23 reveal one shared member. Longer combinations, outside knowledge and refusal patterns can still disclose facts. Stable membership history is sensitive and grows over time. Keep it restricted. A future retention policy must account for answers already seen.

## Known populations

Before deciding even the brief, preserve the distinct linked patients, each recorded sex group (including missing), each source's linked population and the published diabetes, metformin and HbA1c occurrence groups. Derive memberships from this hospital on each load. These are conservative assumptions about background knowledge. They cannot authorize a release. Compare against every relevant saved set even on an exact repeat, since a later publication can add a nearby group. No new answer can retract figures already published, including exploratory threshold variants. These checks cover pairwise differences and the signed three-group comparisons above. They provide no general privacy guarantee.

## Reviewing protein units

A normal data manager can approve or reverse the v1 interpretation for a verified synthetic projection. Use only unambiguous, eligible triplets with the two flagged readings and usable albumin. The proposed median discrepancy must improve. Keep the input ledger immutable, preserve the original pair and units, and timestamp every change with the manager account. A verified identical replay keeps the review. A replacement starts on hold even if an older projection once matched it. Reject outdated reviews.

Questions and publication share a lock with reviews. The two evaluation paths must still agree on people. Retain the review revision privately with the decision. Keep the same hospital release and background sets through approval, reversal and replacement. Old releases cannot be recalled. All the release checks above still apply. The role picker does not authorize a review or account change.

## Why the planner drafts first

On 54 new hard questions with the same model, the project owner measured **15/54 and 19/54** correct with the previous planner. The draft, check and repair sketch scored **49/54 and 51/54**. An independent adviser reached the same design without seeing the sketch. These are the owner's comparison runs. The rebuilt application has a separate [30-question evaluation](../scripts/planner_eval.py).

The old planner had to search for terms before returning a plan. A second parser tried to interpret the whole question again and sent clear requests back for revision. Now the model translates the question once, using plain names and the researcher's own words for each filter. The server resolves reviewed names, fills canonical units, checks the typed plan and looks for missing or invented details. A failed check gives the model a specific correction and, for a failed lookup, similar catalog names. Two repairs are the limit. Ambiguity goes to the researcher. If checks still fail, the form marks the plan incomplete and keeps whatever filters could be checked.

An exact quotation can still support the wrong interpretation. For example, the right two medicines can appear in the wrong time order. The researcher can select a filter to inspect its source words and edit the plan. Only **Run count** initiates the two counts and the release checks. See the [implementation report](reports/planner-draft.md).

## Who can send a research question

Normal hospitals start off. Server credentials provide capacity. A separate officer decision selects the active registered connection. Only the local demo has a preapproved external route. The administrator registers services and the server operator supplies the internal base and keys. Changing a connection cannot inherit its previous approval. No fallback or automatic provider retry is allowed.

Use the full question inside a trusted hospital connection. The server must validate evidence and require a separate count action on either route. External planning keeps the positive vocabulary check and offers explicit rewrites. A name and a permitted ordinary word can share spelling. The screen cannot certify anonymity. A hospital requiring zero question-dependent external traffic must choose no AI or an isolated hospital service. Symbolic requests remain deferred.

Receipt contents and draft text expire independently. Expiration cannot erase another system's copy or withdraw a released answer. Keep the cost records, protected release memberships, identity continuity and canonical decisions separate from the short-lived text. See [AI controls](reports/ai-control.md).
