# Public installation and visitor checks

## Progress

Folder import now uses the laptop counting engine and reserves the displayed examples before accepting visitors. The supplied folder returned **66** on a local two-core container. The first 60 mixed requests took 4.43 seconds, above the three-second target. Capacity and interruption checks continue. No deployment.

## Earlier invented-hospital checks

The public and laptop demos now open the same product. The invented hospital answers **112** for the brief. Loading the supplied files and restarting the laptop demo gives **66**. In the final set of 50 form questions, 41 returned verified numbers and nine were withheld. Reverse order gave identical decisions. No deployment was performed.

## What changed

### One product and two data sources

The separate online home page was removed. Vite renders the real React landing component at build time. The page includes its first styles, remembers early role clicks and starts loading the workspace on entry. The application compresses the static page once. Both installations use the same React code, API, form, role pages and counting engine. The four role buttons are on the landing page. The public traffic guard and HTTPS transport apply only online.

With an empty default local home, `uv run quorum-api --demo` creates a separate, versioned installation underneath the operator home. It uses the same generation, publication, restricted database role and visitor histories as the public demo. The operator's regular folder load takes precedence when the demo starts again. Named hospitals, external database configuration and invitation-only mode do not silently fall back. Supplied-file demos retain their original shared reviewer identities and common disclosure ledger.

The unsigned landing illustrations always say they use invented data. The workspace tells the reviewer whether they are querying the invented hospital or loaded files. The 41 slider settings and carousel counts come from the generated hospital's real two-counter privacy decisions. No public preview queries the operator's files. The disagreement control remains a labelled simulation.

### How the invented patients were built

[The local profiler](../../scripts/demo_profile.py) reads only the supplied synthetic CSVs. The supplied data and clinical vocabulary are credited to MITRE under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The modifications are [rounded summaries](../../quorum/demo_profile.json) and [new test histories](../../quorum/invented.py). Original rows and identifiers stay out of the shipped product. Source identifiers are used only in memory for grouping.

The profiler measures patient-level frequencies, selected conditional rates, lab coverage, central lab percentiles in the canonical units and percentiles of the highest later HbA1c after first metformin. Percentages use tenths of a point. Very small cells collapse to an endpoint and small conditioning groups use pooled rates. General and childhood asthma are pooled. The generator allocates groups by those proportions, interpolates between the 5th and 95th percentiles and invents dates, ages, repetition and encounters. These are synthetic file patterns, unsuitable for clinical estimates. The central percentiles trim tails. Explicit test cases add borderline readings, unusual units, duplicates and missing values.

| Pattern | Supplied files | Invented hospital |
|---|---:|---:|
| Type 2 diabetes | 10.8% | 10.7% |
| Hypertension | 31.8% | 31.6% |
| Hyperlipidemia | 23.5% | 23.6% |
| Metformin | 6.1% | 6.2% |
| Hypertension among patients with type 2 diabetes | 60.2% | 60.8% |
| Hypertension among patients without that diagnosis | 28.4% | 28.1% |

Reproduce the profile privately with `uv run --locked python -m scripts.demo_profile dataset`. Recreate the page decisions with `QUORUM_HOME="$PWD/.quorum/new-illustration-check" uv run --locked python -m scripts.demo_landing` using an unused directory. The browser build uses the reviewed aggregate output in `web/src/landing.json`. The test suite compares it with a fresh publication. A different generator version or digest cannot silently replace a public hospital.

**Stable decisions.** The initial handoff commit exposed only fixed examples. The finished service runs the full plan language, both independent counts, the minimum of ten, known-population, difference and three-group checks. Public answers must also include either every member or no member of each of 320 fixed groups of 10–15 invented people. Group membership comes from the generator. Some readings deliberately vary within a group. A query that divides a group cannot become public, even if it is the first question. Every published population has this same property, so any nonzero signed difference still has support of at least ten people. Totals are never rounded or padded. This construction is for a generated exhibit only.

**Separate roles.** A research session gets a new database actor. History, drafts and AI receipts stay confined to that session. Changing roles revokes the previous cookie. Public officer examples come from import decisions, the manager sees the invented load and the administrator sees four demo roles. Public accounts cannot invite, change access, correct units or change AI policy. The browser and database enforce different parts of this boundary. The database checks every role and release.

### Traffic and spending

