# Quorum: specification

Quorum turns four raw patient files into one clean, private database and answers one kind of question: **how many patients match?** It answers only when at least 10 patients are in the group, shows how it understood the question, and checks every answer a second time.

A quorum is the smallest number that must be present before a decision counts.

## Users, roles and rights

Visitors see the landing page and the sign-in. Everyone else has exactly one role. No role can do everything: who asks questions doesn't set the limits, and who manages accounts doesn't see the questions.

| May | Researcher | Data manager | Privacy officer | Admin |
|---|---|---|---|---|
| Ask questions, see own questions and answers | yes | | | |
| Start a load, see the cleaning report and removed rows | | yes | read only | |
| Run the bad-input tests | | yes | read only | |
| See all questions and refusals, with who and when | | | yes | |
| Set the smallest group size (10 or more, never less) | | | yes | |
| Invite people, change roles, block accounts | | | | yes |
| AI services: order, on or off, spending limit, use | | | | yes |
| System state: version, database, last load | | | | yes |
| Own name and password | yes | yes | yes | yes |

| ID | Requirement | How it is checked |
|---|---|---|
| U-01 | Each route checks the role on the server. A missing right gives 403, no session gives 401 | test of every route with every role |
| U-02 | Rights are also set in the database: the account that answers questions can't change patient data | test |
| U-03 | Accounts come by invitation from an admin. The link works once and for 48 hours. On a laptop the link is shown on screen, no mail is sent | test |
| U-04 | Passwords: at least 12 characters, stored with Argon2id. Sessions are random tokens, stored hashed, in an `HttpOnly`, `Secure`, `SameSite=Lax` cookie, 8 hours. Signing out or blocking ends them at once | test |
| U-05 | After 5 wrong passwords in 15 minutes the account waits 15 minutes. The message is the same for unknown and known addresses | test |
| U-06 | The last admin can't be removed or blocked. Nobody changes their own role | test |
| U-07 | Sign-ins, role changes, loads, limit changes, questions and refusals go into a log that the app can only add to | test |
| U-08 | **Demo access:** with `QUORUM_DEMO=1` the sign-in page offers one button per role, no password. Demo accounts can't invite, block or change passwords, and see made-up patients only. Off by default | test |

## The question it must answer

How many patients with type 2 diabetes (SNOMED `44054006`, diagnosed on any date), aged 18 or over on the day of their first metformin (earliest `START`), had an HbA1c (LOINC `4548-4`) above 5.7 % on a later calendar day? Calendar dates are used as written in the files.

## Stack

Python 3.12, FastAPI, Postgres 16, React with TypeScript (Vite). `uv` runs everything. On a laptop Postgres starts by itself from the package `pixeltable-pgserver`. If `DATABASE_URL` is set, that database is used instead. The built web pages are part of the repo, so Node is needed only to change them.

```
quorum/
  cli.py  config.py  db.py
  ingest/    reading files, cleaning rules, loading
  privacy/   made-up IDs, minimum group size, related questions
  query/     plan, plan to SQL, catalogue of codes
  verify/    second calculation, row-by-row check
  ai/        question to plan: services in order, then fixed rules
  auth/      accounts, sessions, roles, log
  api/       FastAPI routes
  reference/ drugs.csv, labs.csv
web/         React source
testdata/    generator for made-up patients
tests/
```

## Requirements

### Run

| ID | Requirement | How it is checked |
|---|---|---|
| R-01 | `uv run quorum --data <folder>` loads the folder, prints the report and the answer to the question above, and starts the app on `http://localhost:8000`. No Docker, no key, no Node | clean clone |
| R-02 | `uv run quorum demo` does the same with made-up patients | clean clone |
| R-03 | Works on any folder with the same four files. No patient IDs, counts or answers in the code | test with a second made-up folder |
| R-04 | A missing file or column stops the load with a clear message. The previous database stays as it was | test |

### Load

| ID | Requirement | How it is checked |
|---|---|---|
| L-01 | All fields are read as text and checked explicitly | test |
| L-02 | For each file: rows in the file = rows kept + rows removed | assertion in the load, test |
| L-03 | Every removed row is recorded with file, line number, rule and reason, and the made-up patient ID if known. Never a real value | test |
| L-04 | Loading fills a new schema. It replaces the old one in one transaction, only after all checks pass | test with a failure in the middle |
| L-05 | Raw values are dropped after the load. They are not in the final database | test |

