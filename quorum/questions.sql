-- Private implementation. The only public entry point is granted by provision().
CREATE SCHEMA IF NOT EXISTS quorum_api;
REVOKE ALL ON SCHEMA quorum_api FROM PUBLIC;

CREATE TABLE IF NOT EXISTS quorum_private.readers (
    login name PRIMARY KEY,
    hospital uuid NOT NULL REFERENCES quorum_private.sites
);
CREATE TABLE IF NOT EXISTS quorum_private.releases (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    hospital uuid NOT NULL REFERENCES quorum_private.sites,
    members uuid[] NOT NULL CHECK(cardinality(members)>=10),
    released_at timestamptz NOT NULL DEFAULT clock_timestamp()
);
-- Public background totals are constraints, never answers. They can be close
-- to one another and even to an answer previously released on another load.
CREATE TABLE IF NOT EXISTS quorum_private.background (
    hospital uuid NOT NULL REFERENCES quorum_private.sites,
    members uuid[] NOT NULL
);
CREATE TABLE IF NOT EXISTS quorum_private.decisions (
    hospital uuid NOT NULL REFERENCES quorum_private.sites,
    decided_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    snapshot bytea NOT NULL,
    source text NOT NULL,
    plan jsonb NOT NULL,
    reason text NOT NULL,
    release_id bigint REFERENCES quorum_private.releases,
    difference integer
);

-- Only site-level coverage flags may accompany released counts.
CREATE TABLE IF NOT EXISTS quorum_private.gaps (
    hospital uuid REFERENCES quorum_private.sites,
    source text NOT NULL, code text, rule text NOT NULL
);

CREATE OR REPLACE FUNCTION quorum_private.coverage(site uuid,p jsonb)
RETURNS jsonb LANGUAGE sql STABLE AS $$
WITH requested AS (
    SELECT e->>'kind' kind,e->>'term' term,e->>'op' op
    FROM jsonb_array_elements(jsonb_build_array(p->'anchor') || (p->'all') || (p->'any')) e
), notices AS (
    SELECT DISTINCT CASE
      WHEN g.rule='drug' THEN 'Unmapped products have no usable ingredient. Search by product code.'
      WHEN g.source='patients' AND g.rule='sex' THEN 'Missing sex cannot match a sex filter.'
      WHEN g.source='patients' THEN 'Missing age at the anchor cannot match age limits.'
      WHEN g.rule IN ('start','date') THEN 'Undated events cannot establish timing.'
      WHEN g.rule='parent' THEN 'Events without a linked patient are excluded.'
      WHEN g.rule IN ('chronology','protein_chronology') THEN 'Tests outside the recorded lifespan are excluded.'
      WHEN g.rule IN ('unit','index') THEN 'Results with unsupported or missing units cannot be compared.'
      WHEN g.rule IN ('range','count','protein') THEN 'Flagged scales or counts are excluded from value comparisons.'
      WHEN g.rule='number' THEN 'Missing or invalid numbers cannot be compared.'
      WHEN g.source='observations' THEN 'Unmapped or text tests can establish occurrence only.'
      ELSE 'Some records lack a usable clinical code.' END AS notice
    FROM quorum_private.gaps g
    WHERE g.hospital=site AND (
      (g.source='patients' AND CASE WHEN g.rule='sex' THEN p->>'sex' IS NOT NULL
        ELSE p->>'min_age' IS NOT NULL OR p->>'max_age' IS NOT NULL END)
      OR EXISTS (SELECT FROM requested q WHERE
        (g.source='medications' AND ((q.kind='drug' AND g.rule IN ('drug','start','parent')) OR (q.kind='product' AND g.code=q.term)))
        OR (g.source='observations' AND q.kind='lab' AND g.code=q.term)
        OR (g.source='conditions' AND q.kind='diagnosis' AND g.code=q.term)))
    UNION
    SELECT 'Exclusion means no matching event was recorded in the selected data and time window.'
    WHERE EXISTS (SELECT FROM jsonb_array_elements((p->'all') || (p->'any')) e WHERE (e->>'exclude')::boolean)
)
SELECT coalesce(jsonb_agg(notice ORDER BY notice),'[]') FROM notices
$$;

-- Hold the shared publication lock for both reads. Serialize only the decision.
CREATE OR REPLACE FUNCTION quorum_private.decide(site uuid,p jsonb,origin text,expected uuid[] DEFAULT NULL)
RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE
    ids uuid[] := quorum_private.cohort(site,p);
    n integer := cardinality(ids);
    previous record;
    changed integer;
    reference_id bigint;
    verified uuid[] := quorum_private.recount(site,p);
    outcome text := 'released';
BEGIN
    -- A fresh READ COMMITTED statement after the wait sees earlier decisions.
    PERFORM pg_advisory_xact_lock(1,hashtext(site::text));
    IF ids IS NULL OR ids IS DISTINCT FROM verified OR (expected IS NOT NULL AND expected IS DISTINCT FROM ids) THEN
        outcome := 'membership_mismatch';
    ELSIF n<10 THEN
        outcome := 'below_minimum';
    ELSE
        FOR previous IN
            SELECT id,members FROM (
                SELECT id,members FROM quorum_private.releases WHERE hospital=site
                UNION ALL
                SELECT NULL,members FROM quorum_private.background WHERE hospital=site
            ) candidates WHERE abs(cardinality(members)-n)<10 ORDER BY id
        LOOP
            IF previous.members=ids THEN
                reference_id := coalesce(previous.id,reference_id);
                CONTINUE;
            END IF;
            SELECT count(*) INTO changed FROM (
              (SELECT unnest(ids) EXCEPT SELECT unnest(previous.members))
              UNION ALL
              (SELECT unnest(previous.members) EXCEPT SELECT unnest(ids))
            ) delta;
            IF changed BETWEEN 1 AND 9 THEN
                outcome := 'small_difference';
                reference_id := previous.id;
                EXIT;
            END IF;
            changed := NULL;
        END LOOP;
        IF outcome='released' AND reference_id IS NULL THEN
            INSERT INTO quorum_private.releases(hospital,members) VALUES(site,ids) RETURNING id INTO reference_id;
        END IF;
    END IF;
    INSERT INTO quorum_private.decisions(hospital,snapshot,source,plan,reason,release_id,difference)
      SELECT site,snapshot_digest,origin,p,outcome,reference_id,changed FROM quorum_private.sites WHERE hospital=site;
    IF outcome='membership_mismatch' THEN RETURN '{"status":"unavailable"}'; END IF;
    IF outcome<>'released' THEN RETURN '{"status":"refused","reason":"Privacy rules prevent release."}'; END IF;
    RETURN jsonb_build_object('status','released','count',n,'verified',true,
        'limitations',quorum_private.coverage(site,p));
END $$;

CREATE OR REPLACE FUNCTION quorum_api.ask(p jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE site uuid;
BEGIN
    IF current_setting('transaction_isolation') <> 'read committed' THEN
        RAISE EXCEPTION 'Require read committed';
    END IF;
    -- A shared publication lock keeps DDL and snapshot swaps out of a query.
    PERFORM pg_advisory_xact_lock_shared(hashtext('quorum.publish'));
    SELECT hospital INTO STRICT site FROM quorum_private.readers WHERE login=session_user;
    RETURN quorum_private.decide(site,p,'api');
END $$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA quorum_private FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA quorum_api FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA quorum_private FROM PUBLIC;
