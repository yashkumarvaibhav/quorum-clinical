# Change log and integrity checks

## Progress

The change log is available to administrators and privacy officers on schema 15. A private installation shows account and operator changes. The public and local demos show operator events only. The separate decision log and AI receipts keep their existing purposes. No live deployment or provider call was made.

## Changes

- PostgreSQL serializes appends using one row per hospital. A successful invitation, activation, role change, block, unblock, AI setting change, unit decision, reversal or data load commits with its event. The first administrator and answer-history resets also leave entries. Failed or rejected actions do not appear as successful changes.
- The log stores fixed action and service names, optional role and retention choices, timestamps and account references. It does not store query content, passwords, codes, keys, patient records, URLs or model names. The private view resolves account addresses from the current hospital directory. Shell operations identify the operator role or nightly schedule. They cannot distinguish people sharing the same operating-system access.
- The API and database independently enforce access. No application login has direct insert, update, delete or truncate access to the private tables or permission to call the append function. The read function authorizes a live session and checks the whole hospital chain before returning at most 50 entries. Demo sessions never receive account entries. There is no public log write route.
- SHA-256 covers the previous hash, hospital, position, UTC instant in microseconds, action, account references and setting details. A separate row holds the expected length and final hash. Reading an altered chain returns a warning and no entries. The check covers older pages even when the reader only requests the newest one.
- Local startup upgrades an older bundled installation. Operator loads and public server releases apply the same migration. External restricted readers still require operator provisioning. Existing installations begin with an upgrade event. No earlier events are invented. Switching away from the invented hospital carries the verified operator history into the new private copy. A subsequent reload keeps that history and appends the new load.
- A manual or scheduled backup records its start before the snapshot. The active installation records completion after the pair is published. A restored copy includes the start and the new restore event. A backup or restore failure can leave a start without a completion. The user-facing page has loading, empty, retry, integrity warning and older-page states.
- The work uses PostgreSQL built-ins, the existing React stack and the packaged icon library. No new dependencies were added.

## Run

Use the [change log guide](../../README.md#change-log). Sign in with normal accounts to test invitations and role changes. In the demo, choose **Privacy officer** or **Admin**, then **Change log**. For a fresh browser run with synthetic accounts, use the project’s supported Python version, Node 24 and Chrome.

```sh
uv sync --locked
(cd web && npm ci && npm test && npm run product)
uv run --locked pytest -q
mkdir -p .quorum
CHANGE_SHOTS="$PWD/.quorum" uv run --locked python -m tests.browser
uv run --locked python -m scripts.public_recovery
```

The last command uses Docker on Linux. Only the disposable integration fixture is destroyed. The browser tests simulate AI responses locally. The log screenshots are private files in the worktree’s ignored `.quorum/` directory.

## Results

- The original backup commit passed all eight [CI jobs](https://github.com/yashkumarvaibhav/quorum-clinical/actions/runs/52297308833). Restoring the version `8c551c1` invented server directly from schema 11 to 15 retained the 112 result and the nearby refusal. The log showed upgrade, then restore. The [supplied-data recovery](backups.md) returned 66 and refused 5.8%. A subsequent upgrade, manual backup, restore and simulated scheduled backup exposed the expected operator history.
- Loading a small synthetic folder during the switch from the invented hospital refused an overlapping backup. A check with the wrong local HTTP port rolled back. Another test changed the release script while it was running and interrupted cleanup after the switch. Repeating from a separate fixture with a fixed script and matching ports succeeded. The verified log retained the upgrade, restore, manual backup start and completion, then the load.
- A second officer invitation was visible to the original officer. A manager was refused over HTTP and through PostgreSQL. A revoked session could not read the log. Forcing the log insertion to fail rolled back an invitation. Attempts to append, edit, erase or truncate with the restricted login failed. Owner edits, a missing middle row, a missing last row and a cleared log were detected. An edit on an older page triggered a warning on the first page.
- Chrome checked normal accounts, the demo and the two reviewer roles. Separate loopback HTTPS checks at 1,440 and 390 pixels showed the redacted demo. After a direct database edit, both views showed the warning and zero entries. The connected browser tests saved the private synthetic log at both widths. All 13 frontend unit tests passed.

## Remaining limits

The database holds the chain and its checkpoint. A privileged owner can recompute both, change other tables or restore an older internally consistent database. This is not an independent timestamp service. The check runs on reads and refreshes, not as a background alert. Its work grows with the number of changes. The integrity signal does not verify the contents of unrelated tables. Keep trusted copies outside the server and handle missing decisions before reopening a recovered site. No production credentials, real accounts or live deployment were used.
