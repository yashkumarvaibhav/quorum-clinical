# Public installation and visitor checks

## Progress

The local HTTPS site passed install, update, recovery and two rounds of visitor checks. Forty-six of fifty ordinary questions returned a number. Four were withheld. The answers were identical for a new visitor in reverse order. This work did not deploy a server.

## What changed

**A separate hospital.** The public process generates 2,000 fictional patients from a fixed seed. It has no data-folder option, rejects external database settings and checks the installation marker, identity key, site, projection and release history before serving. The generated hospital's answer to the first example is 241. The laptop pipeline and the supplied data are separate. The clinical vocabulary uses the supplied data credited to MITRE under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

**Stable decisions.** The initial handoff commit exposed only fixed examples. The finished service runs the full plan language, both independent counts, the minimum of ten, known-population, difference and three-group checks. Public answers must also include either every member or no member of each of 160 fixed groups of 10–15 invented people. Group membership comes from the generator. Some readings deliberately vary within a group. A query that divides a group cannot become public, even if it is the first question. Every published population has this same property, so any nonzero signed difference still has support of at least ten people. Totals are never rounded or padded. This construction is for a generated exhibit only.

**Separate roles.** A research session gets a new database actor. History, drafts and AI receipts stay confined to that session. Changing roles revokes the previous cookie. Public officer examples come from import decisions, the manager sees the invented load and the administrator sees four demo roles. Public accounts cannot invite, change access, correct units or change AI policy. The browser and database enforce different parts of this boundary. The database checks every role and release.

**AI limits.** The browser gets 30 draft starts across sessions, with a secure HTTP-only visitor cookie refreshed for 30 days on role entry. The public session lasts 20 minutes. The service also checks the network observed by Caddy, using an IPv4 address or IPv6 /64. It stores a keyed digest and clears it after 48 hours on the cleanup cycle. The network gets 30 starts and at most 60 positively charged or pending steps per UTC day, including follow-ups. PostgreSQL serializes starts and spend reservations. Each outside step reserves $0.006 before dispatch against a shared $1 UTC day. Completed calls use token usage at the configured rates. Uncertain delivery keeps the reservation. A stale reservation cannot dispatch on a new UTC day. The manual form is independent of the AI allowance. Draft text and sent bodies have one-hour public retention with periodic cleanup. Spend metadata and the release ledger survive updates.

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

