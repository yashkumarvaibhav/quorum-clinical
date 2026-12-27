# Connected workspaces

## Progress

Traced the first-question leak to missing background groups in the publication transaction. Reviewed the engine and workspace boundaries. The original question fixtures place the brief within five members of the full population, so release tests need more nonqualifying people.

## Access changes

Normal startup requires an account. A trusted operator and the designated first administrator initialize a loaded hospital at a private terminal. The administrator enters their own password twice. The operation holds the publication lock and refuses a second initialization even if the administrator was blocked. A public first-visitor flow would let a stranger claim an unconfigured hospital. There is no default credential or password in arguments. Subsequent accounts require an administrator-issued, single-use invitation. Deliver the code privately after checking the recipient. There is no mail integration.

Python's standard library scrypt uses a random 16-byte salt, N=131072, r=8 and p=1 with three concurrent hashes per process. PostgreSQL reserves attempts before password verification, including unknown addresses. After five attempts without success the address is throttled for the rest of a 15-minute window. This persists across processes and restarts. It can also deny service to an account. Server sessions use random 32-byte values, stored by digest and expiring after eight hours. Block and logout delete sessions. Re-enabling does not revive cookies. See [OWASP password storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) and [session management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

The operator owns tables. Hospital-specific reader, authentication and local demo logins have separate procedure grants. A trusted authentication service verifies passwords. The ordinary reader cannot verify credentials or issue sessions. Restricted functions recheck session, active account, hospital, mode and role for every operation. Demo accounts are shared synthetic identities. Their officer sees demo and load decisions only. A normal officer sees hospital decisions. The log never returns refused counts or exact differences to either role. History uses the account id and reconstructs reviewed plan fields. No free-text question is transmitted. Old decisions without an actor retain their original provenance.
