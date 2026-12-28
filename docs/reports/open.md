# Open the loaded hospital with one command

## Progress

The loader used to print only the answer. Starting the reviewer site required another command, and repeating an import still verified every row even when the projection was unchanged.

## Changes

`--open` reserves a loopback socket before loading. After a verified load it prints the question and answer together, gives the full address and starts the bundled reviewer site for that hospital. Browser launch runs separately so a missing browser cannot block the server. No fallback to invented records is possible here. Normal loads still run the full checks and exit.

Local loads save a digest of all four input files, shift mode and loader rules in the private receipt. Verification checks the input digest again before publication. A restart checks the latest receipt only, including the installation version, hospital, identity key, projection revision, snapshot and linked decision. It reads the original verified answer and release status from the database. File sizes and modification times alone never establish a match. No file path or patient data is added to the website.

The existing bundled PostgreSQL, FastAPI server and standard Python library suffice. Schema version 12 adds one nullable private column. Older receipts require a full load once. A remote database connection is incompatible with the local reviewer roles, so unset the database URL variables to use this mode. The normal API and manual operator setup remain available.

## Run

```sh
uv run quorum --data /path/to/folder --open
uv run --locked pytest -q tests/test_open.py
```

Keep the terminal open. Follow the printed address if a browser does not start. Stop with Ctrl+C. Add `--port 0` to pick a free port. The manual form works without credentials for an AI provider.

## Test results

Three launcher tests passed, including same-size edits with preserved timestamps, changed hospital and shift mode, a suppressed answer on repeat, browser failure, a busy socket and remote settings. A fresh test copy used a new empty home with no AI credentials. The supplied data gave 66 in the terminal, on the landing page, in a signed-in manual API request and through the manual form in Chrome. A browser launcher stub recorded the address and Chrome opened that address separately. Restarting with identical inputs printed the address after 4.21 seconds on this machine, including uv and PostgreSQL startup, with no staging or new load. Running the command on port 8080 also reused a preceding terminal-only load. A scripted process-group interrupt sometimes interrupted the database library during cleanup. Ctrl+C in a terminal exited cleanly with status 0.

A second synthetic folder returned 21 on the landing page and through the authenticated manual count. A smaller cohort was withheld on initial load and restart. A malformed header identified the file and column. A missing folder and an occupied port gave instructions without opening a site.

## Limits

The shortcut is for the current verified local snapshot. Switching back to a previously replaced dataset requires another import. Reuse trusts the private local database. Run without `--open` to force independent verification. Do not edit the files or replace the hospital from another process while demonstrating it.
