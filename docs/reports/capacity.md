# Capacity and operation

## Progress

Two successive adversarial rounds found no new fault after the final fixes. All 60 signed-in sessions asking the brief received a verified release in both rounds. A separate command-line smoke test returned **66** on the supplied data. The slowest request in the two bursts of 60 distinct age limits finished in **1.282 seconds**, including privacy decisions. The slower of two database decisions after 5,000 additional simulated groups took **0.093 seconds**.

## Changes

One loopback API process and the existing PostgreSQL server keep startup and memory requirements modest. No new runtime dependency or paid service. No live model calls.

- **Bursts.** Up to 96 outstanding questions per process share eight database work slots. Waiting consumes no database connection or worker thread. Admission overflow or a five-second queue timeout gives a retryable 503. Identical typed manual requests arriving within 35 ms share the two independent membership calculations in one transaction. The batch closes before execution. PostgreSQL checks each session, realm, hospital and role, holds the account and session locks, and records one decision per authorized request. The server only returns the answer at an authorized position. Draft runs stay individual with atomic one-time consumption. There is no completed-answer cache.
- **Publication.** The operator commits versioned schema changes separately. Ordinary loads skip DDL. One writer per hospital can stage, replace, verify and project while readers see the committed data. Reviews take the same writer lock. A hospital-specific exclusive lock drains current readers for the final brief check and commit. Questions hold its shared counterpart through both reads and the release. After waiting for the distinct release lock, a fresh read-committed statement sees earlier decisions. Failure rolls back records, report, projection, identities and publication decisions together. Concurrent private key creation publishes only a complete file.
- **Disclosure.** Each earlier set stores its size and a 1,280-bit parity vector derived from stable surrogate IDs. Each person toggles one bit. A nonzero signed contribution can affect at most one bit. Collisions and even contributions can hide differences in the vector, so no match is decided from a vector alone. For nine or fewer exposed people, at least one of ten disjoint bands is undisturbed. In that band the candidate XOR one earlier vector must equal the other earlier vector. A join finds possible pairs. The number of set bits on the two sides can differ by at most nine. At least one earlier set must touch a candidate of ten or more, or the whole candidate survives. The size bounds, exact pair differences and all three sign placements still apply. The last comparison groups by the actual private surrogate and counts nonzero contributions. Public groups, earlier snapshots, repeats and reviews stay in scope. See [the disclosure policy](../decisions.md#research-releases-across-loads).
- **Sign-in.** PostgreSQL reserves attempts across processes. After five, it admits at most one paced check per second per address. The one-second delay happens outside the database and worker pool. An unreserved attempt is refused before hashing. Missing and blocked accounts with a reservation still get dummy work. The unchanged password hash has three slots per process, including invitation acceptance. Each API instance limits concurrent sign-in work to 12 addresses and one request per address. Under pressure a caller may need to retry. Session and throttle cleanup have expiry indexes.
- **AI.** The API bounds concurrent draft steps at 24 and checks capacity before claiming a revision. The model network wait is asynchronous. Only brief synchronous operations use the worker pool. The asynchronous handoff transaction still rechecks approval and rights before sending bytes. It closes before the response wait. Approval changes, receipt retention, deadlines, quotas and spending reservations still apply. The browser waits for the policy before allowing Review plan, including keyboard submission. Manual planning remains available.
- **Operations.** The schema marker is version 5. A later or incompatible version fails closed. Readiness checks database access, expected schema, projection and draft versions, write mode, grants, sign-in access and recent cleanup. Startup retries a failed initial sweep every three seconds and serves only probes until it succeeds. Periodic cleanup runs every minute. Optional AI failures are reported separately. The health page contains no plans, personal data, credentials, hospital identifiers, counts of people or release outcomes.

## Run

See [setup and upgrades](../../README.md#operating-the-api). Keep the key, identity map, database and release history together. Stop older processes before the one-time upgrade. For a current projection, provision every hospital again to install the shared functions and refresh its grants. A changed counting revision requires a reload. Always reuse the original hospital option.

```sh
uv sync --locked
uv run quorum --data /path/to/folder
uv run quorum-api --demo
```

After setup the last command starts the demo, database and browser together. For a normal hospital use `uv run quorum-api` after administrator bootstrap. Open [service health](http://127.0.0.1:8080/health) in a browser or use the following probes.

```sh
curl -i http://127.0.0.1:8080/health/live
curl -i http://127.0.0.1:8080/health
```

Liveness means the process responds. Readiness returns 503 on a required failure. Check connectivity and write mode first, then grants, versions and cleanup. AI transport status describes the last attempt in this process. It starts untested. A health check never contacts a provider.

Operational error events go to standard error as JSON containing only UTC time and a fixed category. Check database access for `database`, the probe for `readiness`, and retention for `cleanup`. Investigate count agreement and revisions for `unverified`. For `capacity` or `throttle`, let work drain before retrying. For `ai`, check the authorized connection or use manual planning. For `unexpected`, reproduce with invented inputs. Request logging is disabled. Never add bodies, URLs, exception text, SQL parameters, cookies or credentials to incident logs. The existing restricted decision history and time-limited AI receipts serve separate authorization and audit requirements. Protect those stores, backups, and any external database, proxy or host logs separately.

## Test results

The first column of measurements is the project owner's baseline. Each after column is a separate local round. Times for simultaneous questions are the slowest HTTP response measured from a synchronized start with previously signed-in demo sessions. Each session has its own cookie. The historical timing covers both counts, the release checks and decision write inside PostgreSQL, excluding fixture creation, commit and HTTP.

| Workload | Before | Round 1 | Round 2 |
|---|---|---|---|
| 10 simultaneous brief questions | 2 unavailable | 10 released in 0.239 s | 10 released in 0.215 s |
| 30 simultaneous brief questions | 22 unavailable | 30 released in 0.224 s | 30 released in 0.232 s |
| 60 simultaneous brief questions | 51 unavailable, successful replies around 0.3 s | 60 released in 0.240 s | 60 released in 0.243 s |
| Another hospital during a paused replacement | Failed after 30 s | 30 released in 0.156 s | 30 released in 0.147 s |
| Loading hospital during the same pause | Unmeasured | 30 released in 0.169 s | 30 released in 0.129 s |
| Decision after 300 earlier groups | 0.25 s | 0.075 s | 0.087 s |
| After 1,000 | 0.8 s | 0.064 s | 0.079 s |
| After 2,000 | 1.7 s | 0.069 s | 0.093 s |
| After 5,000 | Unmeasured | 0.085 s | 0.093 s |
| Worker held during AI response wait | 2–4 s per call | 0 workers, 7 simulated 4 s waits | 0 workers, 10 simulated 4 s waits |
| Legitimate login during repeated guesses at a different address | 13 s | 0.446 s alongside 34 guesses | 0.436 s alongside 37 guesses |
| Operator visibility | No probe, error log or schema marker | HTML and JSON health, safe events, schema 5 | Outage and recovery checked again |
| 60 requests cycling through 19 plans | Unmeasured | 0.765 s | 0.790 s |
| 60 distinct minimum ages | Unmeasured | 1.259 s | 1.282 s |

The 19-plan mix yielded 48 verified releases and 12 privacy refusals each time. The age sweep yielded 8 releases and 52 refusals each time. Neither returned an unavailable response. Refusals remain mandatory. The supplied data was used for the question and history timings. The history generator adds distinct simulated sets of 100 random surrogates, then rolls back. It measures scaling with unrelated sets. The owner's original workload generator was unavailable. On the original code here, 10, 30 and 60 synchronized requests lost 2, 22 and 52 responses respectively. The old three-group check alone took 21.042 seconds with 5,000 additional simulated sets.

### What broke during testing

- Queueing alone cleared the availability failure but took 3.533 seconds on the mixed burst. Grouping identical concurrent work brought that mix below one second in both final rounds.
- An early band join spent 2.675 seconds comparing small sparse groups. Filtering impossible bit counts and checking for contact on short arrays removed the empty-band blowup in that trial. A 56-case independent set oracle, sign permutations, earlier snapshots and a one-person overlap after 5,000 groups exercise the exact fallback.
- Both local Chrome and the first CI run caught the mobile policy race. The test now holds the response and tries Enter before releasing it. A separate sample manager test caught delayed approval focus interrupting keyboard navigation. Focus now moves during the approval render.
- Readiness initially missed a read-only database. Added write and grant checks with regression tests. Mixed-session tests include a logged-out cookie, another hospital and an officer in a burst. Only the authorized requests create decisions. Exception canaries, query strings and session material were absent from captured application logs.

### Last two rounds

1. Two invented hospitals started with 32 qualifying people each. Paused verification during replacement, synchronized 30 sessions per hospital, then published 64 for one and retained 32 for the other. Seven delayed simulated service errors left a manual count available in 0.099 seconds. Stopped a disposable PostgreSQL server during another uncommitted replacement. All 28 affected requests returned 503 without a count. Liveness stayed up. Restart restored readiness and the prior counts. No new failure.
2. Started with 35 qualifying people per hospital and interrupted publication after preparing the new groups. Both kept their old answer. Ten delayed simulated timeouts left a manual count available in 0.102 seconds. Stopped PostgreSQL during a new uncommitted write. All 31 affected requests failed closed and restart restored the old answers. No new failure.

Both rounds included password pressure, a check for idle transactions during model waits, log canaries and the full burst and history sweep. Additional tests covered simultaneous first loads and replays, multi-process privacy races, failed recounts, rights changes, approval cancellation and version mismatches. Browser coverage included the connected product at widths 360, 390, 768, 1440 and 1920. The separate sample workflows also ran at 700, 1024 and 1280. The web unit suite passed 13 tests.

### Reproduce

```sh
uv run --locked ruff check quorum tests scripts/capacity.py
uv run --locked ruff format --check quorum tests scripts/capacity.py
uv run --locked pytest -q
(cd web && npm ci && npm test && npm run product)
uv run --locked python -m tests.browser
bash scripts/check-repo.sh
```

Run the [capacity benchmark](../../scripts/capacity.py) only in a disposable synthetic home. The HTTP calls create real ledger entries. The script does not call AI.

```sh
unset DATABASE_URL QUORUM_API_DATABASE_URL QUORUM_AUTH_DATABASE_URL QUORUM_KEY_FILE
mkdir -p .quorum
export QUORUM_HOME="$(mktemp -d "$PWD/.quorum/bench.XXXXXX")"
uv run --locked quorum --data /path/to/folder
uv run --locked python -m scripts.capacity
```

## Remaining work

These measurements are samples on an eight-logical-CPU host with about 15 GiB of RAM. An 8 GB hardware run and a small-server deployment remain untested. Loading and sign-in pressure used invented hospitals. The two high-load dimensions were measured separately. Sixty unrelated expensive plans against 5,000 highly overlapping histories can cost more. The parity filter is conservative and worst-case work can still be quadratic. There is no broader composition guarantee beyond the documented checks. A short final publication lock, schema upgrades, slow storage and overload can still cause waits. Review server connection limits, file permissions, external telemetry and retention before using another host. No deployment was performed.

The supplied synthetic data is from MITRE, Coherent Data Set, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The benchmark uses normalized, date-shifted data.
