# PostgreSQL question API

## Progress

The [engine update](engine.md) supersedes the original counting algorithms, lock timing, loopback HTTP implementation and local provisioning instructions below. The initial plan examples and external reader setup remain applicable.

Implementing the shared plan, independent membership check and durable hospital release decisions. The web sample remains separate.

## Changes

One validated JSON plan drives publication and HTTP requests. The brief is an example in [plan.py](../../quorum/plan.py). No supplied counts, person keys, generated SQL or request-selected hospital enter the evaluator. The two member lists must match before any release. The primary SQL groups matches by person and counts satisfied criteria. A separate procedural pass processes each person's ordered records, tracks first and last matching dates and evaluates thresholds through numeric differences. They share the normalized records and plan, so neither catches every upstream error. On load a third check compares members with the independent CSV calculation.

The hospital-specific login has only schema usage and execution of one aggregate function in the application schemas. PostgreSQL resolves the hospital from the authenticated session. The function has a fixed search path, static SQL and private helpers. Public execution is revoked. A transaction takes a shared publication lock and then a hospital-specific exclusive advisory lock. Separate statements under read committed see the preceding decision after a wait. The HTTP handler returns only after commit. Loads already take the exclusive publication lock and seed the brief in the same transaction as the new records. A failed load rolls both back.

The restricted decision log stores the normalized plan, snapshot digest, time, source and outcome. A close refusal records the earlier release and symmetric difference size. The officer view is future work. Membership lists live only in private PostgreSQL storage and use surrogate IDs. See [the reload decision](../decisions.md#research-releases-across-loads).

## Run and question format

Follow [the local commands and example request](../../README.md#local-count-api). Run a load on upgrade before provisioning. Use an original unchanged folder first to establish its release if upgrading an older installation. Older versions did not store release history, so past snapshots cannot be reconstructed automatically.

- Send a UTF-8 JSON object to `POST /questions` with `Content-Type: application/json`, up to 8192 bytes. No user SQL, identifiers for people, hospital selection, duplicate keys or extra fields. Browser origins are disabled for this local step.
- `all` is a conjunction of up to eight event clauses. Each asks whether at least one matching row exists. Different clauses can match different rows. A bare `diagnosis` uses a numeric code. A `product` uses a numeric medication code. A `drug` uses one recognized ingredient, including in combinations. Each event has exactly one selector.
- A bare `lab` asks for an occurrence with a usable day even if the value is held. Add `op`, `value` and `unit` together to compare a usable result. Operators are `<`, `<=`, `=`, `>=` and `>`. Supply an exact decimal string or number in the [canonical unit](../../quorum/units.json). A lab outside this vocabulary supports only occurrence by structurally valid code. An unresolved product still supports a product-code search. Successful answers include relevant hospital-level coverage notices without exception counts or free text.
- Optional `anchor` selects the earliest dated matching event. Only then apply inclusive `min_age` and `max_age` in completed years (integers from 0 through 150). Both require an anchor. Missing ages cannot satisfy an age filter. The independent optional `sex` filter accepts the recorded F, M, O or U. Missing sex stays unknown.
- With an anchor, a clause in `all` may add `when` set to `before`, `after`, `same`, `on_or_before`, `on_or_after` or `any` (default). Compare calendar days strictly for before and after. Undated diagnoses and drugs can match unrestricted occurrence only. A plan must include an anchor, at least one clause or a sex filter.
- HTTP 200 carries a verified count or a uniform privacy refusal. Invalid plans return 422. A comparison failure, timeout or unavailable database yields 503 without a count. Each query has a 30-second database statement timeout. A load blocks questions while publishing and verifying, so long loads can cause retriable timeouts.

For an external dedicated database, run the loader and provisioner with the operator's DATABASE_URL. Provisioning creates a login named `quorum_reader_` followed by the hospital UUID in lowercase without hyphens. Arrange authentication separately with the database operator. Configure QUORUM_API_DATABASE_URL for that login in the API environment and keep loader credentials and the identity key out of that process. The API forces the configured hospital's reader name and refuses to fall back to an external loader URL. The embedded server trusts local socket users inside the private home. Use it only for the single-operator synthetic demo. Database credentials and socket access must stay away from researchers, who use HTTP only.

## Test results

Run `uv run --locked pytest -q`, `uv run --locked ruff check quorum tests` and `uv run --locked ruff format --check quorum tests`. All 76 local tests passed, with clean lint and formatting. Tests use invented records and isolated PostgreSQL homes. Two simultaneous HTTP requests to separate processes yielded one count and one refusal. Restarting both processes preserved the winner. Other cases cover equal-size swaps, disjoint groups, differences of nine and ten, a wrong membership of equal size, rollback after seeding, denial of private table reads, replay, edited copies, replacement patients, cross-hospital isolation and identical public refusals.

Outside the tests, the supplied folder passed row verification, the independent file calculation and both database paths. The installed API returned 66 for the brief with no coverage notices. A fresh server refused the otherwise identical question above 5.8%. The private decision recorded one changed member.

## Remaining work

No new dependency was required. This uses the standard library HTTP server for loopback only. Sign-in, officer access, pagination of audit records, AI, integration with the separate synthetic page and deployment are outside this step. The comparison protects pairs of cohorts, with no guarantee against multi-query inference, refusal or timing side channels. Release comparison cost grows with the number of similar-sized historical cohorts. Future work should measure that growth and consider stronger controls before opening wider access.
