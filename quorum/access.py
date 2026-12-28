"""Provision separate, hospital-bound logins for each trust boundary."""

import os
from contextlib import asynccontextmanager, contextmanager
from threading import local

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from .store import SCHEMA_VERSION, connect, home, local_database, migrate


class SchemaMismatch(PermissionError):
    """The local operator can upgrade an older installation."""


COMMON = (
    "identity(bytea,text)",
    "health()",
    "schema_version()",
    "logout(bytea)",
    "members(bytea)",
    "changes(bytea,bigint)",
    "loads(bytea)",
    "report(bytea,bigint)",
    "positions(bytea,bigint,bigint,integer)",
    "ask(bytea,jsonb)",
    "ask_batch(bytea[],jsonb)",
    "logbook(bytea,boolean,bigint)",
    "new_draft(bytea,text,bigint)",
    "ai_status(bytea)",
    "ai_clean()",
    "draft_format()",
    "ai_history(bytea,bigint)",
    "ai_open(bytea,bigint)",
    "ai_record(bytea,uuid,integer,bigint,text,text,text,text)",
    "ai_dispatch(bytea,bigint)",
    "ai_outcome(bytea,bigint,text)",
    "draft(bytea,uuid)",
    "claim_draft(bytea,uuid,integer,text)",
    "finish_draft(bytea,uuid,integer,text,jsonb,integer)",
    "consume_draft(bytea,uuid,jsonb)",
)
GRANTS = {
    "reader": COMMON
    + (
        "ai_change(bytea,bigint,text,text,text,text,integer,integer)",
        "invite(bytea,text,text,bytea)",
        "block(bytea,text,boolean)",
        "change_role(bytea,text,text)",
        "review(bytea,bigint,integer,boolean)",
    ),
    "auth": (
        "attempt(text)",
        "complete(text,bytea,bytea)",
        "accept(bytea,bytea)",
        "schema_version()",
    ),
    "demo": COMMON + ("demo(text,bytea)",),
}


# No mutations to accounts, approvals or clinical data in the public demo.
GRANTS["public"] = tuple(fn for fn in COMMON if not fn.startswith("positions(")) + (
    "visit(text,bytea,bytea)",
    "allowance(bytea)",
)


def login(site, mode="reader"):
    if mode == "public":
        return f"quorum_demo_public_{site.hex}"
    return f"quorum_{mode}_{site.hex}"


def provision(site):
    with connect() as db:
        migrate(db)
        db.commit()
        grant_reader(db, site)


def grant_reader(db, site):
    db.execute("SET LOCAL search_path=pg_catalog,pg_temp")
    db.execute("SELECT pg_advisory_xact_lock(3,hashtext(%s::text))", (site,))
    if not db.execute(
        "SELECT 1 FROM quorum_private.sites WHERE hospital=%s AND snapshot_digest IS NOT NULL",
        (site,),
    ).fetchone():
        raise ValueError("load the hospital first")
    db.execute(
        "INSERT INTO quorum_private.ai_policy(hospital,demo) VALUES (%s,false) ON CONFLICT DO NOTHING",
        (site,),
    )
    if not os.getenv("DATABASE_URL"):
        from .planner import SERVICES

        db.execute(
            "INSERT INTO quorum_private.ai_policy(hospital,demo,chosen) VALUES (%s,true,'openai') ON CONFLICT DO NOTHING",
            (site,),
        )
        db.execute(
            "INSERT INTO quorum_private.ai_connections VALUES (%s,true,'openai',%s,%s) ON CONFLICT DO NOTHING",
            (site, SERVICES[0].url, SERVICES[0].model),
        )
    for mode, grants in GRANTS.items():
        if mode == "public":
            continue
        # Demo login exists only in the local synthetic installation.
        if mode == "demo" and os.getenv("DATABASE_URL"):
            continue
        role = login(site, mode)
        saved = db.execute(
            "SELECT hospital FROM quorum_private.readers WHERE login=%s", (role,)
        ).fetchone()
        if saved is None:
            db.execute(
                sql.SQL("CREATE ROLE {} LOGIN NOINHERIT").format(sql.Identifier(role))
            )
            if os.name == "nt" and not os.getenv("DATABASE_URL"):
                from .windows import role_password

                role_password(db, role)
            db.execute(
                "INSERT INTO quorum_private.readers VALUES (%s,%s)", (role, site)
            )
        elif saved != (site,):
            raise ValueError("wrong site")
        db.execute(
            sql.SQL("GRANT USAGE ON SCHEMA quorum_api TO {}").format(
                sql.Identifier(role)
            )
        )
        for signature in grants:
            db.execute(
                sql.SQL("GRANT EXECUTE ON FUNCTION quorum_api.{} TO {}").format(
                    sql.SQL(signature), sql.Identifier(role)
                )
            )
        if mode == "demo":
            db.execute(
                """
                INSERT INTO quorum_private.accounts(hospital,role,email,demo)
                SELECT %s,r,'Demo '||r,true FROM unnest(ARRAY['researcher','manager','officer','admin']) r
                ON CONFLICT DO NOTHING
            """,
                (site,),
            )