### Cleaning rules

Each rule reports how many rows it touched. **Removed** rows leave the data. **Set aside** rows stay in the database with a reason, but no answer uses them. **Noted** rows are used and counted in the report.

| ID | Rule | Effect |
|---|---|---|
| C-01 | The date is the calendar day as written, the first 10 characters. No time zone conversion | all rows |
| C-02 | A date that does not exist, lies in the future or lies before the patient's birth | removed |
| C-03 | A required field is blank: patient, code, start or date, value | removed |
| C-04 | The patient is not in `patients.csv` | removed |
| C-05 | The row is identical to an earlier row in all columns | removed, first one kept |
| C-06 | Same patient, test and time but another value | kept, noted. Both may be real |
| C-07 | The same patient ID twice with different details | later row removed |
| C-08 | An optional field is blank | stored as empty, noted |
| C-09 | A stop date before the start date | row kept, stop date emptied, noted |
| C-10 | An entry after the date of death | kept, noted |
| C-11 | Drug names become the generic ingredients in lower case, without strength, form or brand, combinations sorted by name (`acetaminophen / oxycodone`). `reference/drugs.csv` lists brands and packs. Names it doesn't know are cleaned by rule and noted | all medications |
| C-12 | One unit per test, from `reference/labs.csv`. Known conversions are applied (`[iU]/L` = `U/L`, HbA1c mmol/mol to %, glucose mmol/L to mg/dL) | converted |
| C-13 | A unit that can't be converted safely | set aside |
| C-14 | A value outside the possible range of the test in `labs.csv` | set aside |

Two cases in the supplied data need C-13. Globulin is labelled g/L, but its values (2.0 to 3.5) only make sense in g/dL. Kidney filtration (`33914-3`) comes in mL/min and in mL/min per 1.73 m², which are different measures. Quorum does not guess in either case.

### Privacy

| ID | Requirement | How it is checked |
|---|---|---|
| P-01 | Patient, encounter and payer IDs become made-up IDs with HMAC-SHA256 and a secret key. The same ID gives the same result in all files and in later runs with the same key | test |
| P-02 | The key is created on the first run in the user's config folder, or set with `QUORUM_KEY`. It is never in the repo, the output or the database | test |
| P-03 | Not stored at all: names, SSN, driver's licence, passport, address, city, county, ZIP, coordinates, birthplace. The made-up patient ID stands in for them | test on the schema |
| P-04 | After each load, all reports, messages and answers are searched for the original identifiers. One hit fails the load | test with a planted leak |
| P-05 | A group of fewer than 10 patients is refused. The answer says "fewer than 10" and never the number, also for 0 | test at 0, 9, 10 |
| P-06 | Refused when all patients except 1 to 9 match | test |
| P-07 | Refused when the group differs from an earlier answered group of the same person by 1 to 9 patients. Example in the supplied data: above 5.7 % gives 66, above 5.8 % gives 65 | test in both orders |
| P-08 | Answers never contain dates, IDs or single records | test on all routes |
| P-09 | The app reads with a database role that can't change patient data or see the load schema | test |

Limits to state openly: P-07 compares pairs of questions from one account. It doesn't stop three or more combined questions or several people working together. A refusal itself says that two groups are close. The database keeps exact dates because the question needs them, so it must be protected like patient data.

### Questions

| ID | Requirement | How it is checked |
|---|---|---|
| Q-01 | A question becomes a **plan** (below). Only our code turns a plan into SQL, with parameters. SQL from a model is never run | test |
| Q-02 | The plan is shown in plain words and can be changed before and after counting | screen |
| Q-03 | A question with a missing limit or an unclear term gets one question back, with choices | test set |
| Q-04 | A request for names, lists or one person is refused with the reason | test set |
| Q-05 | Each answer is calculated a second time in plain Python from the cleaned tables, without the SQL. The two patient groups must be the same, not only the totals. If not, no answer is shown | test with a planted SQL error |
| Q-06 | After each load, a row-by-row check compares the database with the raw files. It finds two swapped values even when the totals match | test with swapped values |

