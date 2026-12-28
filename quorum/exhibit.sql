-- Installed exclusively in the disposable public hospital, never by migrate().
CREATE TABLE IF NOT EXISTS quorum_private.exhibit (
    hospital uuid NOT NULL REFERENCES quorum_private.sites,
    item text NOT NULL,
    plan jsonb NOT NULL,
    decision jsonb NOT NULL,
    reason text NOT NULL,
    snapshot bytea NOT NULL,
    PRIMARY KEY(hospital,item)
);
REVOKE ALL ON quorum_private.exhibit FROM PUBLIC;

CREATE OR REPLACE FUNCTION quorum_api.visit(chosen text, ticket bytea)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE person uuid;
BEGIN
    SELECT id INTO STRICT person FROM quorum_private.accounts
        WHERE hospital=quorum_private.site() AND demo AND role=chosen AND NOT blocked FOR SHARE;
    DELETE FROM quorum_private.sessions WHERE expires<=clock_timestamp();
    INSERT INTO quorum_private.sessions VALUES(ticket,person,clock_timestamp()+interval '20 minutes');
END $$;

-- Visitors can only repeat decisions that have already passed through both
-- counters and the shared ledger. The plan comes from the operator's table.
CREATE OR REPLACE FUNCTION quorum_api.exhibit_count(ticket bytea, item_id text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts;
    entry quorum_private.exhibit;
    answer jsonb;
    before_id bigint;
BEGIN
    PERFORM pg_advisory_xact_lock_shared(4,hashtext(quorum_private.site()::text));
    a:=quorum_private.authorize(ticket,'researcher');
    IF NOT a.demo THEN RAISE insufficient_privilege; END IF;
    SELECT e.* INTO STRICT entry FROM quorum_private.exhibit e
      JOIN quorum_private.sites s USING(hospital)
      WHERE hospital=a.hospital AND item=item_id AND snapshot=s.snapshot_digest AND s.count_revision=2;
    SELECT max(id) INTO before_id FROM quorum_private.releases WHERE hospital=a.hospital;
    -- An empty actor list writes no new decisions. Abort any unexpected
    -- new release, even if its count happens to agree with the published one.
    answer:=quorum_private.decide_group(a.hospital,entry.plan,'api',NULL,'{}'::uuid[]);
    IF answer IS DISTINCT FROM entry.decision OR
       before_id IS DISTINCT FROM (SELECT max(id) FROM quorum_private.releases WHERE hospital=a.hospital)
       THEN RAISE EXCEPTION 'recheck failed'; END IF;
    RETURN answer;
END $$;

CREATE OR REPLACE FUNCTION quorum_api.exhibit_review(ticket bytea)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts:=quorum_private.authorize(ticket,'officer');
BEGIN
    IF NOT a.demo THEN RAISE insufficient_privilege; END IF;
    RETURN (SELECT jsonb_object_agg(item,reason) FROM quorum_private.exhibit WHERE hospital=a.hospital);
END $$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA quorum_api FROM PUBLIC;
