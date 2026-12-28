# Recovering the Linux server

## Progress

The online snapshot and empty-server restore are implemented. The local HTTPS test destroyed a disposable installation made with version `8c551c1`, then restored it using the new release command. No public server was changed.

## Changes

- The same nonblocking lock covers installs, updates, imports, resets, backups and restores. Visitors keep using the active database during a backup. The space check estimates two uncompressed copies plus 256 MiB of headroom. This is a guard against a predictable shortage. Concurrent disk use and WAL growth can still exhaust storage.
- PostgreSQL streams a physical base backup with WAL. The packaged `pg_verifybackup` checks the manifest and WAL, skipping the transient socket lock removed by the existing copy routine. SQLite backs up the rolling traffic ledger separately just afterwards. The snapshots can differ slightly in time.
- The archive includes only PostgreSQL, the source marker, the domain and the traffic database. The second file holds the identity secret and an HMAC-SHA256 over the complete archive. Both files are mode 0600 inside a mode 0700 directory. The archive is not encrypted. A person with both files can replace both. Keep each in separate, trusted storage. The packaging process has no provider-secret mount.
- A private temporary directory is flushed and renamed before pruning to seven completed pairs. A failed write before publication leaves prior pairs untouched. A hard kill can leave private staging files. Check free space before retrying.
- Restore verifies the complete pair before installation, refuses an occupied server, rejects unsafe archive entries and verifies both databases again in staging. The normal startup migration, hospital/key checks, count probes and HTTPS checks run before declaring success. Use a compatible Linux architecture and PostgreSQL major version. Only the identity key is restored. Re-enter the provider key. Caddy renews TLS from the original hostname.
- The scheduled service runs a root-owned copy of the operator scripts. The timer is persistent and retries failures. This uses the existing Docker image, PostgreSQL tools, Python standard library and Ubuntu systemd. No new package or service subscription is needed.

## Run

Follow the [operator guide](../../README.md#back-up-and-recover-the-linux-server). Keep traffic restricted during recovery until the operator can account for any missing answers since the snapshot. Use only synthetic data. Run the following in a private checkout for a disposable loopback rehearsal.

```sh
uv run --locked pytest -q tests/test_recovery.py
uv run --locked python -m scripts.public_recovery
uv run --locked python -m scripts.public_recovery --data /private/path/to/folder
```

## Checks

- With the supplied data, deletion and recovery preserved 1,891,032 records, 3,539 linked identities, 46 decisions, seven releases, eight known populations and three non-researcher accounts. An existing browser session read its history, saw a refusal for 5.8% and got 66 again at 5.7%. The loader finished in Docker after its launching shell was interrupted. The fixture resumed with that completed staging directory before the backup. Both recovery drills used isolated loopback ports and the regular backup and restore commands.
- On the older invented hospital, both sides had 56,318 records, 4,000 identities, 46 decisions, six releases, eight known populations and three non-researcher accounts. The original signed-in session read its earlier answer. The 5.7% count was 112 and 5.8% was refused.
- A second simultaneous backup and an attempt during installation were refused by the lock. The original visitor could read history during backup. A one-byte truncation failed before creating replacement state. A 1 MiB Docker temporary filesystem filled during real packaging and produced no published directory. The Linux test injected ENOSPC during the final flush, checked seven-copy retention and tried a missing, changed and group-readable key.
- Checked both shell scripts with Bash and the service and timer with systemd's verifier. The timer was not enabled on the development machine.

## Remaining limits

Automation keeps copies on the same disk. Disk loss requires separately stored copies. New decisions, account revocations and traffic since the last copy cannot be recovered from it. Cookies valid at snapshot time may become valid again. Restrict access and resolve these gaps before returning the site to use. The rehearsal does not test public DNS, certificate issuance, a physical disk failure or a production reboot.
