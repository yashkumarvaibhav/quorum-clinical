# Connected workspaces

## Progress

Traced the first-question leak to missing background groups in the publication transaction. Reviewed the engine and workspace boundaries. The original question fixtures place the brief within five members of the full population, so release tests need more nonqualifying people.

## Access changes

Normal startup requires an account. A trusted operator and the designated first administrator initialize a loaded hospital at a private terminal. The administrator enters their own password twice. The operation holds the publication lock and refuses a second initialization even if the administrator was blocked. A public first-visitor flow would let a stranger claim an unconfigured hospital. There is no default credential or password in arguments. Subsequent accounts require an administrator-issued, single-use invitation. Deliver the code privately after checking the recipient. There is no mail integration.

Python's standard library scrypt uses a random 16-byte salt, N=131072, r=8 and p=1 with three concurrent hashes per process. PostgreSQL reserves attempts before password verification, including unknown addresses. After five attempts without success the address is throttled for the rest of a 15-minute window. This persists across processes and restarts. It can also deny service to an account. Server sessions use random 32-byte values, stored by digest and expiring after eight hours. Block and logout delete sessions. Re-enabling does not revive cookies. See [OWASP password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) and [session management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

The operator owns tables. Hospital-specific reader, authentication and local demo logins have separate procedure grants. A trusted authentication service verifies passwords. The ordinary reader cannot verify credentials or issue sessions. Restricted functions recheck session, active account, hospital, mode and role for every operation. Demo accounts are shared synthetic identities. Their officer sees demo and load decisions only. A normal officer sees hospital decisions. The log never returns refused counts or exact differences to either role. History uses the account id and reconstructs reviewed plan fields. No free-text question is transmitted. Old decisions without an actor retain their original provenance.

## Privacy and workspaces

Publication records background memberships before the brief in the same transaction. These include all linked people, recorded sex groups, source coverage and the published occurrence groups for diabetes, metformin and HbA1c. Replays do not duplicate them. Replacements retain them. A background group can be close to another known group, so the comparison cannot stop at an identical group. Only successful decisions create releases. See [the limits](../decisions.md#known-populations).

Research plans use the reviewed name search and the existing structured engine. The first example preselects a plan. The count, limitations and personal history come from the signed-in API. The log shows the actor, UTC time, criteria and decision category, with unlisted codes masked for the officer. The browser loads 50 decisions at a time and filters loaded pages. On older snapshots without an actor, the log distinguishes publication from the legacy API. The unsupported free-text path remains local. Data manager and admin edits remain samples. Real invitations and blocking use the admin API.

## Run

Use the [startup instructions](../../README.md#local-count-api). On upgrade, reload with the existing key and private home. Provision external logins again. Use a different private home for disposable testing. After loading, run `uv run quorum-api --demo` to open the reviewer picker. For normal access run `uv run quorum-api --bootstrap` once and `uv run quorum-api` to start. The Python wheel includes the interface, local font, notices and logo. No new runtime dependencies.

## Verification

- Run `uv run --locked pytest -q` for the engine, database, HTTP and account cases. The original HTTP helpers now authenticate as demo researchers. Release fixtures include additional nonqualifying records to keep tested releases away from public totals. The new tests also cover the unmodified near-population fixture and historical comparisons after replacement.
- Run `npm ci`, `npm test`, `npm run product` in web/, then `uv run --locked python -m tests.browser` from the root with Chrome available. CI checks that the assets reproduce from source. The invented browser fixture returned 40 and refused the edited threshold. Normal invitation redemption, sign-in, access denial and revocation passed.
- In an isolated local load of the supplied data, the brief returned 66 in Chrome at 360 and 1280 pixels. The 5.8% edit was withheld and appeared under the demo researcher in the officer log with a small-difference explanation. A separate direct API check refused both a rare diagnosis and its exclusion. No patient identifiers were emitted.
- All 12 design unit tests passed. The original preview browser suite passed on rerun after an earlier timeout returning to Load history via keyboard. All eleven design preview Lighthouse accessibility snapshots scored 100. These are preview scores only.

## Remaining work

Only use synthetic data and fictional accounts. This is loopback HTTP with HttpOnly, SameSite Strict session cookies, no TLS and a trusted local operator. The server denies new requests immediately after blocking commits. An already delivered page cannot be recalled. The interface rechecks on focus and every 15 seconds. A hospital deployment would require its own identity verification, secure transport and Secure cookies, MFA, audited recovery, monitoring and review of retention and disclosure policy. No operational approval or account administration UI, identity provider or email integration is included. External database authentication was not tested against a separately managed hospital server. The pairwise defense does not cover arbitrary background knowledge or combinations of several answers.
