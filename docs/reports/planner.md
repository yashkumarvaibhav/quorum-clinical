# Plain-language research plans

This is the original implementation report. [Planner repairs and evaluation](planner-repair.md) supersedes the screening, context, timeout, demo and retention details below.

## Progress

The four-tool planner feeds the existing editable form. The count engine and disclosure rules are unchanged. Verification uses invented records, scripted tool calls and fake HTTP responses. No deployment or live model requests.

## Changes

A user can ask a group question without knowing a code. “High” has no single threshold in the question, so the planner can ask for a definition. For the live walkthrough, start with [the four tools](../../quorum/planner.py), then follow [one request per step](../../quorum/drafts.py) and [the database transitions](../../quorum/drafts.sql).

1. A signed-in researcher submits a question. A local allowlist accepts group vocabulary, reviewed clinical names and bounded numeric syntax. Unsupported wording and possible personal lookups go to the form before any provider call. Replies have the same screen, without requiring a group phrase. The shared demo accounts cannot start or retrieve AI drafts.
2. Postgres starts a private draft in **thinking**. Each browser tab follows a random draft link. Every database call checks the session, role, account and hospital. A revision check and pending flag let only one request claim a step. HTTP runs after the transaction commits.
3. The planner can search reviewed terms, check a typed plan, request clarification from a fixed list of topics or decline. One step is a single model attempt, possibly containing parallel vocabulary lookups. Only the normalized question including clarifications and reviewed matches accompany the fixed instructions and tool definitions. No assistant prose, internal errors, prior decisions, counts, identities or clinical rows enter the request. The browser shows search matches and fixed status messages. No private model reasoning is displayed.
4. **Needs your answer** pauses the active timer. **Ready** requires a valid Plan and every selector to have appeared in search with the same kind and term. Numeric lab thresholds must appear in the question or a reply. A checked plan drops the question text. Ready drafts reopen in the form and remain editable. A reload discards unsent edits. **Gave up** leads to the manual form, including after an expired in-flight claim. The next access checks the deadline. No background worker restarts a possibly billed request.
5. **Run count** submits the reviewed filters to the existing question endpoint. A draft ID requires an unused, ready draft owned by this researcher. Consumption and the existing decision share one transaction. A second submission of that draft cannot count again. A new manual question or an explicit edit of an earlier answer still follows the original engine rules.

HTTPX is the only added direct dependency. It supports cancellable requests with bounded response reads, no environment proxy, and a fake transport for adapter tests. No provider SDK or orchestration framework is required.

## Run

Follow [normal startup and the question walkthrough](../../README.md#ask-in-plain-language). The three server environment settings are listed in [the example](../../.env.example). The application skips unconfigured services and moves forward after provider failures. An intentional decline goes straight to the form.

Each draft gets six attempts across all providers, three follow-ups and 20 seconds of active work. Each individual call gets at most seven seconds within that window. Each researcher gets 30 starts per UTC day. The database shares a $1 daily and $5 lifetime allowance across all hospitals. The ledger accounts for the recorded $0.04 of preliminary trials on December 27 UTC. Keep a single persistent ledger for the installation.

Before sending, reserve $0.006 under a database lock. Cap the serialized request at 24,000 ASCII bytes and the response at 768 completion tokens. The reservation covers up to 30,000 input tokens including framing at the configured rates. Reconcile reported usage in whole microdollars rounded up. On timeout, missing usage or an interrupted worker, retain the reservation. Insufficient headroom sends the researcher to the form early.

The rates used per million input and output tokens are $0.125 and $0.50 for [OpenAI GPT-6 Luna](https://developers.openai.com/api/docs/models/gpt-6-luna) using the cache-write ceiling, $0.07 and $0.35 for [Meta Muse Ember 1.1](https://research.meta.ai/blog/muse-ember-1-1) and $0.17 and $0.71 for [Groq GPT-OSS 120B](https://console.groq.com/docs/model/openai/gpt-oss-120b). Recheck rates and provider account limits before changing models. The ledger cannot track separate installations, outside key use or provider price changes.

## Verification

```sh
uv run --locked pytest -q
uv run --locked ruff check quorum tests
uv run --locked ruff format --check quorum tests
(cd web && npm ci && npm test && npm run product)
uv run --locked python -m tests.browser
```

All 10 focused planner tests and 13 web unit tests passed locally. The packaged browser checks passed at 360, 390, 768, 1440 and 1920 pixels, including the new flow at 360 pixels. Ruff and the TypeScript build passed.

The planner tests compare both private ledgers before and after review, race two replies, reopen drafts through another server, deny other accounts, and test duplicate Run. They exercise every limit, timeout, malformed responses, quota errors, unknown tools, missing keys, incorrect units, invented cutoffs and name checks on both entry paths. The browser test uses a fake service and checks clarification, reload, Enter in a threshold field, one explicit Run, and automatic return to the form after a service failure.

A separate local replay of the 24 trial cases accepted all 20 expected plans after scripted searches and clarifications and stopped the other four at the local screen. The replay used the expected plans as fake model output. It measures compatibility only. Live accuracy and latency were not measured here.

## Remaining work

The vocabulary screen can reject legitimate paraphrases, and words can double as names. It cannot certify free text as anonymous. Use only invented questions. Unsupported wording belongs in the manual form. A valid plan can still misinterpret timing, units, a threshold or the intended group. Review every filter. Unfinished drafts can retain screened text. Define retention and provider data-handling requirements before extending use beyond this synthetic exercise. Existing pairwise disclosure limits still apply.