The complete pre-hardening run passed 540 Python tests. The expanded visitor suite passed all ten cases including network expiry, paid follow-ups and HTTPS slash correction. All 13 web unit tests, the connected browser scenarios, preview workflows, motion checks, both frontend builds, lint, formatting and repository checks passed locally. The [first CI run with the new public fixture](https://github.com/yashkumarvaibhav/quorum-clinical/actions/runs/52236753750) passed all four jobs. The public job tests the packaged site independently of the laptop UI.

### Fifty ordinary questions

[The question set](../../scripts/public_questions.py) covers diagnoses, drugs, lab cutoffs and ranges, repeated events, sex, age, exclusions, alternatives and timing. It submits the same structured plans as the form over local HTTPS. Each visitor starts with empty history. **46 released, 4 refused, no invalid or failed requests.** All released counts matched the recount. Both passes together took 6.60 seconds on the final run. The operator checked the internal reasons on the invented hospital. Visitors receive a generic privacy message.

| Question withheld | Reason |
|---|---|
| Any HbA1c from 5.7% through 6.4% | Splits a protected group |
| Latest HbA1c above 7% | Splits a protected group |
| Adult metformin example with 5.8% instead of 5.7% | Too close to the existing released group |
| Same example with 9% | Below the minimum of ten |

Three separate live OpenAI questions asked about asthma, women on metformin, and hypertension with systolic pressure above 140. All three plans preserved the requested filters, reached review and returned verified counts. The service recorded 919 millionths of a dollar ($0.000919) combined at its configured rates. This is an application estimate. No other live model calls were used in this turn.

### Capacity and recovery

The inherited load harness waited 11 seconds for every model request to enter a simulated wait. On a constrained repeat only 9 of 60 arrived in time. The test then cancelled outstanding tasks and removed a directory while PostgreSQL was writing. Repeated database connection setup was expensive on one CPU. Bounded public worker threads now reuse one connection each with fresh transactions, session authorization and role checks. The harness drains all tasks and lets the disposable container remove its database after shutdown.

- With one CPU and 640 MiB, all 60 simulated provider calls were in flight after 4.678 s. No application transaction was idle while waiting. Sixty verified manual counts completed during that wait in 0.279 s. All 60 simulated failures retained reservations totalling $0.36 in the disposable test ledger. No provider was contacted.
- Separately, 60 simultaneous cold local TLS clients all received the first page in 0.495 s. All 60 logins, mixed form submissions, private history reads and sign-outs succeeded. The slowest phase was the mixed submissions at 0.841 s. This run used the application and proxy memory limits on the development host.
- A successful local update preserved the visitor's session and count. A deliberately wrong release check after proxy cutover returned the old site with the same history. Restarting both containers preserved it again. The host itself was not rebooted.
- Chrome used 200 ms simulated latency, 200,000 bytes/s down, 100,000 bytes/s up, disabled cache and 4× CPU slowdown on phone widths. The landing body was 2,590 compressed bytes. At 360 px the measured time through two animation frames with the input visible was 686 ms. At 390 px it was 464 ms and at 1,440 px it was 311 ms. Even adding 600 ms for three more round trips gave 1.29 s or less for these samples. The public browser test also checks 1,440 px, the role links, builder, four examples, overflow and sign-out. It does not claim that the full workspace, AI response or count fits within two seconds.

### Attempts to break it

Early checks exposed the missing HTTP port, framework slash redirects to cleartext HTTP, the cookie reset, delayed model starts and cancellation during teardown. The release now checks the fixed-host 308, and the app preserves HTTPS for slash corrections. Staged databases are removed on ordinary failure. User-facing changes were followed by two clean rounds against the local HTTPS installation.

1. Checked protected routes, malformed origins, cross-site posts, excessive body size, redirects and the update lock with a forged internal check flag. Deleted cookies between 31 AI starts while changing forwarding headers. The first 30 starts succeeded and the next received a network limit. No model steps were requested. The manual example still returned 241. Reusing a revoked session failed. All staff roles were denied researcher actions.
2. Eight malformed or ambiguous plans produced validation errors without decisions. An unavailable draft could not authorize a count. Account and policy mutations were absent. A second visitor received identical decisions for 17 additional plans in shuffled order, including nearby thresholds. Officer and administrator views stayed isolated. At 360 px, the exhausted network notice led to a working manual asthma count with no AI step. The first automation attempt looked for a list option. The builder uses buttons, and selecting the actual button completed the test.

## Remaining limits

- These are local tests, including emulation and a separate one-CPU simulation. DNS, public certificate issuance, a real Sydney host, a full Ubuntu reboot and physical India-to-Sydney phone traffic remain unmeasured. Model latency and provider rate limits are separate from page performance.
- An anonymous site cannot uniquely identify a human. People sharing a campus or carrier address can hit the network allowance together. Changing both network and browser can obtain another visitor allowance. The global spend gate still applies. Point DNS directly at Caddy so it sees the incoming address. This is application-level admission control, with no guarantee against distributed traffic.
- Review the configured provider model and token rates before changing providers or if pricing changes. The local ledger is independent of the provider invoice and other applications using that account. Do not enter personal information. Screening is conservative and cannot guarantee detection of every sensitive phrase.
- The host and disk are single points of failure. Monitor disk use, including Docker images and the growing decision ledger. A host interruption during a release can leave orphaned staging storage. Inspect the active pointer before any recovery. A successful update retires its old working database. This is rollback on failed validation, with no one-click downgrade after a successful update.