The [configuration](../../quorum/limits.json) and [operator table](../../README.md#public-limits) specify the public limits. The service checks rolling windows on entry, ahead of request parsing and database work. Caddy replaces the peer header and strips internal check headers. HTTP redirects, HTML, scripts, styles, icons, API calls and unknown paths all pass through admission. Malformed transport traffic can be rejected earlier by Caddy. Validated proxy traffic is the only public route into the Unix socket.

A private SQLite file mounted across releases records keyed tags, sequence numbers and timestamps, without addresses, request contents or paths. The app uses the standard library for this small independent store so rejected work need not open a PostgreSQL connection. A primary-key lookup of the Nth most recent event sets the retry time. Simultaneous entries share one durable transaction and each sees the previous entries. Repeated blocked calls can return directly from bounded memory. Failed admissions do not consume further slots. Expired events are purged at startup and on the minute cleanup cycle after seven days. The corresponding browser quota linkage in PostgreSQL is also retired. Historical disclosure decisions and accounting remain separate.

AI starts and submitted clarification replies count toward the allowance. Manual confirmation does not submit another question. The public session is tied to its browser cookie. Changing browser can change the visitor identity but cannot reset the IP allowance. The session lasts 20 minutes. A limit returns HTTP 429, a retry interval and a UTC time. The UI preserves manual entry when AI runs out. New starts also pass an atomic PostgreSQL visitor check. Each external step reserves $0.006 against the $1 UTC day, with an approval and charge recheck before dispatch. Usage at the configured rates replaces the reservation on a confirmed response. Uncertain calls keep the reservation. Draft text and sent bodies expire after one hour on the invented installation.

**Operations.** Docker runs the application and socket-only PostgreSQL together under a 640 MiB limit. Caddy has 128 MiB. Both restart unless stopped. Only TCP 80 and 443 are published. HTTP redirects to the fixed HTTPS host. The app additionally validates the host, origin and proxy boundary. Health and API documentation stay private. The production build uses an archive of committed runtime files. The OpenAI secret is entered privately on the server and mounted read-only. The pinned Python and Caddy images provide the runtime and certificate handling. Docker, curl, CA certificates and standard Ubuntu utilities support supervised restarts and checked updates. No new Python or web library is required.

An update builds first, temporarily blocks database traffic, takes a consistent PostgreSQL copy and checks the candidate through its private socket. Caddy reloads the new route. Both HTTP and HTTPS checks must identify the intended site before the reboot pointer changes. The prior application remains available for rollback until those checks pass. Retired working copies are removed after success to avoid keeping expired text in stopped databases. The landing page stays available during handover. A database request during that window can get a retryable 503.

## How to run

Follow the [short server guide](../../README.md#put-the-invented-hospital-online). If an update reports an error, check the prior address, the host's free space and `sudo docker ps`. Correct the cause and repeat the update. Keep state, the key and any operator backups private. A staging copy is temporary and cannot replace an independent disaster recovery backup.

For local verification in a fresh checkout with Docker, Chrome, Node 24 and uv, run the following from the project root. The local application has networking disabled, uses a simulation credential and binds the proxy to loopback. The browser checks use a local test CA. The local fixture cannot issue a public certificate.

```sh
uv sync --locked
(cd web && npm ci)
bash server/release --local install tour.test
uv run --locked python -m scripts.public_burst
uv run --locked python -m scripts.public_questions
node web/tests/public.mjs
uv run --locked python -m scripts.public_release
docker build -q -f server/Dockerfile -t quorum-local-load:check .
docker run --rm -i --network none --cpus=1 --pids-limit=160 --memory=640m --memory-swap=640m \
  --entrypoint python quorum-local-load:check - < scripts/public_load.py
docker stop "quorum-local-$UID-https" "quorum-local-$UID-$(readlink .quorum/server-test/config/Caddyfile)"
```

## Results

The connected browser suite covers an operator-loaded fixture, normal sign-in, activation, revocation and AI fallbacks. The separate web preview has unit, role, motion and browser checks. A prior CI run caught a browser selector that matched both the new role shortcut and the existing illustrated role. The browser test now selects the actual sign-in picker. [All four CI jobs passed after that correction](https://github.com/yashkumarvaibhav/quorum-clinical/actions/runs/52239034114).

### Fifty ordinary questions

[The question set](../../scripts/public_questions.py) covers diagnoses, drugs, lab cutoffs and ranges, repeated events, sex, age, exclusions, alternatives and timing. It submits the same structured plans as the form over local HTTPS. Each visitor starts with empty history. **41 released, 9 refused, no invalid or failed requests.** All released counts matched the independent recount. The operator checked the internal reasons. The researcher sees a generic privacy message and never the withheld size.

| Reason | Questions withheld |
|---|---|
| Below ten, including zero, seven questions | Diastolic at least 90, HbA1c above 6.5%, 7% or 8%, latest HbA1c above 7%, asthma with albuterol, and the adult metformin example above 9% |
| Splits a fixed protected group | HbA1c from 5.7% through 6.4% |
| Too close to an earlier release | Adult metformin example at 5.8% instead of 5.7% |

The previous unrelated hospital yielded 46 numbers. The new result reflects different data, including fewer extreme readings. The protection rules were retained.

### Capacity and recovery

The inherited load harness waited 11 seconds for every model request to enter a simulated wait. On a constrained repeat only 9 of 60 arrived in time. The test then cancelled outstanding tasks and removed a directory while PostgreSQL was writing. Repeated database connection setup was expensive on one CPU. Bounded public worker threads now reuse one connection each with fresh transactions, session authorization and role checks. The harness drains all tasks and lets the disposable container remove its database after shutdown.

- The final run with one CPU, 640 MiB, no outside network and 60 separate simulated addresses reached all 60 provider waits in 4.840 s. No application transaction sat idle in the database during those waits. Sixty verified manual counts finished in 0.376 s. All 60 simulated failures retained $0.36 in reservations in the disposable database. This is a concurrency test with a simulated service.
- The next phase gave 20 visitors one address. They made 80 role entries, 80 session reads, 40 draft starts, 200 counts and 20 private history reads. Meanwhile one blocked client received 500 refusals and 100 other simulated addresses could read configuration. The phase took 6.136 s. The next office AI attempt received an hourly notice and a manual count succeeded. A previous harness seeded a ten-second burst and incorrectly assumed it could never expire during a slow run. The final overlap check seeds the hourly limit. The burst expiry is separately tested with a controlled clock.
- With 64 incomplete local TLS requests held open, 60 other clients all completed their cold page loads in 0.613 s. All 60 completed sign-in, mixed questions, private history and logout. The mixed count phase took 1.573 s. The proxy closed or answered all the stalled connections. These runs used local networking and the production container memory ceilings.
- Chrome used disabled cache, 200 ms emulated latency, 200,000 bytes/s down, 100,000 bytes/s up and 4× phone CPU slowdown. With 59 simultaneous cold TLS peers, three phone trials at widths 360, 390 and 360 px showed first content at 892, 716 and 648 ms. The role controls were visible by 1,079, 839 and 762 ms. Adding three further 200 ms round trips for cold connection overhead gives a slowest estimate of 1.679 s. The compressed landing page was 10,975 bytes. Timing covers first-page visibility and early role selection. The full workspace and AI run take longer.
- Under concurrent import and test load, earlier phone trials exceeded two seconds. The final page reuses compressed HTML and traffic checks share a disk commit. Two additional test-driver timings also missed the target when Playwright polled the page and then waited extra frames. The browser test now measures two animation frames after the actual role controls have layout and the entry script is present. It checks the slower of that mark and first contentful paint, retaining the same 600 ms allowance and two-second threshold. This avoids counting the driver's polling delay. No geographic guarantee follows from these measurements.
- Three live questions on the new hospital asked about asthma, women on metformin and hypertension with systolic pressure above 140. All three plans preserved the filters and returned verified counts. The ledger recorded $0.000951 on the final hospital and $0.000919 for the earlier three calls, $0.001870 in total. This is usage priced by the application, independent of the provider invoice.
- The TLS fixture preserved history and an exhausted visitor allowance through a successful update, a deliberately wrong post-switch identity check that caused rollback, and a restart of both containers. No Ubuntu host was rebooted.

### Final defensive checks

The test suite fills every configured quota to its actual boundary and checks both sides of expiry. Forty starts immediately before the hour remained charged just after the hour and after opening the store again. Ten thousand repeated refusals of the blocked address issued zero further SQLite statements. Another test admitted 1,000 different synthetic addresses. One concurrent batch allowed exactly 40 of 60 same-address AI attempts in one commit. Testing also covered the rolling week, deletion, a changed IP with the same visitor, independent people, and IPv4-mapped IPv6.

Two successive local HTTPS rounds found no additional product failures.

1. Tested origin and method checks, restricted routes, role revocation, oversized bodies, trailing-slash redirects and the update lock with a forged internal header. After the recovery test used 30 AI starts, changing cookies and forwarding headers on every entry still allowed only ten more on the same network. Attempt 41 received the IP-hour limit. The manual example still returned 112. Staff sessions could not use researcher routes.
2. Eight malformed plans failed without writing decisions. Rejected an unavailable draft, checked absent mutation routes, verified that officer and administrator views stayed separate and compared 17 more plans in shuffled order from two sessions. The results agreed. At 360 px the real shared-limit message led to a manual asthma count with no model step.

## Remaining limits

- These are local tests, including emulation and a separate one-CPU simulation. DNS, public certificate issuance, a real Sydney host, a full Ubuntu reboot and physical India-to-Sydney phone traffic remain unmeasured. Model latency and provider rate limits are separate from page performance.
- An anonymous site cannot uniquely identify a human. People sharing a campus or carrier address can hit the network allowance together. Changing both network and browser can obtain another visitor allowance. The global spend gate still applies. Point DNS directly at Caddy so it sees the incoming address. This is application-level admission control, with no guarantee against distributed traffic.
- Review the configured provider model and token rates before changing providers or if pricing changes. The local ledger is independent of the provider invoice and other applications using that account. Do not enter personal information. Screening is conservative and cannot guarantee detection of every sensitive phrase.
- The host and disk are single points of failure. Monitor disk use, including Docker images and the growing decision ledger. A host interruption during a release can leave orphaned staging storage. Inspect the active pointer before any recovery. A successful update retires its old working database. This is rollback on failed validation, with no one-click downgrade after a successful update.
