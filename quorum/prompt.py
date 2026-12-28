"""Optional credential for one local reviewer server."""

import getpass
import os
import sys
import warnings

import httpx

from .diagnostic import progress
from .planner import SERVICES

OPENAI = SERVICES[0]
PROMPT = "OpenAI API key for plain-language questions (Enter to skip): "


def accepted(key):
    if not key or not key.isascii() or not key.isprintable() or " " in key:
        return False
    # Check access to this model without a completion or any hospital data.
    try:
        with httpx.stream(
            "GET",
            f"{OPENAI.url}/models/{OPENAI.model}",
            headers={"Authorization": "Bearer " + key},
            timeout=5,
            trust_env=False,
            follow_redirects=False,
        ) as response:
            # Model metadata and chat completions have separate permissions.
            # A scope denial is inconclusive. Defer to the first real request
            # without spending tokens on a probe or printing provider text.
            if response.status_code == 401:
                response.read()
                error = response.json()["error"]
                return error.get("code") == "insufficient_permissions" or (
                    "missing scopes:" in error["message"].lower()
                    and "model.read" in error["message"].lower()
                )
            return response.status_code in (200, 403)
    except Exception:  # noqa: BLE001 - Provider errors may contain the submitted credential.
        return False


def reviewer_key():
    if os.getenv(OPENAI.key, "").strip() or os.getenv("CI"):
        return ""
    if not all(s and s.isatty() for s in (sys.stdin, sys.stdout, sys.stderr)):
        return ""
    sys.stdout.flush()
    progress("Quorum uses the key only for this run and never saves it.")
    for attempt in range(2):
        try:
            with warnings.catch_warnings():
                # getpass otherwise falls back to echoing the credential.
                warnings.simplefilter("error", getpass.GetPassWarning)
                key = getpass.getpass(PROMPT).strip()
        except (EOFError, OSError, getpass.GetPassWarning, UnicodeError):
            progress("Hidden input unavailable. Continuing without AI.")
            break
        if not key:
            break
        if accepted(key):
            return key
        progress(
            "Could not verify OpenAI access. "
            + (
                "Continuing without AI."
                if attempt
                else "Try once more or press Enter to skip."
            )
        )
    return ""
