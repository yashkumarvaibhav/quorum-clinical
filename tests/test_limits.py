"""Deterministic boundaries and on-disk restart tests for the public gate."""

import json
import secrets
import time

import pytest

from quorum.limits import CONFIG, WINDOW, Limits, network, refusal


@pytest.mark.parametrize(
    "scope,kind,period,cap",
    [
        (s, k, p, n)
        for s in ("ip", "visitor")
        for k, w in CONFIG[s].items()
        for p, n in w.items()
    ],
)
def test_sliding_boundary(scope, kind, period, cap):
    gate = Limits(":memory:", secrets.token_bytes(32))
    now = time.time()
    tag = gate.tag(scope, kind, b"x")
    # Fill only the selected window, using the actual configured capacity.
    span = WINDOW[period]
    gate.db.executemany(
        "INSERT INTO hits VALUES(?,?,?)",
        ((tag, i + 1, now - span + 1 + i * span / cap) for i in range(cap)),
    )

    def attempt(t):
        return gate.admit(b"x", None if kind == "requests" else kind, b"x", now=t)

    block = attempt(now)
    assert block == (now + 1, scope, kind, period)
    result = refusal(block, now)
    assert result.status_code == 429 and result.headers["Retry-After"] == "1"
    assert "UTC" in json.loads(result.body)["detail"]
    assert attempt(now + 0.99) == block
    assert attempt(now + 1) is None
    gate.db.close()


def test_restart_hour_change_flood_and_expiration(tmp_path):
    path = tmp_path / "usage.sqlite"
    key = secrets.token_bytes(32)
    gate = Limits(path, key)
    now = (int(time.time()) // 3600 + 1) * 3600 - 0.25
    peer = network("192.0.2.45")
    for i in range(40):
        assert not gate.admit(peer, "ai", str(i).encode(), now=now)
    gate.db.close()
    gate = Limits(path, key)
    now += 0.5
    denied = gate.admit(peer, "ai", b"different", now=now)
    assert denied[1:] == ("ip", "ai", "hour")
    traced = []
    gate.db.set_trace_callback(traced.append)
    for _ in range(10000):
        assert gate.admit(peer, "ai", now=now) == denied
    assert not traced
    gate.db.set_trace_callback(None)
    assert not gate.admit(peer, "count", b"different", now=now)
    assert not gate.admit(network("192.0.2.46"), "ai", now=now)
    assert network("::ffff:192.0.2.45") == peer
    assert network("2001:db8::7") == network("2001:db8::9")
    assert gate.db.execute("SELECT count(*) FROM hits").fetchone()[0] > 0
    gate.sweep(now + WINDOW["week"])
    assert not gate.blocked and gate.db.execute(
        "SELECT count(*) FROM hits"
    ).fetchone() == (0,)
    gate.db.close()
    assert b"192.0.2.45" not in path.read_bytes()


def test_visitor_quota_cannot_be_moved_to_a_new_address():
    g = Limits(":memory:", secrets.token_bytes(32))
    for _ in range(100):
        assert not g.admit(b"office", "count", b"one")
    assert g.admit(b"home", "count", b"one")[1:] == ("visitor", "count", "hour")
    assert not g.admit(b"office", "count", b"two")
    for i in range(1000):
        assert not g.admit(str(i).encode(), "signin")
    g.db.close()


def test_burst_shares_commit_without_overspending():
    import asyncio

    async def run():
        gate = Limits(":memory:", secrets.token_bytes(32))
        statements = []
        gate.db.set_trace_callback(statements.append)
        results = await asyncio.gather(
            *(gate.reserve(b"office", "ai", str(i).encode()) for i in range(60))
        )
        assert results.count(None) == 40 and statements.count("COMMIT") == 1
        before = len(statements)
        for i in range(100):
            assert await gate.reserve(b"office", "ai", str(i).encode())
        assert len(statements) == before
        assert not await gate.reserve(b"other", "ai", b"other")
        gate.db.close()

    asyncio.run(run())


def test_limit_document_is_self_contained_and_matches_api_deadline():
    until = 1735689600
    block = (until - 0.1, "ip", "requests", "hour")
    html = refusal(block, until - 30, page=True)
    note = json.loads(refusal(block, until - 30).body)
    assert html.status_code == 429
    assert html.headers["retry-after"] == "30"
    assert note["retry_at"] == "2025-01-01T00:00:00+00:00"
    page = html.body.decode()
    assert f'datetime="{note["retry_at"]}"' in page
    assert 'href="/">Back to Quorum' in page and "src=" not in page
    assert note["reason"] in page and "toLocaleString" in page
    nonce = page.split('nonce="')[1].split('"')[0]
    assert f"'nonce-{nonce}'" in html.headers["content-security-policy"]
