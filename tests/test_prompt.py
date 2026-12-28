"""Exercise the local key prompt without contacting a provider."""

import os
import secrets
import sys
import warnings
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import httpx
import pytest

from quorum import cli, prompt
from quorum.api import Server
from tests.test_accounts import Client
from tests.test_planner import ASK, start, step
from tests.test_questions import generate


@pytest.fixture
def terminal(monkeypatch):
    monkeypatch.delenv("CI", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    console = SimpleNamespace(
        stdin=Mock(isatty=lambda: True),
        stdout=Mock(isatty=lambda: True),
        stderr=Mock(isatty=lambda: True),
    )
    monkeypatch.setattr(prompt, "sys", console)
    read = Mock(return_value="")
    monkeypatch.setattr(prompt.getpass, "getpass", read)
    monkeypatch.setattr(
        httpx, "stream", lambda *a, **kw: pytest.fail("unexpected network")
    )
    return read


def test_skip_and_noninteractive(terminal, monkeypatch):
    for stream in vars(prompt.sys).values():
        with monkeypatch.context() as patch:
            patch.setattr(stream, "isatty", lambda: False)
            assert not prompt.reviewer_key()
    for name in ("CI", "OPENAI_API_KEY"):
        with monkeypatch.context() as patch:
            patch.setenv(name, "existing")
            assert not prompt.reviewer_key()
    terminal.assert_not_called()
    assert not prompt.reviewer_key()
    terminal.assert_called_once_with(prompt.PROMPT)


@pytest.mark.parametrize("failure", [EOFError, OSError, prompt.getpass.GetPassWarning])
def test_never_fall_back_to_echo(terminal, failure):
    def unavailable(_):
        if failure is prompt.getpass.GetPassWarning:
            warnings.warn("no echo control", failure)
            pytest.fail("unsafe input")
        raise failure

    terminal.side_effect = unavailable
    assert not prompt.reviewer_key()
    assert terminal.call_count == 1


def test_retry_redaction(terminal, monkeypatch, capsys, caplog):
    canary = secrets.token_urlsafe()
    terminal.return_value = canary
    network = Mock(
        side_effect=[
            httpx.ReadTimeout(canary),
            nullcontext(httpx.Response(401, text=canary)),
        ]
    )
    monkeypatch.setattr(httpx, "stream", network)
    assert not prompt.reviewer_key()
    assert network.call_count == terminal.call_count == 2
    out, err = capsys.readouterr()
    assert "once more" in err and "without AI" in err
    assert canary not in out + err + caplog.text
    assert not prompt.accepted("bad\nheader") and not prompt.accepted("☃")


@pytest.mark.parametrize("status", [200, 403, 401])
def test_metadata_scope_is_optional(terminal, monkeypatch, status):
    terminal.return_value = secrets.token_urlsafe()
    error = {"message": "Missing scopes: api.model.read"}
    response = httpx.Response(status, json={"error": error})
    monkeypatch.setattr(httpx, "stream", Mock(return_value=nullcontext(response)))
    assert prompt.reviewer_key() == terminal.return_value
    assert terminal.call_count == 1


@pytest.mark.parametrize("skip", [True, False])
def test_prompt_to_reviewer(terminal, monkeypatch, tmp_path, skip, capsys, caplog):
    for name in (
        "DATABASE_URL",
        "QUORUM_KEY_FILE",
        "QUORUM_API_DATABASE_URL",
        "QUORUM_AUTH_DATABASE_URL",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("QUORUM_HOME", str(tmp_path / "home"))
    folder = tmp_path / "data"
    generate(folder, 12)
    monkeypatch.setattr(
        sys, "argv", ["quorum", "--data", str(folder), "--open", "--port", "0"]
    )
    monkeypatch.setattr(cli, "open_browser", lambda _: None)
    canary = secrets.token_urlsafe()
    terminal.side_effect = [""] if skip else ["invalid", canary]
    check = Mock(side_effect=[nullcontext(httpx.Response(code)) for code in (302, 403)])
    monkeypatch.setattr(httpx, "stream", check)
    sent = []

    def capture(request):
        sent.append(request.headers.get("authorization") == f"Bearer {canary}")
        return httpx.Response(200, json=ASK)

    base = httpx.AsyncClient
    monkeypatch.setattr(
        httpx,
        "AsyncClient",
        lambda **kw: base(transport=httpx.MockTransport(capture), **kw),
    )
    original = Server.serve_forever

    def exercise(server):
        from threading import Thread

        thread = Thread(target=original, args=(server,))
        thread.start()
        try:
            assert terminal.call_count == (1 if skip else 2)
            assert "OPENAI_API_KEY" not in os.environ
            user = Client(server.server_port)
            user.call("/demo", {"role": "researcher"})
            policy = user.call("/ai")
            assert policy.get("needs_local_key", False) is skip
            assert policy["active"]["available"] is not skip
            draft = start(user, "Count patients with HbA1c on file")
            if skip:
                assert draft["reason"] == "offline" and not sent
                check.assert_not_called()
            else:
                args, kwargs = check.call_args
                assert args == (
                    "GET",
                    f"{prompt.OPENAI.url}/models/{prompt.OPENAI.model}",
                )
                assert not kwargs["trust_env"] and not kwargs["follow_redirects"]
                assert kwargs["headers"]["Authorization"] == f"Bearer {canary}"
                draft = step(user, draft)
                assert draft["state"] == "needs_answer" and sent == [True]
            assert canary not in str((policy, draft))
        finally:
            server.shutdown()
            thread.join()

    monkeypatch.setattr(Server, "serve_forever", exercise)
    assert cli.main() == 0
    out, err = capsys.readouterr()
    assert canary not in out + err + caplog.text
    assert "Research answer: 12" in out and "running at" in out
