# Quorum

A PostgreSQL batch loader for the supplied data. The synthetic records are credited to MITRE under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). This step includes the command and data checks only. No API, web service or role management is required to run it.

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
