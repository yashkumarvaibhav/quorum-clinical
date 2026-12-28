# Hospital control of AI

## Progress

The existing draft and account code had hospital isolation, an evaluation quota and a shared spending ledger. It selected a provider by available credentials. A spend entry could not establish what was sent. Consumption cleared successful drafts, while abandoned and failed ones could keep text indefinitely.

Implemented a hospital policy and one audited sender, followed by the role pages, retention checks and adversarial review. All project research, tests, generated samples and temporary work for this step stayed inside this repository. Earlier independent audits and their questions were excluded from evaluation.

## Changes

- Normal hospitals start off. The demo has a separate preapproved OpenAI route. No key means no request. There is no provider search or automatic retry on the network path.
- The server operator establishes credentials and the trusted hospital base URL. Administrators register connections. Only an officer can activate one or shorten retention. A changed connection loses approval. A stale browser cannot substitute new connection details into a saved decision. Emergency stop works even from an older tab.
- Draft creation binds the hospital, realm, owner, version and demo session. The sender validates the destination and external wording, serializes once and commits the exact body before starting HTTP. A new database check at body handoff verifies session, owner, draft, revision, expiry and current approval. A policy change can win while a connection opens. The shared lock covers handing the bytes to the transport. A stop waits for a handoff already in progress. The model response is outside that lock. Headers and credentials are excluded from receipts. An interrupted attempt can remain unconfirmed. A timeout does not prove non-delivery.
- Hospital AI accepts unfamiliar language through an OpenAI-compatible chat completions endpoint. The application keeps its operation and size limits, evidence checks and explicit run step. Outside and demo requests use the closed vocabulary on questions, replies and final text. Suggestions are local. The researcher sees the full proposed edit before accepting. No patient-name index was added.
- Researchers can open their own request bodies. Officers can see who used which destination and open texts in their hospital. Each opening records the reader and time before returning text. Shared demo accounts cannot inspect another visitor's text. The browser closes displayed request text after one minute or earlier at known expiry.
- Draft data is emptied after successful consumption or by the deadline. Configurable limits are 1–24 hours for drafts and 1–168 hours for outgoing text. Expired text is inaccessible immediately. Startup and one-minute sweeps clear database fields and record last success. Shorter limits also shorten existing lifetimes. Increasing a limit cannot revive content. Existing drafts without a verifiable policy version are cleared on installation. The spending ledger and separate disclosure protections survive.
- No new runtime dependency. PostgreSQL, HTTPX and the existing web build handle enforcement, transport and display. Playwright uses simulated responses for browser coverage.

## Run

