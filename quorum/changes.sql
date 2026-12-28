-- Only the owning database operator can write these tables directly.
-- One head per hospital anchors the last entry, including the length.
CREATE TABLE IF NOT EXISTS quorum_private.change_heads (
    hospital uuid PRIMARY KEY REFERENCES quorum_private.sites,
    entries bigint NOT NULL DEFAULT 0,
    tip bytea NOT NULL DEFAULT ''::bytea
);
CREATE TABLE IF NOT EXISTS quorum_private.changes (
    hospital uuid REFERENCES quorum_private.change_heads,
    position bigint NOT NULL,
    happened timestamptz NOT NULL,
    action text NOT NULL CHECK(action IN (
        'upgrade','load','reset','backup','saved','nightly','scheduled','restore','bootstrap','invite','accept',
        'role','block','unblock','register','remove','policy','stop','correct','undo'
    )),
    actor uuid, target uuid,
    detail text CHECK(detail IN ('researcher','manager','officer','admin','openai','muse','groq','inside')),
    draft_hours integer, sent_hours integer,
    seal bytea NOT NULL,
    PRIMARY KEY(hospital,position)
);

-- Encode the instant as integer microseconds, independent of the reader's time zone.
CREATE OR REPLACE FUNCTION quorum_private.change_seal(previous bytea, e quorum_private.changes)
RETURNS bytea LANGUAGE sql STABLE SET search_path=pg_catalog,pg_temp AS $$
    SELECT sha256(previous || convert_to(jsonb_build_array(
        e.hospital,e.position,(extract(epoch FROM e.happened)*1000000)::bigint,
        e.action,e.actor,e.target,e.detail,e.draft_hours,e.sent_hours
    )::text,'UTF8'))
$$;

-- Serialize position assignment and hashing in the same transaction as the change.
CREATE OR REPLACE FUNCTION quorum_private.record_change(
    site uuid, kind text, author uuid DEFAULT NULL, subject uuid DEFAULT NULL,
    choice text DEFAULT NULL, drafts integer DEFAULT NULL, sent integer DEFAULT NULL
) RETURNS void LANGUAGE plpgsql SET search_path=pg_catalog,pg_temp AS $$
DECLARE h quorum_private.change_heads; e quorum_private.changes;
BEGIN
    SELECT * INTO STRICT h FROM quorum_private.change_heads WHERE hospital=site FOR UPDATE;
    e := ROW(site,h.entries+1,clock_timestamp(),kind,author,subject,choice,drafts,sent,NULL);
    e.seal := quorum_private.change_seal(h.tip,e);
    INSERT INTO quorum_private.changes SELECT e.*;
    UPDATE quorum_private.change_heads SET entries=e.position,tip=e.seal WHERE hospital=site;
END $$;

CREATE OR REPLACE FUNCTION quorum_private.changes_intact(site uuid)
RETURNS boolean LANGUAGE sql STABLE SET search_path=pg_catalog,pg_temp AS $$
    WITH checked AS (
        SELECT e.position, e.seal, row_number() OVER chain AS ordinal,
            quorum_private.change_seal(lag(e.seal,1,''::bytea) OVER chain,e) AS expected
        FROM quorum_private.changes e WHERE e.hospital=site
        WINDOW chain AS (ORDER BY e.position)
    )
    SELECT EXISTS(SELECT FROM quorum_private.change_heads h WHERE h.hospital=site
        AND h.entries=(SELECT count(*) FROM checked)
        AND h.tip=coalesce((SELECT seal FROM checked WHERE position=h.entries),''::bytea)
        AND NOT EXISTS(SELECT FROM checked WHERE position<>ordinal OR seal IS DISTINCT FROM expected))
$$;

CREATE OR REPLACE FUNCTION quorum_api.changes(token bytea,before_id bigint)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts := quorum_private.authorize(token);
BEGIN
    IF a.role NOT IN ('admin','officer') THEN RAISE insufficient_privilege; END IF;
    -- Check even older and hidden entries. Never display altered contents.
    PERFORM FROM quorum_private.change_heads WHERE hospital=a.hospital FOR SHARE;
    IF NOT quorum_private.changes_intact(a.hospital) THEN
        RETURN '{"intact":false,"items":[],"next":null}'::jsonb;
    END IF;
    RETURN (
        WITH page AS (
            SELECT c.position,c.happened,c.action,c.detail,c.draft_hours,c.sent_hours,
                u.email AS actor,v.email AS target
            FROM quorum_private.changes c
            LEFT JOIN quorum_private.accounts u ON u.hospital=c.hospital AND u.id=c.actor
            LEFT JOIN quorum_private.accounts v ON v.hospital=c.hospital AND v.id=c.target
            WHERE c.hospital=a.hospital AND (before_id IS NULL OR c.position<before_id)
                AND (NOT a.demo OR (c.actor IS NULL AND c.target IS NULL))
            ORDER BY c.position DESC LIMIT 51
        ), visible AS (SELECT * FROM page ORDER BY position DESC LIMIT 50)
        SELECT jsonb_build_object('intact',true,
            'items',coalesce(jsonb_agg(to_jsonb(v)-'position' ORDER BY v.position DESC),'[]'::jsonb),
            'next',CASE WHEN (SELECT count(*) FROM page)>50 THEN min(v.position) END)
        FROM visible v
    );
END $$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA quorum_private FROM PUBLIC;
REVOKE ALL ON FUNCTION quorum_api.changes(bytea,bigint) FROM PUBLIC;
REVOKE ALL ON quorum_private.changes,quorum_private.change_heads FROM PUBLIC;

-- Start at the upgrade. Historical actions cannot be reconstructed.
DO $$
DECLARE site uuid;
BEGIN
    FOR site IN SELECT s.hospital FROM quorum_private.sites s
        WHERE NOT EXISTS (SELECT FROM quorum_private.change_heads h WHERE h.hospital=s.hospital)
    LOOP
        INSERT INTO quorum_private.change_heads VALUES(site);
        PERFORM quorum_private.record_change(site,'upgrade');
    END LOOP;
END $$;

-- A migration can be initiated from a different hospital in this cluster.
DO $$
DECLARE account name;
BEGIN
    FOR account IN SELECT r.login FROM quorum_private.readers r JOIN pg_roles p ON p.rolname=r.login
        WHERE r.login::text ~ '^quorum_(reader|demo|demo_public)_[0-9a-f]{32}$'
    LOOP
        EXECUTE format('GRANT EXECUTE ON FUNCTION quorum_api.changes(bytea,bigint) TO %I',account);
    END LOOP;
END $$;
