# Connected operations

## Progress

Read the brief and traced publication, both count paths, the shared disclosure ledger, sign-in and the two sample workspaces. The current loader replaces row positions on each change. The clinical originals must remain immutable while a correction is in use. Found two superseded test expectations for blocking the correct password and showing simulated operations.

## Changes

Every committed load has a hospital-local number, UTC time, file report and results from isolated bad inputs. An unchanged replay shares the verified report and review. A changed projection starts on hold. Reports survive replacement without copying historical patient records. Each rule group stores a sorted array of logical positions. The API returns ten positions per page, counted from one after the header. Never distribute the source files alongside these positions.

The proposed interpretation applies to complete triplets matched on the same linked person, nonblank encounter and original timestamp. It requires a usable albumin, a flagged total protein labelled g/dL between 60 and 200, and a flagged globulin labelled g/L from zero to less than ten. The corrected values must be within the existing screening limits and the median gap must improve. An extra ambiguous panel member, bad date or lifespan conflict disqualifies a panel. A smaller gap cannot prove a result.

A signed-in data manager can approve or reverse the current report at its displayed revision. FastAPI checks the role. PostgreSQL checks the session, site, role, mode, report, revision and evidence. The database records the actor, policy, time and action in the transaction that changes the numeric event projection and coverage. It retains the original readings and file report. Both decisions use the publication lock. The verifier reads original rows at eligible positions independently and computes total protein times 0.1 and globulin unchanged in g/dL. An incomplete update rolls back. No approval or reversal publishes a researcher answer. Every new question uses the existing membership and background checks, including against earlier revisions. See [decisions](../decisions.md).

Each load runs the CSV reader, normalization and a targeted question on synthetic fixtures in a rolled-back transaction. The seven checks cover an unsupported HbA1c unit, a repeated row, an impossible test date, an impossible prescription start, an unlinked diagnosis, a missing header and an exact-value question in a one-person fixture. The actual medication rule keeps undated use. The question must match the expected membership independently and be refused below the minimum. Only the check descriptions and outcomes persist.

The account directory reads hospital accounts. Invitations expire after 24 hours. Issuing a replacement invalidates a pending code. Blocking or changing a role revokes sessions. Restoration requires a fresh login. The database serializes changes before checking the administrator and forbids editing oneself, so simultaneous changes cannot remove every active administrator. Shared demo identities can inspect the demo directory and load evidence. They cannot manage accounts, approve corrections or see the manager's address.

After five attempts the database holds the address lock for a second per additional attempt in the 15-minute window. Wrong passwords receive 429 while a correct password can still succeed and reset the counter. Concurrent traffic can still exhaust capacity. See [OWASP on login throttling](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#login-throttling).

Everyday searches suggest reviewed concepts. A person still selects the intended test or diagnosis. Public HTML, JavaScript, CSS and the logo support gzip. The home page can render before session validation finishes. Authenticated responses remain uncompressed. No new dependencies.

## Run

Follow [normal startup](../../README.md#normal-startup). On upgrade replay the verified folder with the same home, hospital and key. Reprovision external database roles. The first administrator uses the private terminal. Invite a manager and researcher with fictional addresses. Use separate browser profiles. Select **Load history**, open **observations.csv**, and select a rule count. Review **Bad inputs** and **Unit review**. Compare a total protein question before approval, after approval and after reversal. Only use this workflow with synthetic data.

## Verification

- Ran `uv run --locked pytest -q` with 103 passing tests, plus Ruff checks and formatting. Tests cover cross-hospital access, direct database denial, immutable reports, stale reviews, failed projection rollback, replacement, replay, earlier answers in both directions and competing administrators.
- Ran `npm ci`, `npm test` and `npm run product` in web/. All 13 web tests passed. Ran `uv run --locked python -m tests.browser` from the root. Normal invitations, activation, access changes, manager decisions and revocation passed. Checked the connected demo at 360, 390, 768, 1440 and 1920 pixels. The separate preview browser, motion and keyboard suites passed after restoring the landing explanation that a data manager must approve the correction.
- Ran Lighthouse in web/ with `node_modules/.bin/lighthouse http://127.0.0.1:4195/ --only-categories=performance,accessibility --chrome-flags="--headless" --output=json --output-path=/tmp/quorum-lighthouse.json` against the packaged demo on that port. The final local mobile run scored 92 performance and 100 accessibility. Timing varies by machine.
- The supplied data from MITRE under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) returned 66 on a verified replay. Of 12,773 matched panels, one was outside the recorded lifespan. The 12,772 eligible panels had median absolute gaps of 65.28 and 0.67 g/dL. In an isolated copy, total protein above 7 g/dL returned 322 before approval, 1,222 after approval and 322 after reversal. The operator's current data was left unapproved.

## Remaining limits

History starts with the upgrade. Earlier row positions cannot be recovered from superseded snapshots. Failed loads leave no new committed report. The report archive and sensitive membership ledger grow with use. Pairwise protection cannot prevent every inference from multiple answers, refusals or outside knowledge. There is no real identity verification, mail delivery or hospital integration.

For real clinical data, keep the results quarantined until the performing laboratory checks the instrument, method, units, source messages and interface mapping. Ask the laboratory to issue and authorize corrections, notify affected recipients and preserve original and corrected versions. Then validate the downstream import and review affected analyses. For an example of a regulated reporting process see [CMS guidance on 42 CFR 493.1291(k)](https://www.cms.gov/files/document/qso-25-10-clia-revised-2025-06-23.pdf#page=284). Local rules govern the actual workflow.
