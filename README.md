<div align="center">

**[Open the live site](https://quorum.yashkumarvaibhav.in)** &nbsp;·&nbsp; [Watch the demo](https://drive.google.com/file/d/1GFhHPnbjNbmKbphl09tOcyY3uB2LpNs9/view) &nbsp;·&nbsp; [Run it yourself](#run-it-yourself) &nbsp;·&nbsp; [How it works](#how-it-works) &nbsp;·&nbsp; [What we added](#what-we-added)

# Quorum

### A count, never a name.

Ask about patient data in plain English. Quorum counts the patients and never shows who they are.

Built solo in 24 hours for the **Dumroo Hackathon 2026**, Problem 3: Mini Clinical Data Platform.

[![Checks](https://github.com/yashkumarvaibhav/quorum-clinical/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/yashkumarvaibhav/quorum-clinical/actions/workflows/ci.yml)
![Windows, macOS, Linux](https://img.shields.io/badge/runs_on-Windows_·_macOS_·_Linux-0047ff)
![Python, FastAPI](https://img.shields.io/badge/Python-FastAPI-0b1a4a)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-0b1a4a)
![React, TypeScript](https://img.shields.io/badge/React-TypeScript-0b1a4a)

<img src="docs/pictures/demo.gif" width="860" alt="HbA1c above 5.7 percent gives 66 patients. Another visitor asks for 5.8 percent and Quorum refuses, because both numbers together would give a few people away.">

### Watch the demo · 5:20

https://github.com/user-attachments/assets/3379178f-f6d6-4984-88eb-22aab76d8adb

</div>

> **The research question:** How many patients with type 2 diabetes were at least 18 when they first started metformin and had HbA1c above 5.7% on a later day? &nbsp;**66.**
>
> Change one digit to 5.8%, and Quorum says no. With both numbers, someone could find out something about just a few people.

## Run it yourself

One command loads a folder, answers the research question and opens the website on your own computer:

```sh
uv run quorum --data /path/to/folder --open
```

<p align="center"><img src="docs/pictures/run.gif" width="760" alt="One command loads the folder, shows the research question with 66, offers to skip the AI key and opens the website on localhost"></p>

On **Windows, macOS or Linux**, install [uv](https://docs.astral.sh/uv/) and run from this checkout as a regular user. Point to the four synthetic CSVs. In PowerShell, for example, use `uv run quorum --data "C:\Sample data" --open`. Quorum uses Python 3.11–3.13. uv can install Python and the dependencies on the first run, including local PostgreSQL. The website is bundled.

The terminal shows the research question and answer and prints the local address. If a browser doesn’t open, follow that address. If port 8080 is busy, add `--port 0` for a free port. Keep the terminal open. Press **Ctrl+C** to stop. Running the same command again skips the import when the latest verified load still matches the files and settings. Omit `--open` for a full verification and terminal report only.

**Press Enter for the form**, or enter an OpenAI key at the hidden prompt for plain-language questions. Quorum keeps the key in memory for this run only. If model metadata access is restricted, the first screened question tests chat access. Scripts, CI and servers with `OPENAI_API_KEY` set skip the prompt.

Open **Researcher → Build a plan** and follow the [research question](#reviewer-demo). The supplied data gives **66**. Other folders give their own answers. Counts below ten stay hidden. Try 5.8% after 5.7% to see why Quorum withholds the next count. The [landing examples](docs/reports/online.md) and workspace use the same hospital.

Without a folder, `uv run quorum-api --demo` opens the last loaded local hospital or a clearly labelled invented hospital if none is loaded. The supplied synthetic records are credited to MITRE under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

## How it works

```mermaid
flowchart LR
    A[Four CSV files] --> B[Check every row<br>keep, remove or set aside<br>with a reason]
    B --> C[(PostgreSQL<br>made-up IDs<br>shifted dates)]
    Q[Question in<br>plain English] --> N{Names or<br>unknown words?}
    N -- yes --> X[Stays here,<br>nothing is sent]
    N -- no --> P[AI suggests filters<br>you check them]
    P --> K[Count twice,<br>two methods]
    C --> K
    K --> G{Fewer than 10 people,<br>or too close to an<br>earlier answer?}
    G -- yes --> R[Refused]
    G -- no --> O[66 patients]
    G --> L[Decision log for the<br>privacy officer]
```

The AI never sees a patient and never counts. It only turns the words of the question into filters, and a person checks them before anything is counted.

<table>
<tr>
<td width="50%"><img src="docs/pictures/loads.jpg" alt="Load history with kept, removed and set aside rows for each file"><br><strong>Every row is accounted for.</strong> 1,891,032 rows, each one kept, removed or set aside with a reason.</td>
<td width="50%"><img src="docs/pictures/plan.jpg" alt="The filters found in the question"><br><strong>You see what will be counted.</strong> Click a filter to see the words it came from.</td>
</tr>
<tr>
<td><img src="docs/pictures/decisions.jpg" alt="Decision log with a refused and an answered question"><br><strong>The privacy officer sees why.</strong> Which question was refused, and which earlier answer was too close.</td>
<td><img src="docs/pictures/dates.gif" alt="Slider that shifts both dates of an invented patient by the same number of days"><br><strong>Dates move together.</strong> The time in between stays the same, and so does the answer.</td>
</tr>
</table>

## What we added

<table>
<tr>
<td width="33%" valign="top"><strong>Remembers every answer</strong><br>Try 5.7% and 5.8% on the home page. Comparing the answers could expose a small group, so Quorum refuses the second count.</td>
<td width="34%" valign="top"><strong>Hospital control of AI</strong><br>The hospital can turn AI off, keep it in-house or choose an outside service. It sets what may be sent.</td>
<td width="33%" valign="top"><strong>Two independent counts</strong><br>Quorum checks every count twice. Both methods must find the same people.</td>
</tr>
<tr>
<td valign="top"><strong>Questions in your words</strong><br>Ask in plain language. Before you run the count, see which words led to each filter.</td>
<td valign="top"><strong>Four roles with undo</strong><br>Researchers count and privacy officers review decisions. Managers can undo unit corrections and admins can restore access.</td>
<td valign="top"><strong>Date shifting · Bonus</strong><br>We calculate age first, then shift each person’s dates together across all four files. The time between visits stays the same.</td>
</tr>
</table>

<table>
<tr>
<td width="50%"><img src="docs/pictures/units.jpg" alt="Unit review with a gap of 65.28 before and 0.67 after swapping the units"><br><strong>Swapped units, found in the data.</strong> 25,544 results look swapped. A person sees the evidence and decides.</td>
<td width="50%"><img src="docs/pictures/ai.jpg" alt="AI permissions with no AI or an outside service"><br><strong>The hospital decides about AI.</strong> Off, in-house or an approved service. Unknown words are never sent.</td>
</tr>
</table>

[Why we added AI controls](docs/reports/ai-control.md) · [How earlier answers affect privacy](docs/decisions.md#research-releases-across-loads)

## Put the demo online

**Linux only.** Use a dedicated two-core Ubuntu server with 2 GB RAM, Python 3.10+, systemd, Git, sudo and a DNS name pointing directly to it. Allow inbound TCP 80 and 443 and outbound HTTPS. Leave room on disk for the working database, private staging copies and Docker images.

1. As a regular user, clone the project. Replace the host and path below before running the installer. Keep the supplied folder **outside the checkout**, separate from the submission. The short-lived loader runs as UID 10001 and needs read access to the four CSVs and search access to their directory. Keep the containing parent directory private.

   ```sh
   git clone https://github.com/yashkumarvaibhav/quorum-clinical.git
   cd quorum-clinical
   ./server/quorum install counts.example.org --data /private/path/to/folder
   ```

2. Enter the server OpenAI key at the hidden prompt. Open the printed HTTPS address, check the source label and choose a role. Omit `--data` to start with the invented hospital.
3. On an existing installation, use one command from a clean, current `main` checkout for each operation.

   | Operator action | Command |
   |---|---|
   | Switch to the supplied folder or reload it | `./server/quorum update --data /private/path/to/folder` |
   | Update the code and keep the installed hospital and history | `./server/quorum update` |
   | Save a private copy now | `./server/quorum backup` |
   | Start fresh on the current hospital | `./server/quorum reset-history` |

**Reset clears the shared answer history for everyone.** It reserves the research question and page examples again. It keeps the known populations, load reports, traffic limits and AI spending. People may have saved past answers. Use reset only between independent synthetic demonstrations.

During import the prior installation serves visitors. A brief handover can return a retry message. Refresh open tabs after a switch. Moving from invented to supplied data starts a separate hospital and ends old sessions. Leave `/var/lib/quorum-public` private. Never expose PostgreSQL or serve the laptop API publicly. See [verification and recovery](docs/reports/online.md).

### Back up and recover the Linux server

Install, update and restore enable `quorum-backup.timer` at 02:15 server time. Run `sudo systemctl list-timers quorum-backup.timer` and check `sudo journalctl -u quorum-backup.service` for failures. The manual command prints a directory under `/var/lib/quorum-public/backups`. The seven newest completed copies stay there. Backups leave the site open. A second copy or a data load must wait and retry. The timer retries a failed run after 15 minutes.

**Copy both files off the server to separate private storage.** A local copy disappears with its disk. Keep `database.tar.gz` and its matching `identity.key` under separate access controls. Each has mode 0600. Together they allow linkage to the supplied data. The archive is compressed, not encrypted. It contains accounts, sessions, clinical records, answer history, traffic limits and any retained questions and AI receipts. Deleting live text does not erase an older copy. Protect and expire off-site copies too. The provider key, TLS certificates and input CSVs are excluded.

To recover, use a clean checkout on an empty Linux server for the same DNS name. Bring the two trusted files together temporarily in a private directory, keep mode 0600 and run `./server/quorum restore /private/recovered-pair`. Enter the provider key again at the hidden prompt. Caddy obtains a new certificate. Quorum checks the pair and the database, upgrades the private copy and checks the site. It refuses to replace an existing installation. Use the newest trustworthy copy. Answers released after the snapshot are missing and could affect disclosure protection. Reconcile that gap before reopening access. See the [recovery drill](docs/reports/backups.md).

### Public limits

Edit [quorum/limits.json](quorum/limits.json) in the source, commit and push, then use the update command. Only the public server applies the traffic limits. Each IP shares the following rolling windows across roles, browsers, cookies, restarts and updates. IPv4 uses the individual address and IPv6 uses the /64 prefix to cover temporary addresses.

| Action | Per IP in 1 hour | In 24 hours | In 7 days | Per visitor |
|---|---:|---:|---:|---|
| AI questions and clarification replies | 40 | 100 | 300 | 30 in 24 hours |
| Run count | 300 | 1,000 | 3,000 | 100 in 1 hour |
| Sign-ins and role entries | 100 | 300 | 1,000 | Shared IP limit |
| All requests including HTML and assets | 5,000 | 20,000 | 60,000 | Shared IP limit |

The burst limit is **500 requests per IP in 10 seconds**. A full office of 20 can share two AI questions and 15 counts each in one hour if divided evenly. Quorum shows the limiting window and the retry time in the visitor’s time zone. The API also returns a UTC timestamp. The form works after the AI limit. The shared model budget is **$1 per UTC day** at the configured rates. A request must fit the remaining reservation before sending. See [measurements, recovery checks and limitations](docs/reports/online.md).

## Run

For a review using your own synthetic files, load the folder below and run `uv run quorum-api --demo`. For invitation-only access see [normal startup](#normal-startup).

```sh
uv run quorum --data /path/to/folder
```

The folder must contain patients.csv, conditions.csv, medications.csv and observations.csv with the supplied headers. Keep the folder unchanged during a run. The private operator report starts with the verified answer if at least ten people qualify. If disclosure would put a small group at risk, the report explains why researchers cannot see that answer. Counts by file, outcome and rule follow. The answer includes the number of HbA1c rows held across the input. During the load, stderr shows the current phase, periodic progress and a first example of each correction or review issue with physical file location. No input value is printed. A nonzero exit means publication was not confirmed. See [alternate-folder validation](docs/reports/portability.md) for the supported units, ranges and evidence rules.

**Upgrading the count engine** requires a fresh load of each hospital with its existing home and key. Stop the API, run `uv run quorum --data /path/to/folder` with the usual hospital option, then restart the API. Provisioning alone cannot rebuild the clinical projection. The release ledger stays in place.

The embedded database stops after use. Linux and macOS use a Unix socket and `~/.local/share/quorum`. Windows uses authenticated loopback and `%LOCALAPPDATA%\Quorum` on local NTFS. Keep the whole folder private, including `database.conf`. For a separate run, set `QUORUM_HOME` to a new folder and let Quorum create it. A shared drive without Windows access controls cannot protect the key. Set DATABASE_URL in the environment to use an existing PostgreSQL database instead. Use a dedicated, trusted database and a loader role able to create a schema, tables, views and temporary tables. The loader owns the private schema. Do not give that role to researchers. No .env file is read automatically.

Use `--hospital UUID` with a different operator-assigned UUID for each hospital. Omitting it uses one local demonstration namespace. Each changed load replaces that hospital's current rows. Load reports, logical row positions, review decisions and the release ledger survive replacement. Never reuse a namespace for unrelated sources. An operator can load any hospital. Application accounts and sessions belong to one hospital.

A local 32-byte secret is created in QUORUM_HOME/identity.key with owner-only permissions. QUORUM_KEY_FILE can instead point to a pre-provisioned private file containing exactly 32 random bytes. Keep it separate from the database and its backups. All loaders for one hospital must use the same key. Losing the key or private identity map breaks continuity. A different key fails closed for an existing hospital.

Dates shift by default. Use a separate private home for verification without shifting to avoid replacing the shifted snapshot. Unset DATABASE_URL when using a second local home.

```sh
QUORUM_HOME="$(mktemp -d)" uv run quorum --data /path/to/folder --no-shift
```

## Check with invented data only

<table>
<tr>
<td width="50%"><img src="docs/pictures/badinputs.jpg" alt="Bad input checks with their result"><br><strong>Bad input checks run with every load.</strong> Kept, set aside, removed or stopped, always with the reason.</td>
<td width="50%"><img src="docs/pictures/terminal.jpg" alt="Terminal output with file, line and column of each fault"><br><strong>A broken folder.</strong> Quorum names the file, the line and the column.</td>
</tr>
</table>

The small test files are invented and follow the layout, codes and units of the supplied files. We looked up drug names and unit conversions on public medical sites.

```sh
uv sync --locked
uv run pytest -q
uv run python -m tests.generate fixtures-generated
QUORUM_HOME="$(mktemp -d)" uv run quorum --data fixtures-generated
bash scripts/check-repo.sh
```

The generator writes four CSVs into the requested fixture directory. Use an empty directory. Run tests without the supplied dataset. See [data decisions](docs/decisions.md), [exploration](docs/exploration.md), [verification report](docs/reports/data.md) and [traceability](docs/TRACEABILITY.md).

## Local count API

After a load or upgrade, run one command to start PostgreSQL, the loopback API and the browser interface. The Python package includes the built interface and offline API docs. No Node installation is needed to run it. Reload the original folder once when upgrading an older database, keeping its private home and key.

### Operating the API

Open [service health](http://127.0.0.1:8080/health) locally or request JSON with `curl -i http://127.0.0.1:8080/health`. A ready service returns 200. A failed readiness check returns 503. The separate `/health/live` endpoint only checks the process. Health shows the installed and expected schema, projection revision, draft format, database access, cleanup freshness, current load and last AI transport outcome. AI is optional. The probe makes no model request. Keep both probes on loopback.

Stop older writers before upgrading and preserve the private home, database and matching identity key. With the bundled PostgreSQL installation, starting the local API or running the loader upgrades an older schema. The Linux server upgrades its staged copy during update or restore. With external PostgreSQL, use the operator connection and `uv run quorum-api --provision` for each hospital before restarting restricted services. An old counting projection still requires a reload with the original options. Use PostgreSQL 14 or newer for the parity aggregate, with 16 used locally. Keep external deployment logs free of bodies, headers, identities and query strings.

See [capacity and operations](docs/reports/capacity.md) for burst timings, failure handling, event meanings and reproduction.

### Reviewer demo

<p align="center"><img src="docs/pictures/landing.jpg" width="760" alt="The start page with one-click demo roles"></p>

```sh
uv run quorum-api --demo
```

The home page uses the same synthetic hospital as the workspace. Move the HbA1c slider one step to 5.8% and try changing the second count. Neither action sends a research question. Select **Try the demo**, then **Researcher** to use the loaded files.

To build the question from scratch, choose **Build a plan**. Search for **metformin** and select the first result for all matching products. Enter **18** for age at first use. Add **type 2 diabetes** and **HbA1c**, select **above**, enter **5.7** and choose **On a later calendar day**. Select **Run count**. You can also pick the first example and choose **Review plan**. The question box recognizes a limited set of phrases locally.

Use the arrow keys and Enter to select search results. Try **high blood pressure**, **heart attack**, **sugar** or **BMI**. Check the suggested concept and unit before selecting one. Choose **between** for two bounds on one reading. Use **Which result** to compare the first or latest usable day inside the selected window. Every usable reading tied on that day must pass. Open **More options** for exclusions, alternatives, repeat records, distinct days or time limits. The first medicine sets the date for age and timing. Choose **Any date** under its options to include undated prescriptions. For a diagnosis or test as the starting date, select it before adding a medicine and open its options.

Edit the HbA1c threshold to 5.8 and run again. Check **Earlier questions**, sign out and choose **Privacy officer**. For a close comparison the officer can see the earlier visible question or a known group. Refused totals and exact differences stay hidden. See [the walkthrough and checks](docs/reports/product-pages.md).

Use an isolated private home for reviewer sessions. Each demo researcher sees the questions from their own signed-in session. All visitors share the hospital’s release history. The officer sees the time, filters, decision and reason across visits. Visitor names, typed questions and refused counts stay hidden. **Data manager** opens the verified file reports. Pick a load and select a file for aggregate rule counts. The private laptop installation with a loaded folder can also show logical row numbers. **Unit review** explains which panels qualify and **Bad inputs** shows checks run alongside that load in isolation. **Admin** lists the shared demo accounts. Account and unit changes require normal sign-in. The public picker cannot grant those permissions or show row positions.

### Normal startup

On a fresh installation, after loading, the trusted operator runs the first command once with the designated administrator present. Use a fictional address and a unique password of at least 15 characters for this synthetic project. Enter it at the private terminal prompts. There is no public registration, default administrator or reset through bootstrap.

```sh
uv run quorum-api --bootstrap
uv run quorum-api
```

Thereafter only the second command is needed. It opens [Quorum](http://127.0.0.1:8080/) without the demo route. Pass `--no-browser` on a headless machine or `--port` to change the port. Use the same `--hospital UUID` as the loader for a named hospital.

After signing in as the administrator, choose **Invite member** in **Members** and select **Data manager**. Give the code privately to the verified recipient. They can use **Use an invitation** in a separate browser profile. **Manage** lets you reissue pending codes, change an active member's role, block access or restore it. A role change ends existing sessions. Administrators cannot block or demote themselves.

As a data manager, select **Unit review**. Review the eligible count and both gaps before approving. Reopen this page to reverse the decision. A researcher can search **total protein**, select the serum or plasma test and compare values in g/dL. The same privacy rules apply across both decisions. See [the operations report](docs/reports/operations.md) for the limits and the procedure for synthetic demonstrations.

The [API docs](http://127.0.0.1:8080/docs) also support these actions on the same host in a signed-in browser.

- `GET /admin/members` lists the directory and `POST /admin/role` accepts the member email and new role.

- `POST /admin/invite` takes an email and one role from `researcher`, `manager`, `officer` or `admin`. For example, use `{"email":"analyst@example.test","role":"researcher"}`. Hand the one-time code privately to the verified recipient. They choose **Use an invitation**, set a password, then sign in. Invitations expire in 24 hours. A new invitation replaces a pending one. There is no automatic email.
- `POST /admin/block` takes `{"email":"analyst@example.test","blocked":true}`. Blocking revokes active sessions and pending invitations. Use false to restore access. Old sessions stay invalid. Administrators cannot block themselves.

Researchers can use the same docs to run `GET /search?q=insulin`, `POST /questions` or `GET /history`. The default example in the question endpoint runs the brief. Officers use `GET /decisions`. See [the engine guide](docs/reports/engine.md) for the plan language, [the product report](docs/reports/product.md) for verification and security limits, and [the disclosure policy](docs/decisions.md#known-populations) for known groups across loads.

### Change log

<p align="center"><img src="docs/pictures/changes.jpg" width="700" alt="Change log with backups, a restore and an upgrade, newest first, no gaps or edits detected"></p>

Choose **Admin** or **Privacy officer**, then **Change log**. The newest changes appear first, with the time in your time zone. Select **Refresh** to check again. In a private installation, invite another privacy officer and check the log from the first officer’s account. You can see who invited whom, even if an administrator later withdraws access. Researchers and managers cannot read this page or its `GET /changes` API. The demo’s read-only change log shows server operations only. It never lists private accounts or their changes.

Quorum records the first administrator, invitations and acceptance, role and access changes, AI connections and permissions, protein unit corrections and reversals, completed loads, answer-history resets, backups and restores. It distinguishes scheduled backups from manual ones. Operating-system actions identify the operator role, not the person at the keyboard. An upgrade starts the log at that point. It cannot reconstruct earlier changes. The separate **Decision log** explains count refusals.

**What the log protects.** Application logins have no permission to write, edit or delete log rows directly. Account and settings changes commit with their log entries. The log stores account references and fixed action details. The private page resolves account addresses from the directory. The log contains no patient records, questions, credentials, connection URLs or invitation codes. Neither a normal reload nor `reset-history` clears it.

**What it can detect.** Each entry includes a SHA-256 hash of its contents and the previous hash. Quorum checks the whole sequence, its length and its last hash when the page loads. An edit, a gap or a missing final entry triggers a warning. Quorum hides the affected log. Stop relying on it and compare a separately held trusted copy.

**Limits.** The chain and its last hash live in the same database. A database owner or a compromised host can rewrite the chain and its checkpoint, change account names, replace the code or roll back the whole database. This check only covers the log. It cannot detect every change to other tables. The backup contains the start of that backup. Completion is recorded on the running server after publication. Restoring an old snapshot loses later events. See the [change log checks](docs/reports/changes.md).

### Ask in plain language

<p align="center"><img src="docs/pictures/name.gif" width="560" alt="A question with a name is stopped before anything is sent"></p>

The manual builder works without any key. Fresh normal hospitals start with AI off. The local reviewer demo has its own read-only OpenAI approval. Use the `--open` prompt or set `OPENAI_API_KEY` in the server environment. A missing key never selects a different service. After loading, start the entire demo with `uv run quorum-api --demo`. Existing local installations install the policy functions on startup if absent. For an existing external database, stop the API and run `uv run quorum-api --provision` as operator for each hospital before restarting. Schema 14 uses draft format 6. The upgrade expires earlier approvals. Submit older questions again and review the new filters before counting.

1. The operator sets server credentials as needed. Outside connections use `OPENAI_API_KEY`, `META_MODEL_API_KEY` or `GROQ_API_KEY`. For hospital AI, set `QUORUM_INTERNAL_URL` to the trusted OpenAI-compatible HTTP(S) base, including the version path, for example `http://127.0.0.1:8001/v1`. An address ending in `/chat/completions` also works. Use `QUORUM_INTERNAL_KEY` only if required. Never put a credential in the URL. Verify network isolation, logging and retention at that service before treating it as internal.
2. An administrator opens **Connections** and registers the intended service. Enter the served model name for an internal connection. Replacing the active connection switches AI off.
3. A privacy officer opens **AI permissions** and saves one destination or **No AI**. The **Turn AI off** button stops pending sends. A request body already handed to the network cannot be recalled. There is no automatic switch to another provider. Draft text lives up to 24 hours and request bodies up to 168 hours. The officer can shorten both. Cleanup runs at startup and every minute while the server is running.
4. Researchers see the destination above their question. Outside services receive only screened wording. Review any proposed changes carefully. Only accepting a rewrite submits it for planning. Inside services accept unfamiliar wording, still subject to input size, operation, evidence and count checks. **View AI activity** opens your request history. Officers can inspect hospital activity. Opening exact text creates a separate entry. The shared demo restricts text to the originating researcher session.

See [AI controls and evaluation](docs/reports/ai-control.md) for trust assumptions, attack tests, costs and remaining risks.

Try “How many diabetics have a high HbA1c?” and select **Review plan**. Specify the definition you intend, for example “Type 2 diabetes and above 6 percent”. This is an example research filter. Check the diagnosis, test, comparison and unit before selecting **Run count**. A released answer can block similar questions across the hospital. Reloading the same draft link restores the last server state. Edits require explicit review as a separate manual plan. An incomplete draft cannot run.

Use synthetic group questions only. Outside planning checks questions and replies for personal details. [Local catalog search](docs/reports/strangers.md) sends nothing to a model. It may offer complete replacement questions. Choose one only if it preserves every criterion, including age, specimen, strength and timing. Selecting a replacement starts a new question without the original text.

With an outside service selected, Quorum can prepare a draft locally for an exact catalog question such as “How many women had a diagnosis of ACL injury?” This requires a positive count template with one or two distinct catalog entries. The server still checks the evidence. Extra conditions such as “after first aspirin” need the usual planning checks. Each screened question or reply can trigger at most one model call with approved wording and relevant clinical names. There is no automatic retry. For a complete disputed interpretation, check the displayed filters and select **Confirm these filters** or revise the question. Confirmation uses the saved proposal locally. Running a count is a separate action. The server checks the source evidence and converts supported units before review. Select an underlined filter to inspect its wording. “Taking metformin” includes any recorded prescription. “Currently” asks whether any recorded prescription should count. **Any recorded result** removes the need for a cutoff. Try “first systolic after the first lisinopril under 130” or “one HbA1c between 6 and 6.5”. Between includes both endpoints. “Strictly between” excludes both. See the [counting guide and limits](docs/reports/counting.md). See [planning, independent evaluation and limits](docs/reports/planner-language.md).

### Evaluate the planner with real services

After a local synthetic load, set the approved demo key in the environment and run this as the local operator.

```sh
uv run --locked python -m scripts.planner_eval --live
```

This **can spend money**. It provisions the existing local installation, runs 30 invented cases, and prints per-case timing and pass or failure. The live evaluator uses only the preapproved demo service. Use `--independent` to replay the separate 97-question synthetic set, which is now a regression fixture. For a named hospital append `--hospital UUID`. Use `--forty` for the original 40 questions, `--eighty` for both sets or `--styles` for all 120 direct questions. Compare OpenAI settings with `--effort low` or `--effort medium`. Evaluation alone allows 160 starts per UTC day. Researcher starts remain at 30. Both share the ordinary $1 daily and $5 total budget. Use `--ceiling-micros` for an additional cumulative ledger ceiling in millionths of a dollar. No question is run against the records. See [cases and scoring](scripts/planner_eval.py).

### External PostgreSQL

Use an isolated trusted cluster. Run the loader, `uv run quorum-api --provision` and first administrator bootstrap with the operator's DATABASE_URL and the same hospital. Arrange authentication separately for `quorum_reader_` and `quorum_auth_` followed by the hospital UUID in lowercase without hyphens. Give the API process QUORUM_API_DATABASE_URL and QUORUM_AUTH_DATABASE_URL for these respective logins on the same database. Keep operator credentials, key and database socket away from end users. External provisioning omits the demo login. The HTTP server is for loopback synthetic use only.

### Frontend development

Use Node 24 in web/ for development. Run `npm ci`, `npm test` and `npm run product` to rebuild the packaged assets in quorum/static/. From the repository root run `uv run --locked python -m tests.browser` with Chrome installed for the connected browser checks. The separate Vite design preview and its tests still use simulated data.

## Licence

The code is under the [MIT licence](LICENSE). The supplied synthetic records are not part of this repository. They are credited to MITRE under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
