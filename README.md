# Quorum

A PostgreSQL loader and local count API for the supplied data. The synthetic records are credited to MITRE under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The loader also runs independently of the optional API and sample page.

## Run

On Linux with uv and Python 3.11, use a normal user account. The project declares its dependencies and uv installs them on first use.

```sh
uv run quorum --data /path/to/folder
```

The folder must contain patients.csv, conditions.csv, medications.csv and observations.csv with the supplied headers. Keep the folder unchanged during a run. The private operator report gives counts by source, outcome and rule, then the research answer if at least ten people qualify. The answer includes the number of HbA1c rows held across the input. During the load, stderr shows the current phase, periodic progress and a first example of each correction or review issue with physical file location. No input value is printed. A nonzero exit means publication was not confirmed. See [alternate-folder validation](docs/reports/portability.md) for the supported units, ranges and evidence rules.

The embedded server uses a Unix socket and stops after use. Data persists under ~/.local/share/quorum/pg. Set QUORUM_HOME to a private directory to isolate a run. Set DATABASE_URL in the environment to use an existing PostgreSQL database instead. Use a dedicated, trusted database and a loader role able to create a schema, tables, views and temporary tables. The loader owns the private schema. Do not give that role to researchers. No .env file is read automatically.

Use `--hospital UUID` with a different operator-assigned UUID for each hospital. Omitting it uses one local demonstration namespace. Each successful load replaces that hospital's current rows, including its exception ledger. Never reuse a namespace for unrelated sources. An operator can load any hospital. End-user access control is outside this step.

A local 32-byte secret is created in QUORUM_HOME/identity.key with owner-only permissions. QUORUM_KEY_FILE can instead point to a pre-provisioned private file containing exactly 32 random bytes. Keep it separate from the database and its backups. All loaders for one hospital must use the same key. Losing the key or private identity map breaks continuity. A different key fails closed for an existing hospital.

Dates shift by default. Use a separate private home for verification without shifting to avoid replacing the shifted snapshot. Unset DATABASE_URL when using a second local home.

```sh
QUORUM_HOME="$(mktemp -d)" uv run quorum --data /path/to/folder --no-shift
```

## Check with invented data only

```sh
uv sync --locked
uv run pytest -q
uv run python -m tests.generate fixtures-generated
QUORUM_HOME="$(mktemp -d)" uv run quorum --data fixtures-generated
bash scripts/check-repo.sh
```

The generator writes four CSVs into the requested fixture directory. Use an empty directory. Run tests without the supplied dataset. See [data decisions](docs/decisions.md), [exploration](docs/exploration.md), [verification report](docs/reports/data.md) and [traceability](docs/TRACEABILITY.md).

## Local count API

Load first. Then run these commands as the operator for the local synthetic demo. Supply the same `--hospital UUID` on all three commands if using a named hospital. Provisioning requires permission to create a restricted PostgreSQL login. The server binds only to loopback. There is no sign-in or web integration yet.

```sh
uv run quorum --data /path/to/folder
uv run quorum-api --provision
uv run quorum-api --port 8080
```

From another terminal, submit the brief as an ordinary plan.

```sh
curl -sS http://127.0.0.1:8080/questions -H 'Content-Type: application/json' -d '{
  "anchor": {"drug":"metformin"},
  "min_age": 18,
  "all": [
    {"diagnosis":"44054006"},
    {"lab":"4548-4","unit":"%","op":">","value":"5.7","when":"after"}
  ]
}'
```

A second question can instead use `{"anchor":{"diagnosis":"44054006"},"sex":"F","all":[{"drug":"metformin","when":"before"}]}`. The server accepts a typed plan only. See the [question guide](docs/reports/questions.md) for supported filters, units, limitations and external database setup.

Each accepted load checks the brief against the hospital's earlier releases. Operators see a close result marked as unreleased. The API withholds it. Both hide results below ten. Keep the private database and key together across reloads. See [release decisions and limits](docs/decisions.md#research-releases-across-loads) and the [updated measurement rules](docs/reports/loading-review.md).
