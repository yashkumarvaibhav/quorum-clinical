-- Installed only in the dedicated, generated public hospital.
CREATE TABLE IF NOT EXISTS quorum_private.cells (
    hospital uuid REFERENCES quorum_private.sites, patient uuid, family integer NOT NULL,
    PRIMARY KEY(hospital,patient),
    FOREIGN KEY(hospital,patient) REFERENCES quorum_private.identities(hospital,patient)
);
CREATE TABLE IF NOT EXISTS quorum_private.visitors (
    person uuid PRIMARY KEY REFERENCES quorum_private.accounts,
    browser bytea NOT NULL
);
ALTER TABLE quorum_private.visitors ADD COLUMN IF NOT EXISTS network bytea;
ALTER TABLE quorum_private.visitors ADD COLUMN IF NOT EXISTS joined timestamptz NOT NULL DEFAULT now();
CREATE INDEX IF NOT EXISTS expire_network ON quorum_private.visitors(joined) WHERE network IS NOT NULL;
CREATE INDEX IF NOT EXISTS network_quota ON quorum_private.visitors(network);
CREATE INDEX IF NOT EXISTS visitor_quota ON quorum_private.visitors(browser);
REVOKE ALL ON quorum_private.cells,quorum_private.visitors FROM PUBLIC;

-- Every public release and background population must be a union of whole
-- families. Thus any nonzero signed difference contains at least ten people,
-- independently of which visitor arrived first. Exact ledger checks still run.
CREATE OR REPLACE FUNCTION quorum_private.whole_families(site uuid, ids uuid[])
RETURNS boolean LANGUAGE sql STABLE AS $$
 WITH matched AS (
    SELECT family, count(*) AS n,count(*) FILTER (WHERE person IS NOT NULL) AS hits
    FROM quorum_private.cells LEFT JOIN unnest(ids) person ON patient=person
    WHERE hospital=site GROUP BY family
 )
 SELECT coalesce(bool_and(n>=10 AND hits IN (0,n)) AND sum(hits)=cardinality(ids),false)
 FROM matched
$$;

-- Independent session actors keep count histories separate. The browser
-- allowance survives logout and switching roles. Only the server assigns it.
DROP FUNCTION IF EXISTS quorum_api.visit(text,bytea,bytea);
CREATE OR REPLACE FUNCTION quorum_api.visit(chosen text, ticket bytea, allowance bytea, peer bytea)
RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE person uuid; h uuid:=quorum_private.site();
BEGIN
    IF chosen='researcher' THEN
        INSERT INTO quorum_private.accounts(hospital,email,role,demo)
            VALUES(h,'Visitor '||gen_random_uuid(),chosen,true) RETURNING id INTO person;
        INSERT INTO quorum_private.visitors(person,browser,network) VALUES(person,allowance,peer);
    ELSE
        SELECT id INTO STRICT person FROM quorum_private.accounts
            WHERE hospital=h AND demo AND role=chosen AND NOT blocked FOR SHARE;
    END IF;
    DELETE FROM quorum_private.sessions WHERE expires<=clock_timestamp();
    INSERT INTO quorum_private.sessions VALUES(ticket,person,clock_timestamp()+interval '20 minutes');
END $$;

CREATE OR REPLACE FUNCTION quorum_api.members(token bytea) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts := quorum_private.authorize(token,'admin');
BEGIN
    RETURN (SELECT jsonb_agg(jsonb_build_object('email',email,'role',role,'self',id=a.id,
        'status',CASE WHEN blocked THEN 'Blocked' ELSE 'Active' END) ORDER BY role)
        FROM quorum_private.accounts WHERE hospital=a.hospital AND demo AND email='Demo '||role);
END $$;

-- Bound follow-ups as well as new questions, even across cookie changes.
-- Checked under the global spend lock before each new reservation.
CREATE OR REPLACE FUNCTION quorum_private.network_full(person_id uuid, today date) RETURNS boolean
LANGUAGE sql STABLE AS $$
    SELECT network IS NULL OR (
        SELECT count(*) FROM quorum_private.visitors v
        JOIN quorum_private.drafts d ON d.owner=v.person
        JOIN quorum_private.ai_spend s ON s.draft=d.id
        WHERE v.network=me.network AND s.charged=today AND s.micros>0
    )>=60 FROM quorum_private.visitors me WHERE person=person_id
$$;

CREATE OR REPLACE FUNCTION quorum_private.allowance(person_id uuid) RETURNS text
LANGUAGE sql STABLE AS $$
    SELECT CASE WHEN (SELECT count(*) FROM quorum_private.visitors v
        JOIN quorum_private.drafts d ON d.owner=v.person
        WHERE v.browser=(SELECT browser FROM quorum_private.visitors WHERE person=person_id))>=30
        THEN 'visitor_limit'
      WHEN quorum_private.network_full(person_id,(clock_timestamp() AT TIME ZONE 'UTC')::date)
        OR (SELECT count(*) FROM quorum_private.visitors v
          JOIN quorum_private.drafts d ON d.owner=v.person
          WHERE v.network=(SELECT network FROM quorum_private.visitors WHERE person=person_id)
          AND d.started=(clock_timestamp() AT TIME ZONE 'UTC')::date)>=30
        THEN 'network_limit'
      WHEN (SELECT coalesce(sum(micros),0)+6000 FROM quorum_private.ai_spend
          WHERE charged=(clock_timestamp() AT TIME ZONE 'UTC')::date)>1000000
        THEN 'daily_limit' END
$$;
CREATE OR REPLACE FUNCTION quorum_api.allowance(ticket bytea) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts:=quorum_private.authorize(ticket,'researcher');
BEGIN
    RETURN quorum_private.allowance(a.id);
END $$;

CREATE OR REPLACE FUNCTION quorum_api.new_draft(token bytea,question text,v bigint) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts:=quorum_private.authorize(token,'researcher');
    result uuid; hours int; visitor_key bytea; peer bytea; born timestamptz:=clock_timestamp();
BEGIN
    SELECT browser,network INTO STRICT visitor_key,peer FROM quorum_private.visitors WHERE person=a.id;
    SELECT draft_hours INTO hours FROM quorum_private.ai_policy WHERE hospital=a.hospital AND demo
      AND chosen IS NOT NULL AND version=v FOR SHARE;
    IF NOT FOUND THEN RETURN NULL; END IF;
    PERFORM pg_advisory_xact_lock(7,hashtext(encode(visitor_key,'hex')));
    PERFORM pg_advisory_xact_lock(8,hashtext(encode(peer,'hex')));
    IF quorum_private.allowance(a.id) IS NOT NULL THEN RETURN NULL; END IF;
    INSERT INTO quorum_private.drafts(hospital,owner,state,data,deadline,demo_session,created,expires,policy_version)
    VALUES(a.hospital,a.id,'thinking',jsonb_build_object('question',question,'steps','[]'::jsonb),
           clock_timestamp()+interval '20 seconds',token,born,born+make_interval(hours=>hours),v) RETURNING id INTO result;
    RETURN result;
END $$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA quorum_private FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA quorum_api FROM PUBLIC;
