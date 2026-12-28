"""Operator bootstrap and invitation-only sign-in. Never log credentials."""

import asyncio
import hashlib
import hmac
import re
import secrets
import sys
from getpass import getpass
from threading import BoundedSemaphore
from typing import Literal

import psycopg
from fastapi import HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field
from starlette.concurrency import run_in_threadpool

from .access import reader
from .store import connect, migrate

Role = Literal["researcher", "officer", "manager", "admin"]
COOKIE = "quorum_session"
PUBLIC_COOKIE = "__Host-quorum_session"
ALLOWANCE = "__Host-quorum_visitor"
slots = BoundedSemaphore(3)


def digest(token):
    return hashlib.sha256(token.encode()).digest()


def password_hash(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    return salt + hashlib.scrypt(
        password.encode(), salt=salt, n=2**17, r=8, p=1, maxmem=160 * 1024**2, dklen=32
    )


def bootstrap(site, email, password):
    if len(password.strip()) < 15 or len(password) > 256:
        raise ValueError("invalid password")
    with connect() as db:
        migrate(db)  # Also serializes first-admin creation on the publication lock.
        created = db.execute(
            """
            INSERT INTO quorum_private.accounts(hospital,email,role,verifier)
            SELECT hospital,%s,'admin',%s FROM quorum_private.sites WHERE hospital=%s
            AND snapshot_digest IS NOT NULL AND NOT EXISTS(
              SELECT FROM quorum_private.accounts WHERE hospital=%s AND NOT demo)
            RETURNING id
        """,
            (Address(email=email).email.lower(), password_hash(password), site, site),
        ).fetchone()
        if not created:
            raise ValueError("already initialized")
        db.execute(
            "SELECT quorum_private.record_change(%s,'bootstrap',NULL,%s)",
            (site, created[0]),
        )


def first_admin(site):
    if not sys.stdin.isatty():
        raise ValueError("interactive terminal required")
    email = input("First administrator email: ").strip()
    password = getpass("Password (15–256 characters): ")
    if password != getpass("Repeat password: "):
        raise ValueError("mismatch")
    bootstrap(site, email, password)


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Address(Body):
    email: str = Field(
        pattern=r"^[a-zA-Z0-9._+%-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", max_length=254
    )


class Credentials(Address):
    password: str = Field(min_length=1, max_length=256)


class Invite(Address):
    role: Role


class Change(Address):
    blocked: bool


class Ticket(Body):
    invitation: str = Field(pattern=r"^[a-zA-Z0-9_-]{43}$")
    password: str = Field(min_length=15, max_length=256)


class Choice(Body):
    role: Role


def session(request):
    value = request.cookies.get(getattr(request.app.state, "cookie", COOKIE), "")
    if len(value) != 43:
        raise HTTPException(401, "Sign in again.")
    if request.app.state.cookie == PUBLIC_COOKIE:
        # The session must still have the browser identity used at entry.
        value += request.cookies.get(ALLOWANCE, "")
    return digest(value)


def authenticated(request, role=None):
    token = session(request)
    try:
        with reader(*request.app.state.connection) as db:
            return db.execute(
                "SELECT quorum_api.identity(%s,%s)", (token, role)
            ).fetchone()[0]
    except psycopg.errors.InsufficientPrivilege:
        if role:
            authenticated(request)
            raise HTTPException(403, "Access denied.") from None
        raise HTTPException(401, "Sign in again.") from None


def install(app, url, site, demo, public=False, invented=False):
    visitor_mode = public or invented
    mode = "public" if visitor_mode else "demo" if demo else "reader"
    cookie = PUBLIC_COOKIE if public else "quorum_invented" if invented else COOKIE
    allowance = ALLOWANCE if public else "quorum_visitor"
    app.state.cookie = cookie
    app.state.connection = (url, site, mode)

    def issue(response, token, previous):
        if previous:
            with reader(url, site, mode) as db:
                db.execute("SELECT quorum_api.logout(%s)", (digest(previous),))
        response.set_cookie(
            cookie,
            token,
            secure=public,
            max_age=1200 if visitor_mode else None,
            httponly=True,
            samesite="strict",
            path="/",
        )
        return {"status": "signed in"}

    @app.get("/session")
    def current(request: Request):
        return authenticated(request)

    @app.get("/config")
    def config():
        return (
            {"demo": True, "public": public, "invented": invented}
            if visitor_mode
            else {"demo": demo}
        )

    @app.post("/logout")
    def logout(request: Request, response: Response):
        with reader(url, site, mode) as db:
            db.execute("SELECT quorum_api.logout(%s)", (session(request),))
        response.delete_cookie(
            cookie,
            secure=public,
            httponly=public,
            samesite="strict" if public else "lax",
        )
        return {"status": "signed out"}

    @app.get("/admin/members")
    def members(request: Request):
        authenticated(request, "admin")
        with reader(url, site, mode) as db:
            return db.execute(
                "SELECT quorum_api.members(%s)", (session(request),)
            ).fetchone()[0]

    if demo:

        @app.post("/demo")
        def enter(body: Choice, request: Request, response: Response):
            token = secrets.token_urlsafe(32)
            with reader(url, site, mode) as db:
                if visitor_mode:
                    visitor = request.cookies.get(allowance, "")
                    if not re.fullmatch(r"[A-Za-z0-9_-]{43}", visitor):
                        visitor = secrets.token_urlsafe(32)
                    db.execute(
                        "SELECT quorum_api.visit(%s,%s,%s)",
                        (
                            body.role,
                            digest(token + visitor if public else token),
                            digest(visitor),
                        ),
                    )
                    response.set_cookie(
                        allowance,
                        visitor,
                        secure=public,
                        httponly=True,
                        samesite="strict",
                        path="/",
                        max_age=2592000,
                    )
                else:
                    db.execute(
                        "SELECT quorum_api.demo(%s,%s)", (body.role, digest(token))
                    )
            previous = request.cookies.get(cookie)
            if public and previous:
                previous += request.cookies.get(allowance, "")
            return issue(response, token, previous)

        return

    pending = set()

    def busy():
        return HTTPException(
            429,
            "Sign-in failed. Attempts are being slowed.",
            headers={"Retry-After": "1"},
        )

    def hash_once(password, saved=None):
        if not slots.acquire(blocking=False):
            raise busy()
        try:
            return password_hash(password, saved[:16] if saved else None)
        finally:
            slots.release()

    def reserve(email):
        with reader(url, site, "auth") as db:
            return db.execute(
                "SELECT * FROM quorum_api.attempt(%s)", (email,)
            ).fetchone()

    @app.post("/login")
    async def sign_in(body: Credentials, request: Request, response: Response):
        email = body.email.lower()
        if email in pending or len(pending) >= 12:
            raise busy()
        pending.add(email)
        try:
            allowed, saved = await run_in_threadpool(reserve, email)
            if saved is None:
                raise busy()
            if not allowed:
                await asyncio.sleep(1)
            return await run_in_threadpool(
                verify, email, body.password, saved, allowed, request, response
            )
        finally:
            pending.remove(email)

    def verify(email, password, saved, allowed, request, response):
        checked = hash_once(password, saved)
        if not hmac.compare_digest(checked, saved or bytes(48)):
            if not allowed:
                raise busy()
            raise HTTPException(401, "Sign-in failed.")
        token = secrets.token_urlsafe(32)
        with reader(url, site, "auth") as db:
            if not db.execute(
                "SELECT quorum_api.complete(%s,%s,%s)", (email, checked, digest(token))
            ).fetchone()[0]:
                raise HTTPException(401, "Sign-in failed.")
        return issue(response, token, request.cookies.get(COOKIE))

    @app.post("/accept")
    def accept(body: Ticket):
        if len(body.password.strip()) < 15:
            raise HTTPException(422, "Choose a longer password.")
        checked = hash_once(body.password)
        with reader(url, site, "auth") as db:
            if not db.execute(
                "SELECT quorum_api.accept(%s,%s)", (digest(body.invitation), checked)
            ).fetchone()[0]:
                raise HTTPException(400, "Invalid or expired invitation.")
        return {"status": "activated"}

    @app.post("/admin/invite")
    def invite(body: Invite, request: Request):
        authenticated(request, "admin")
        ticket = secrets.token_urlsafe(32)
        with reader(url, site) as db:
            if not db.execute(
                "SELECT quorum_api.invite(%s,%s,%s,%s)",
                (session(request), body.email.lower(), body.role, digest(ticket)),
            ).fetchone()[0]:
                raise HTTPException(409, "Account unavailable.")
        return {"invitation": ticket}

    @app.post("/admin/block")
    def block(body: Change, request: Request):
        authenticated(request, "admin")
        with reader(url, site) as db:
            if not db.execute(
                "SELECT quorum_api.block(%s,%s,%s)",
                (session(request), body.email.lower(), body.blocked),
            ).fetchone()[0]:
                raise HTTPException(409, "Account unavailable.")
        return {"status": "updated"}

    @app.post("/admin/role")
    def change_role(body: Invite, request: Request):
        authenticated(request, "admin")
        with reader(url, site) as db:
            if not db.execute(
                "SELECT quorum_api.change_role(%s,%s,%s)",
                (session(request), body.email.lower(), body.role),
            ).fetchone()[0]:
                raise HTTPException(409, "Account unavailable.")
        return {"status": "updated"}