```json
{
  "anchor": {"type": "first_drug", "drug": "metformin"},
  "all": [
    {"type": "diagnosis", "code": "44054006", "when": "any"},
    {"type": "age", "op": ">=", "value": 18, "at": "anchor"},
    {"type": "lab", "code": "4548-4", "op": ">", "value": 5.7, "unit": "%", "when": "after_anchor"}
  ]
}
```

- `anchor` is optional: `first_drug` or `first_diagnosis`. With an anchor, only patients who have it can match.
- Conditions: `diagnosis`, `drug`, `lab`, `age`, `sex`. At most 6, all must be true. `"not": true` turns one around.
- `when`: `any`, `before_anchor`, `on_anchor`, `after_anchor`. After means a later calendar day.
- Operators: `>`, `>=`, `<`, `<=`. Codes, drugs and units must be in the catalogue. The catalogue lists only entries with at least 10 patients.

### AI

| ID | Requirement | How it is checked |
|---|---|---|
| A-01 | The model gets the question and the field names. Never patient rows, counts or IDs | test on the request |
| A-02 | Services are tried in the order of `QUORUM_AI_ORDER` (`groq`, `muse`, `openai`), each once, with a time limit of 5, 12 and 12 seconds. Then fixed rules without AI. The screen shows who read the question | test with fake services |
| A-03 | The reply must match the plan schema and the catalogue, otherwise the next service is tried | test |
| A-04 | A question has at most 300 characters. A question with an SSN or a patient ID in it is refused before it is sent | test |
| A-05 | Limits per visitor and day and a total spending limit. When reached, fixed rules take over | test |
| A-06 | Text in a question can't change the rules | test set with attacks |
| A-07 | A set of at least 30 questions with expected plans, and a script that prints the score for each service and for the fixed rules | `docs/reports/` |

### Bad inputs

`uv run quorum bad-inputs` makes a small folder with planted errors, loads it and shows what happened. The app shows the same table.

| ID | We put in | Expected |
|---|---|---|
| B-01 | HbA1c of 48 mmol/mol | converted to 6.5 % |
| B-02 | HbA1c of 48 labelled % | set aside, impossible value |
| B-03 | 30 February | removed |
| B-04 | a record for an unknown patient | removed |
| B-05 | the same row twice | one removed |
| B-06 | a file without a column | load stops, old data stays |
| B-07 | two swapped lab values with equal totals | found by the row-by-row check |
| B-08 | a question that describes one patient | refused |
| B-09 | two questions that differ by one patient | second one refused |
| B-10 | a question with orders for the model | orders ignored |

## API

| Route | Does |
|---|---|
| `GET /api/health` | state, data set (supplied or made-up), time of the load |
| `GET /api/report` | rows per file, rows per rule, check results |
| `GET /api/removed?file=&rule=&page=` | removed rows with line number and reason |
| `GET /api/catalogue?type=&q=` | diagnoses, drugs and tests that can be asked for |
| `POST /api/plan` | question to plan, or one question back, or a refusal |
| `POST /api/count` | plan to answer with proof, or a refusal with the reason |
| `GET /api/questions` | own questions and answers |
| `POST /api/auth/sign-in` · `sign-out` · `demo` · `accept-invite`, `GET /api/me` | session, own role and rights |
| `POST /api/loads` · `GET /api/loads` | start a load from the configured folder · all loads with result |
| `GET /api/privacy/log` · `GET, PUT /api/privacy/limits` | all questions and refusals · smallest group size |
| `/api/admin/users` · `/api/admin/ai` · `/api/admin/system` | accounts and invitations · AI services · state |
| `GET /api/bad-inputs` | results of the bad-input tests |

Refusals are normal answers with a `reason` code, not errors. Errors have one shape: `{"error": {"code", "message"}}`, without any patient value.

## Live site

The same app on a small AWS server, with Supabase as Postgres. **Made-up patients only**, from `testdata/`, written by our own generator and not derived from the supplied files. A banner says so. No upload. Demo access is on, and each visitor gets an own history, so nobody is refused because of a stranger's question. The tables are not reachable through Supabase's own API.

## If time allows

Shift all dates of a patient by the same number of days, birth and death included, without changing the answer. Ages near a birthday need care.

## Not in scope

Several hospitals in one database, added noise (differential privacy), key rotation, upload in the browser, sending mail, sign-in with Google, free SQL, more than one count per question.
