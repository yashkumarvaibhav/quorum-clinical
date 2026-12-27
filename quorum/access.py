"""Separate operator provisioning from the connection used to answer questions."""

import os
from contextlib import contextmanager

import psycopg
from psycopg import sql
from psycopg.types.json import Jsonb

from .store import connect, home


def login(site):
    return "quorum_reader_" + site.hex


def provision(site):
    role = login(site)
    with connect() as db:
        db.execute("SET LOCAL search_path=pg_catalog,pg_temp")
        db.execute("SELECT pg_advisory_xact_lock(hashtext('quorum.publish'))")
        if not db.execute(
            "SELECT FROM quorum_private.sites WHERE hospital=%s AND snapshot_digest IS NOT NULL",
            (site,),
        ).fetchall():
            raise ValueError("load the hospital first")
        saved = db.execute(
            "SELECT hospital FROM quorum_private.readers WHERE login=%s", (role,)
        ).fetchone()
        if saved is None:
            # Refuse a name collision with an unrelated, potentially privileged role.
            db.execute(
                sql.SQL("CREATE ROLE {} LOGIN NOINHERIT").format(sql.Identifier(role))
            )
            db.execute(
                "INSERT INTO quorum_private.readers VALUES (%s,%s)", (role, site)
            )
        elif saved != (site,):
            raise ValueError("wrong site")
        for grant in (
            "GRANT USAGE ON SCHEMA quorum_api TO {}",
            "GRANT EXECUTE ON FUNCTION quorum_api.ask(jsonb) TO {}",
        ):
            db.execute(sql.SQL(grant).format(sql.Identifier(role)))


def reader_url():
    url = os.getenv("QUORUM_API_DATABASE_URL")
    if url:
        return url
    if os.getenv("DATABASE_URL"):
        raise ValueError("configure the reader separately")
    from pixeltable_pgserver import get_server

    return get_server(home() / "pg").get_uri()


@contextmanager
def reader(url, site):
    # A new backend login, never SET ROLE from the operator connection.
    with psycopg.connect(url, user=login(site), connect_timeout=5) as db:
        db.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
        db.execute("SET LOCAL search_path=pg_catalog,pg_temp")
        db.execute("SET LOCAL statement_timeout='30s'")
        if not db.execute(
            """
            SELECT 1 FROM pg_roles r WHERE rolname=session_user AND session_user=%s
            AND current_user=session_user AND NOT (rolsuper OR rolbypassrls OR rolcreaterole OR rolcreatedb OR rolreplication)
            AND NOT EXISTS(SELECT FROM pg_auth_members WHERE member=r.oid)
            AND NOT has_schema_privilege('quorum_private','USAGE')
            AND has_function_privilege('quorum_api.ask(jsonb)','EXECUTE')
        """,
            (login(site),),
        ).fetchone():
            raise PermissionError("unsafe database role")
        yield db


def ask(url, site, plan):
    with reader(url, site) as db:
        answer = db.execute(
            "SELECT quorum_api.ask(%s)", (Jsonb(plan.payload()),)
        ).fetchone()[0]
    # No response until the decision and any new release have committed.
    return answer