def reader_url():
    url = os.getenv("QUORUM_API_DATABASE_URL")
    if url:
        return url
    if os.getenv("DATABASE_URL"):
        raise ValueError("configure the reader separately")
    return local_database(home())


SETUP = """
    SET TRANSACTION ISOLATION LEVEL READ COMMITTED;
    SET LOCAL search_path=pg_catalog,pg_temp;
    SET LOCAL statement_timeout='30s'
"""
SAFE_ROLE = """
            SELECT 1 FROM pg_roles r WHERE rolname=session_user AND session_user=%s
            AND current_user=session_user AND NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolreplication)
            AND NOT EXISTS(SELECT FROM pg_auth_members WHERE member=r.oid)
            AND NOT has_schema_privilege('quorum_private','USAGE')
            AND has_function_privilege(%s,'EXECUTE')
        """


def role_check(site, mode):
    return login(site, mode), "quorum_api." + GRANTS[mode][0]


@asynccontextmanager
async def handoff(url, site, mode):
    async with await psycopg.AsyncConnection.connect(
        url, user=login(site, mode), connect_timeout=3
    ) as db:
        await db.execute(SETUP)
        await db.execute("SET LOCAL statement_timeout='2s'")
        cursor = await db.execute(SAFE_ROLE, role_check(site, mode))
        if not await cursor.fetchone():
            raise PermissionError("unsafe database role")
        version = await db.execute("SELECT quorum_api.schema_version()")
        if await version.fetchone() != (SCHEMA_VERSION,):
            raise SchemaMismatch("schema mismatch")
        yield db


# Only the public single-hospital server enables reuse. Its bounded worker
# threads each own at most one connection. Sessions are function arguments,
# every request starts a fresh transaction, and SET LOCAL ends at commit.
_workers = local()
_public_url = None


def reuse_public_connections(url):
    global _public_url
    _public_url = url


@contextmanager
def _connection(url, site, mode, probe):
    user = login(site, mode)
    if probe or mode != "public" or url != _public_url:
        with psycopg.connect(url, user=user, connect_timeout=2 if probe else 4) as db:
            yield db
        return
    db = getattr(_workers, "db", None)
    if db is None or db.closed or _workers.target != (url, user):
        db = psycopg.connect(url, user=user, connect_timeout=4, autocommit=True)
        _workers.target = (url, user)
        _workers.db = db
    try:
        with db.transaction():
            yield db
    except BaseException:
        db.close()
        raise


@contextmanager
def reader(url, site, mode="reader", *, probe=False):
    if mode == "auth":
        url = os.getenv("QUORUM_AUTH_DATABASE_URL") or url
    with _connection(url, site, mode, probe) as db:
        db.execute(SETUP)
        if probe:
            db.execute("SET LOCAL statement_timeout='1s'")
        if not db.execute(SAFE_ROLE, role_check(site, mode)).fetchone():
            raise PermissionError("unsafe database role")
        if not probe and db.execute(
            "SELECT quorum_api.schema_version()"
        ).fetchone() != (SCHEMA_VERSION,):
            raise SchemaMismatch("schema mismatch")
        yield db


def ask(url, site, plan, token, mode, draft=None):
    with reader(url, site, mode) as db:
        if draft is not None and (
            not db.execute(
                "SELECT quorum_api.consume_draft(%s,%s,%s)",
                (token, draft, Jsonb(plan.model_dump(mode="json", exclude_unset=True))),
            ).fetchone()[0]
        ):
            return None
        answer = db.execute(
            "SELECT quorum_api.ask(%s,%s)", (token, Jsonb(plan.payload()))
        ).fetchone()[0]
        # An older database would silently ignore new selectors. Roll back
        # its decision and draft consumption instead of returning that count.
        if answer.pop("count_revision", None) != 2:
            raise ValueError("reload the hospital for current counting rules")
    return answer


def manual(connection, plan, tokens):
    with reader(*connection) as db:
        batch = db.execute(
            "SELECT quorum_api.ask_batch(%s,%s)", (tokens, Jsonb(plan.payload()))
        ).fetchone()[0]
        allowed, answer = batch["allowed"], batch["answer"]
        if len(allowed) != len(tokens) or (
            any(allowed) and (not answer or answer.pop("count_revision", None) != 2)
        ):
            raise ValueError("unverified batch")
        return [answer if ok is True else None for ok in allowed]
