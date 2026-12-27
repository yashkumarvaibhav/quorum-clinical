# Research pages

## Progress

Checked the brief against the plan and the independent counting paths. Reproduced the ingredient and diagnosis ranking errors. Traced the missing home page to the separate preview entry point. The officer log already records a private reference to the group that caused a refusal.

## Changes

The packaged site opens on the home page in both modes. The existing invented sample generator checks the 41 slider positions against the same list of published sample groups at build time. The two sample counts use SQLite and a separate pass over the invented histories. The disagreement button simulates a changed recount. The packaged controls use those precomputed outcomes, including refusals. They send no questions to the hospital and need no Node process. The separate design preview still runs the sample calculations on demand.

Search puts the general medicine and reviewed diagnosis before individual products and complications. Exact product codes remain selectable. The first medicine sets the first prescription date. Its options allow any date, exclusion or alternatives. I initially had to switch to any date before excluding a medicine and selected the wrong row after it moved. The exclusion is now a direct choice and stays visible when options close. History pages receive reviewed names with their questions, so reopening the browser preserves names and units.

The two counts come from the searchable events and a separate computation over the stored records. The server verifies identical patient membership before returning either number. On an allowed answer, the page identifies requested tests with results set aside across the loaded files and gives the relevant quality notes. It shows no exception counts or patient-level details. A refusal includes neither count, coverage nor comparison in the researcher response.

The officer's database function resolves the most recent earlier visible answer for the exact group that triggered a refusal, independently of pagination. It checks hospital, mode, time order and outcome. The API masks unlisted codes in both questions. Previously known populations get a description when saved. Older groups with no description and inaccessible comparisons keep a general explanation. There is no refused total, patient list, difference or internal reference in the officer response.

## Run

Follow [the startup and manual question steps](../../README.md#reviewer-demo). Reload once after upgrading to install the database functions. Keep the existing private home and key. No new dependencies.

## Checks

- Loaded and replayed the supplied synthetic files in an isolated private home. The signed-in brief returned 66 twice on the answer page. The 5.8% edit was withheld. The officer could see the earlier 5.7% question. The separate home sample also withheld 5.8%, with no question request.
- From a blank plan in Chrome I entered type 2 diabetes, metformin and HbA1c with the keyboard, set the age, comparison and timing and ran the count. One timed automated run took 5.36 seconds from the signed-in question page to the answer. This checks the path with known inputs. First-time user speed remains unmeasured.
- Other blank plans returned 149 for type 2 diabetes without a recorded insulin prescription, 1,128 for asthma or hypertension, and 14 for at least two systolic blood pressure readings above 120 mmHg on or before the first metformin day. Separate CSV passes agreed. A latest HbA1c question limited to a later day within 365 days was withheld. No refused count was displayed.
- The invented small folder exited successfully with the private verified answer before the reason and file details. The below-ten tests kept the total hidden.
- All 97 Python tests, Ruff checks, 13 web tests and the packaged Chrome suite passed locally. Verified normal invitations, access denial and blocking, and ran the researcher and officer checks at 360, 390, 768, 1440 and 1920 pixels on both invented and supplied data. A separate sweep checked horizontal bounds of headings and controls at 28 widths from 360 to 1920 across seven screens. Mobile Lighthouse accessibility snapshots scored 100 on home, ask, builder, answer, history and officer log.
- Reproduce with `uv run --locked pytest -q`, then `npm ci && npm test && npm run product` in web/, then `uv run --locked python -m tests.browser` at the root.

## Remaining work

The keyboard path still passes several remove and options controls. Ctrl+Enter or Command+Enter runs the form from the criteria. On a phone the longer plans require scrolling. The first medicine's default can surprise someone asking about undated prescriptions. A first-time usability session would help assess those choices. The manager and admin screens remain labelled simulations. The privacy policy still protects pairwise comparisons only.
