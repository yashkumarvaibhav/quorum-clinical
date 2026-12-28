# Public installation and visitor checks

## Progress

The local HTTPS installation switched from the invented hospital to the supplied synthetic folder. The page showed **3,539 patients**, and both the page and the researcher workspace returned **66** for the research question. At **5.8%** the visitor saw a refusal, even in a new browser. No model or deployment was needed for this work.

## What changed

### One product and one history per hospital

The landing page, role picker, manual builder and count API run from the same Python package on a laptop and on the HTTPS server. The signed-out invitation-only site keeps a separate invented illustration. Only an explicit demo publishes the active synthetic examples.

The installer gives the supplied folder read-only to a temporary, network-disabled loader. The serving container has the normalized PostgreSQL state, no folder mount and no file download route. Production builds start from a Git archive of the runtime. The local Docker build also has an allowlist. The public manager can inspect aggregate file reports. Both the HTTP route and the database grant for individual row positions are absent. The landing animation uses anonymous dots. The row-cleaning illustration uses fictional details.

The loader verifies the research question against the source. Before a demo accepts work, [the reservation step](../../quorum/landing.py) evaluates the example plans and 41 slider settings with the regular counters and disclosure checks. It reuses decisions for the exact snapshot, report and review revision. The HTML carries only typed summaries, including released counts and withheld states. No refused total or difference goes into the page. The first of six equal cards lets visitors compare 5.7% and 5.8% without submitting a new question. The separate disagreement control is a labelled simulation.

