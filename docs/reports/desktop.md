# Windows, macOS and Linux reviewer startup

## Progress

The previous folder check rejected Windows mode bits. The embedded database also uses TCP on Windows, where the package default would accept any local login without a password. The [optional key change](reviewer-key.md) passed [all four existing checks](https://github.com/yashkumarvaibhav/quorum-clinical/actions/runs/52281550583), including 659 Python tests, before the desktop change.

## Changes

- Windows creates a protected, inheritable access list for the signed-in user's SID. It checks the owner and access list of the home, identity key, database folder and database credentials. It rejects shared permissions and reparse points at these locations. A pre-existing shared folder is left untouched.
- Local Windows PostgreSQL requires SCRAM from initialization onward on IPv4 loopback. Each login has a separate random password. The [libpq password file](https://www.postgresql.org/docs/16/libpq-pgpass.html) lives in the private home as `database.conf`. It holds database credentials only. The API key prompt never writes there. External databases keep their existing operator configuration.
- Windows uses a selector event loop for psycopg. Packaged text and synthetic fixture files use explicit UTF-8. Windows-only dependencies are pywin32 for native access checks and fasteners for cross-process initialization and password file updates. Fasteners already ships with the database package.
- Linux and macOS retain the mode checks and Unix sockets. Tests exposed a socket length limit and a space in the private path that the bundled launcher split into arguments. Long paths now have a private fallback. Paths needing quoting get a short private link to the same cluster.
- Tests close clusters after each module and before browser fixture deletion. A Linux run without early cleanup had 33 test clusters open at once. The public server installer and its deployment tests remain Linux only. Question interpretation, cohort rules and disclosure checks are unchanged.

## Run

Run `uv run quorum --data "/path/to/folder" --open` as a normal user. Use local NTFS on Windows. For a separate demonstration set `QUORUM_HOME` to a new location and let Quorum create it. Keep the original home and key together for an existing hospital.

Run `uv run --locked pytest -q`. The [workflow](../../.github/workflows/ci.yml) also generates a folder, runs both shift modes and invokes the installed reviewer entry point. A test browser callback fetches the real loopback HTML and readiness endpoint, signs in and checks both counts against the landing example. A separate Chrome job runs the connected interface tests.

## Test results

The Linux suite passed 661 tests. The connected Chrome suite passed at five screen widths. Two Linux rounds each passed 16 targeted tests, a fresh load and a cached restart using spaced paths, and an HTTP count of 12 on the invented folder. The TCP rehearsal used the bundled Linux PostgreSQL binaries to verify independent SCRAM logins and wrong-password refusal. The restart test terminates child processes and left a stale database handle after normal cleanup. The fixture now stops lingering clusters confined to the test directory. Two subsequent 33-test rounds passed with no remaining postmaster files.

The [first Windows run](https://github.com/yashkumarvaibhav/quorum-clinical/actions/runs/52283800337) created the private home and started PostgreSQL, then failed authentication. The [runner image](https://github.com/actions/runner-images/blob/main/images/windows/scripts/build/Install-PostgreSQL.ps1) sets a machine-wide `PGPASSWORD`. A local TCP replay reproduced the override. Embedded connections now explicitly select the private password file even when that variable is present. Only the Windows backup child drops the conflicting variable. External connections and the caller's environment keep their settings. The regression sets an unrelated password and checks that the connection succeeds and the environment is unchanged.

The [next run](https://github.com/yashkumarvaibhav/quorum-clinical/actions/runs/52284188111) passed the real load, website and Chrome jobs on all three systems. Windows passed 655 of 661 Python tests. All six failures imported the Unix-only `fcntl` module through the shared visitor middleware. The server now imports it only at the handover lock. A regression checks that a present gate without locking support returns 503 and that access resumes once the gate is gone. Both 15-test Linux reruns passed, including one with the Unix import explicitly blocked in the middleware.

Native Windows permissions require the Windows runner. See [desktop workflow runs](https://github.com/yashkumarvaibhav/quorum-clinical/actions/workflows/ci.yml) for the per-system results.

## Remaining limits

Use a drive with Windows access lists. FAT and exFAT cannot provide these permissions. Do not relax permissions to bypass an error. Keep the reviewer on loopback. The CI jobs exercise synthetic records, simulated AI and Python 3.11. They do not certify every OS version, system policy or paid provider account.
