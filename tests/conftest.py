"""Keep the test server lifecycle bounded on all three desktop platforms."""

import asyncio
import sys

import pytest

from tests.clusters import local_clusters

if sys.platform == "win32":
    # Direct ASGI tests need the same socket support as the HTTP server.
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


@pytest.fixture(scope="module", autouse=True)
def release_clusters(tmp_path_factory):
    with local_clusters(tmp_path_factory.getbasetemp()):
        yield