Each demo researcher gets a separate session history. Re-entering a role revokes the old session. Everyone contributes to the same hospital release ledger. PostgreSQL serializes decisions after comparing both patient sets. The minimum of ten, known populations, symmetric differences and three-group checks remain in force. The invented hospital also retains its whole-family rule. [The limits of these checks](../decisions.md#research-releases-across-loads) matter for repeated analysis. The supplied data has no invented family structure.

The officer sees decisions across visits, local time, structured filters, outcome and a short reason. A related earlier plan or a known group can explain a refusal. Typed questions, email addresses, visitor identifiers and withheld totals stay out of this log. Deployment probes check the counts in a transaction that rolls back. AI receipts keep their separate access rules. Visitors cannot change policy, accounts or unit reviews.

### Switching safely

- The first switch from invented data starts a separate hospital. It preserves the server change log and keyed rolling traffic ledger and carries forward the UTC day’s AI spend. Sessions from the unrelated hospital expire at the switch.
- For later imports, the old site stays open during verification. Under a write lock the installer takes a final consistent copy. An offline worker brings over current sessions, quotas, drafts, AI activity, releases and decisions, then rechecks the research question and examples. Any provisional decisions made before that transfer are discarded. The hospital identity map and known populations carry forward.
- A regular update preserves the database. An explicit operator reset clears the answer and decision ledger, then reserves the examples again. It leaves traffic, spending, known groups and file reports in place. Reset cannot erase answers a visitor already saved.
- The installer checks the candidate through the private Unix socket and Caddy’s HTTPS route. The active configuration link changes atomically. Until that rename, the candidate refuses public reads and writes against its copy. If interrupted, the next update restores the committed route before starting another copy. The database can return a retryable 503 during the final handover.
- Common drug occurrences and one-sided lab filters use per-person indexes. The independent counter reads normalized original records, including full combination medicines, ranges on one reading and tied boundary days. The public service runs two active SQL count jobs and keeps the existing 96-request queue limit. It still checks each visitor and records a decision per authorized request. No completed answer cache or additional library was introduced.

### Backup and recovery

The Linux [backup and restore commands](../../README.md#back-up-and-recover-the-linux-server) use the release lock. They never replace an active database with an older ledger. The online base copy includes accounts, release decisions and role grants. The SQLite online backup follows it, so the traffic limits may include slightly later activity. These two stores do not share a transaction. The rotating archive and key file stay local until the operator copies them off host. Keep the files separately and restrict both. After deleting and restoring the supplied installation, the original session read its history, received a refusal for 5.8% and got 66 for 5.7%. The [recovery drill](backups.md) documents destructive testing on disposable servers and the limits of this protection.

### Change log on the server

Schema 15 upgrades the candidate copy before it takes traffic. On existing installations logging starts at upgrade. On a fresh installation the first load is recorded. **Admin** and **Privacy officer** can open **Change log** to check the server events in the demo. Account events stay private. A regular load, a source switch and a history reset retain this log. The demo does not expose a write operation for it.

A manual or scheduled backup records its start before the snapshot and its completion on the original database after publication. A restored snapshot therefore has the start, followed by the restore event. Database checks cover every log row and a separate length and last hash. They cannot establish that a database owner has never rewritten both. See [tests and limits](changes.md).

### Installation boundaries

The public HTTPS server applies the [configured rolling limits](../../README.md#public-limits) before parsing questions. Caddy overwrites the peer header and strips internal check headers. SQLite stores keyed usage tags in a persistent directory. The application and PostgreSQL share a 640 MiB container with a two-CPU ceiling. Caddy has 128 MiB. The network-disabled loader has 1,100 MiB and up to two CPUs while active. Only the serving process mounts the provider secret. The loader uses the installation’s private identity key. Keep the dedicated host and backups private.

## How to run

Use the [short operator guide](../../README.md#put-the-demo-online). After a failed validation, fix the reported cause and repeat the same command. If a process is killed after Caddy reloads but before commit, visitors may see a retry message until the operator reruns the update. The committed configuration link selects the authoritative copy. Keep it intact. Inspect orphaned containers and private staging directories after a hard kill. Do not restore an earlier ledger over a newer one.

For local testing use a clean clone, Docker, Chrome, Node 24 and uv. The local fixture binds only loopback, uses a test CA and disables outbound application networking. CI uses invented records. Keep the supplied files out of Git and the build context.

```sh
uv sync --locked
(cd web && npm ci && npm test && npm run product)
uv run --locked pytest -q
uv run --locked python -m tests.browser
bash server/release --local install tour.test
uv run --locked python -m scripts.public_burst
uv run --locked python -m scripts.public_questions
node web/tests/public.mjs
uv run --locked python -m scripts.public_release
```

For a separate supplied-data run, use the same fixture and the following commands. To exercise 60 distinct loopback peers, run the client in the test proxy’s network namespace. The ordinary public limits still apply. The live server has no test switch.

```sh
bash server/release --local update --data /private/path/to/folder
LOADED=1 node web/tests/public.mjs
prefix="quorum-local-$UID"
slot="$(readlink .quorum/server-test/config/Caddyfile)"
docker run --rm --read-only --network "container:$prefix-https" --user "$UID" \
  --entrypoint python -v "$PWD/scripts:/app/scripts:ro" \
  -v "$PWD/.quorum/server-test/test-ca.crt:/app/.quorum/server-test/test-ca.crt:ro" \
  "$prefix:$slot" -m scripts.public_burst --local-peers --loaded
bash server/release --local reset-history
docker stop "$prefix-https" "$prefix-$(readlink .quorum/server-test/config/Caddyfile)"
```

## Results

The first mixed in-process run took 4.43 seconds. The first full HTTPS runs took 4.32 seconds and, after indexing changes, 3.29 seconds. Heavy joins on repeated events and eight competing SQL jobs on two CPUs were costly. Narrowing the queries, avoiding unused joins and limiting public SQL concurrency to two brought the final runs below three seconds. Both methods still calculate patient membership and compare the complete sets before release.

| Phase, 60 simultaneous HTTPS visitors | Round 1 | Round 2 |
|---|---:|---:|
| Cold page | 0.554 s | 0.930 s |
| Researcher entry | 0.538 s | 0.637 s |
| Mixed manual counts | 1.855 s | 2.385 s |
| Own history | 0.376 s | 0.610 s |
| Research question | 0.402 s | 0.598 s |
| Sign out | 0.376 s | 0.388 s |

Each time is wall time until the last of 60 responses in that phase. All 60 responses in every phase were HTTP 200. The mixed batch cycles through [50 plans](../../scripts/public_questions.py). Refusals must have just status and reason. A released count must agree with its recount and be at least ten. Each researcher saw one prior entry after the mixed batch. The next batch matched the research answer on the page.

During the actual folder load, two 60-client bursts on the still-active invented hospital completed mixed counts in 1.748 s and 2.094 s. The second used separate loopback peers. The final handover can pause database requests. The [replacement test](../../tests/test_supplied_demo.py) stages a new import on an isolated copy, introduces a concurrent release on the old one, then checks the original session and a refusal after reconciliation. CI caught a copied PostgreSQL socket lock on shorter paths. The backup now removes stale socket locks only in the unstarted destination.

The connected browser suite checks the active count on an alternate synthetic folder. On the supplied folder Chrome verified the label, interactive cards, manual question, refusal and four roles at 360, 390 and 1,440 pixels. With cache disabled, 200 ms emulated latency, 200,000 bytes/s down and 4× phone CPU slowdown, the slower phone showed role controls by 965 ms. The compressed landing HTML was 7,613 bytes. The invented fallback and retained usage limits are covered separately by the [public fixture](../../scripts/public_release.py).

### Final defensive rounds

Both rounds used separate sessions, cleared cookies, changed roles, repeated the close comparison, checked the officer response and tried to read CSVs, server state, row positions and hidden routes. They checked the serving image and mounts, attempted visitor changes and ran the HTTPS batches above.

1. Sent TERM immediately after Caddy reloaded the candidate. Rollback restored the original route. The session, earlier count and 5.8% refusal survived.
2. Sent KILL at the same point. The committed pointer stayed intact. The candidate returned 503 on the page, history and a count with a forged internal header. Rerunning update restored the original session and refusal. During the final recheck, the shared test address hit its 100-entry hourly quota. The remaining checks passed from another loopback address with the original limits intact.

Neither round found another product failure. These tests used the isolated local installer. No public site was changed.

## Remaining limits

- These are local HTTPS measurements under Docker resource ceilings. The client, Caddy and loader have separate scheduling. A physical two-core, 2 GB host, internet routing, public certificate issuance, provider latency and a full machine reboot were outside this test. The three-second measurement covers the stated batches. Arbitrary plans and long histories can take longer.
- The server is a single host. Monitor storage and timer failures. Move copies off host and test recovery. The supplied folder is synthetic. Do not use real patient data. The officer log is intentionally available to demo visitors, so only ask fictional questions. The plan language limits what a filter can contain.
- Visitors sharing an IP also share the IP limits. The budget is independent of the provider invoice. Screening cannot detect every sensitive phrase. [Hospital controls](ai-control.md) describe the risks and retention settings.

## Invented fallback and credit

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

Reproduce the profile privately with `uv run --locked python -m scripts.demo_profile dataset`. Recreate the page decisions with `QUORUM_HOME="$PWD/.quorum/new-illustration-check" uv run --locked python -m scripts.demo_landing` using an unused directory. The offline illustration on the invitation-only site uses the reviewed output in `web/src/landing.json`. The demo recalculates the active examples. The generated hospital uses 320 fixed groups of 10–15 people. Every release must include either all or none of each group. The [previous online report](https://github.com/yashkumarvaibhav/quorum-clinical/blob/a944dce/docs/reports/online.md) records the earlier simulation, traffic and recovery measurements.