After loading synthetic data, run `uv run quorum-api --demo`. A normal installation uses `uv run quorum-api`. For server configuration and upgrades see [the setup instructions](../../README.md#ask-in-plain-language). In a normal hospital use **Connections** as admin, **AI permissions** as officer and **View AI activity** as researcher. **AI activity** is separate from the count decision log.

```sh
uv run --locked ruff check quorum tests scripts/planner*.py
uv run --locked ruff format --check quorum tests scripts/planner*.py
uv run --locked pytest -q
(cd web && npm ci && npm test && npm run product)
uv run --locked python -m tests.browser
```

The optional paid replay is `uv run --locked python -m scripts.planner_eval --live --independent` on a disposable loaded local installation with the demo key. Its cumulative ledger ceiling is configurable with `--ceiling-micros`. Treat these questions as seen from now on.

## Test results

The final local run passed 429 Python tests and 13 web unit tests. Ruff checks, the packaged web build, connected browser suite and repository checks passed.

### Independent wording

I fixed synthetic facts and canonical plans before requesting questions in separate writer calls. Writers received the facts, language and style instructions without the application prompt, vocabulary, implementation or examples. The supplied records and names were never used in writer or live evaluation requests. Writer requests used separate disposable hospital approvals. Unusable writer completions and service failures were charged conservatively. The temporary writer harness selected a separately registered and approved service for replacement batches. Production dispatch never does that.

I used the signed-in demo draft API and compared the first ready plan after canonicalizing defaults, numeric strings and event order. One explicit proposed rewrite was allowed as a second try. Stops, unresolved questions, wrong plans and requests requiring further action counted as failures. There was no count submission or second model attempt to rescue an incorrect interpretation.

| Set | First try correct | Correct after rewrite | Wrong ready | Stopped | Within two tries |
|---|---:|---:|---:|---:|---:|
| Initial challenge | 105 | 5 | 2 | 8 | 110/120 (91.7%) |
| Fresh evaluation | 87 | 0 | 0 | 10 | 87/97 (89.7%) |

The initial writers were gpt-6-luna (110) and openai/gpt-oss-120b (10). The fresh writer was an independent gpt-6-luna call per batch, the same model family as the planner. Three duplicate or previously seen strings were excluded before scoring the 100 fresh candidates. The frozen evaluation input had SHA-256 `93421d94834456cb6880d5e217deeb0542a446cfc2f935614e935b8832fdc105`. [The replay fixture](../../tests/ai_language.jsonl) keeps just the questions, languages and expected plans.

English scored 77/77, Spanish 2/4, French 3/4, German 1/4, Portuguese 3/4 and requested Latin-script Hindi 1/4. One writer used a different script. I kept that miss. The 12 types of question included diagnoses, combinations, alternatives, exclusions, medicines, repeated prescriptions, thresholds, latest results, age bounds, order and time windows. This measures synthetic phrasing on supported operations. A hospital model's quality and real human language coverage remain unmeasured.

Estimated total spend was **$0.111131** using application token rates and full reservations for unresolved calls. This includes writer attempts and both evaluations. It is not a provider invoice.

### What broke and what changed

- A suggested omission removed a German latest-result qualifier. A French feminine plural lost the sex criterion. Added reviewed phrasing and stopped suggesting deletion of unknown words inside criteria. A separate rewrite conflict truncated a grant-application phrase. Replaced it as a whole. Unsafe edits ask for rephrasing.
- Single words could pass as names in a subject, an aside, a reply or after a diagnosis. Checked the supplied synthetic first, last and maiden fields and full names locally. Tested candidate words accepted by tokenization across 16 placements and then new punctuation, qualifier and reply positions. Tightened grammatical checks. The final repeat of these probes found no accepted name in the tested positions. Common language can still be ambiguous.
- A role check at draft creation alone would leave a window for a changed approval. Paused a simulated connection, turned AI off and saw zero body bytes written. Also checked version changes across follow-ups, stale approvals, provider redirects and failed receipt writes.
- A stale officer tab could fail to stop dispatch after another change. Added a dedicated stop that preserves current retention. A startup test caught a race with expired contents still present. Moved the initial sweep before serving.
- A loopback HTTP stub received arbitrary multilingual hospital wording at a custom path, with only the internal credential. The exact body matched the recorded bytes. Changing the model invalidated the next reply. Further attempts covered forged modes, name variants, cross-hospital access, demo isolation, simultaneous duplicate steps and expired sessions.
- Final round one tried to extend already-shortened lifetimes, reopen another researcher's receipt, revive a stale draft, bypass hour bounds and misroute the replay command. Final round two simulated an ambiguous timeout with all keys present, a repeated revision, swapped drafts, seven forged step fields and demo-admin mutation. Both rounds found no new failure.
- The no-key command smoke test served the demo, refused AI and released a supported manual count on invented data. Browser tests passed at 360, 390, 768, 1440 and 1920 pixels. Reviewed phone and desktop screenshots for all four roles, including connections, permissions, receipts, corrections, history, imports, unit review, members and count decisions.

## Remaining work and limits

An approved internal URL is a server trust decision. A URL cannot prove that the upstream service, telemetry or proxies stay inside. Enforce network restrictions and review any provider's retention separately. The application clears live PostgreSQL content, not independent backups, database logs, browser copies or provider storage. Cleanup pauses while the server is stopped. Normal identity administrators can appoint other officers, so hospitals requiring independent appointment control must govern that process too.

The screen cannot prove anonymity of all possible free text or rule out deliberate encoding in valid clinical criteria. Use off or genuinely isolated internal AI when external disclosure is unacceptable. No symbolic representation, local model download, production deployment or 8 GB hardware benchmark was added.
