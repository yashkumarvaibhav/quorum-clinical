"""Release embedded test clusters before Windows removes their directories."""

import atexit
from contextlib import contextmanager

from pixeltable_pgserver import PostgresServer

from quorum.store import _unix_server


@contextmanager
def local_clusters(root):
    # The pinned library otherwise retains every cluster until process exit.
    initial = set(PostgresServer._instances.values())
    try:
        yield
    finally:
        _unix_server.cache_clear()
        for server in set(PostgresServer._instances.values()) - initial:
            if not server.pgdata.resolve().is_relative_to(root.resolve()):
                continue
            server.cleanup()
            # The multi-process restart test deliberately terminates children.
            # Their stale handles can prevent normal last-user cleanup.
            if PostgresServer._instances.get(server.pgdata) is server:
                server.stop()
                del PostgresServer._instances[server.pgdata]
            atexit.unregister(server._cleanup)
