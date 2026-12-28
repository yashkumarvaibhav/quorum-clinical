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

ALTER TABLE quorum_private.decisions ADD COLUMN IF NOT EXISTS actor uuid;
ALTER TABLE quorum_private.decisions ADD COLUMN IF NOT EXISTS seq bigint GENERATED ALWAYS AS IDENTITY;

ALTER TABLE quorum_private.background ADD COLUMN IF NOT EXISTS description text;
ALTER TABLE quorum_private.decisions ADD COLUMN IF NOT EXISTS known_group text;
CREATE INDEX IF NOT EXISTS earlier_answers ON quorum_private.decisions(hospital,release_id,seq DESC)
    WHERE reason='released';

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
      WHEN g.rule='conflict' THEN 'We left out conflicting medicine labels and records that may describe supplies or allergies.'
      WHEN g.rule='drug' THEN 'Some products lack a known ingredient and cannot match a medicine by name.'
      WHEN g.source='patients' AND g.rule='sex' THEN 'Missing sex cannot match a sex filter.'
      WHEN g.source='patients' THEN 'People whose age is unknown on the chosen date cannot meet an age limit.'
      WHEN g.rule IN ('start','date') THEN 'Undated events cannot establish timing.'
      WHEN g.rule='parent' THEN 'Events without a linked patient are excluded.'
      WHEN g.rule IN ('chronology','protein_chronology') THEN 'Events outside the recorded lifespan are excluded.'
      WHEN g.rule IN ('unit','index') THEN 'Results with unsupported or missing units cannot be compared.'
      WHEN g.rule IN ('range','count','protein') THEN 'We left out lab values with questionable units or measurements.'
      WHEN g.rule='number' THEN 'Missing or invalid numbers cannot be compared.'
      WHEN g.source='observations' THEN 'For tests without a usable number, only the occurrence of the test is known.'
      ELSE 'Some records lack a usable clinical code.' END AS notice
    FROM quorum_private.gaps g
    WHERE g.hospital=site AND (
      (g.source='patients' AND CASE WHEN g.rule='sex' THEN p->>'sex' IS NOT NULL
        ELSE p->>'min_age' IS NOT NULL OR p->>'max_age' IS NOT NULL END)
      OR EXISTS (SELECT FROM requested q WHERE
        (g.source='medications' AND ((q.kind='drug' AND g.rule IN ('drug','start','parent','chronology','conflict')) OR (q.kind='product' AND g.code=q.term)))
        OR (g.source='observations' AND q.kind='lab' AND g.code=q.term)
        OR (g.source='conditions' AND q.kind='diagnosis' AND g.code=q.term)))
    UNION
    SELECT 'First and latest comparisons use the first or last usable day in the window. Every usable reading that day must pass.'
    WHERE EXISTS (SELECT FROM jsonb_array_elements((p->'all') || (p->'any')) e WHERE e->>'op' IS NOT NULL AND ((e->>'first')::boolean OR (e->>'latest')::boolean))
    UNION
    SELECT 'An exclusion means no matching event was recorded during the time you chose.'
    WHERE EXISTS (SELECT FROM jsonb_array_elements((p->'all') || (p->'any')) e WHERE (e->>'exclude')::boolean)
)
SELECT coalesce(jsonb_agg(notice ORDER BY notice),'[]') FROM notices
$$;

-- Fold the parity of member occurrences into 1,280 bits. Each person can
-- flip only one bit. Collisions can only cause extra exact comparisons.
-- Use a stable mapping across server upgrades, including for historical rows.
CREATE OR REPLACE FUNCTION quorum_private.parity(ids uuid[]) RETURNS bit(1280)
LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE AS $$
 SELECT coalesce(bit_xor(set_bit(0::bit(1280),
      ('x'||left(md5(person::text),7))::bit(28)::int % 1280,1)),0::bit(1280))
 FROM unnest(ids) person
$$;

ALTER TABLE quorum_private.releases ADD COLUMN IF NOT EXISTS mask bit(1280)
    GENERATED ALWAYS AS (quorum_private.parity(members)) STORED;
ALTER TABLE quorum_private.background ADD COLUMN IF NOT EXISTS mask bit(1280)
    GENERATED ALWAYS AS (quorum_private.parity(members)) STORED;
ALTER TABLE quorum_private.releases ADD COLUMN IF NOT EXISTS population int
    GENERATED ALWAYS AS (cardinality(members)) STORED;
ALTER TABLE quorum_private.background ADD COLUMN IF NOT EXISTS population int
    GENERATED ALWAYS AS (cardinality(members)) STORED;
CREATE INDEX IF NOT EXISTS release_population ON quorum_private.releases(hospital,population);
CREATE INDEX IF NOT EXISTS known_population ON quorum_private.background(hospital,population);

-- For A+B-C, a nonzero contribution may have magnitude two. An odd
-- contribution is necessarily nonzero regardless of the sign placement.
-- Nine exposed people can disturb at most nine of ten disjoint bands.
-- Join on the remaining equal band, then verify using the full UUIDs.
CREATE OR REPLACE FUNCTION quorum_private.small_combination(site uuid, ids uuid[])
RETURNS boolean LANGUAGE sql STABLE SET jit=off AS $$
WITH candidate AS MATERIALIZED (
    SELECT quorum_private.parity(ids) mask, cardinality(ids) n
), earlier AS MATERIALIZED (
    SELECT row_number() OVER () seq, g.members, g.mask, g.mask # c.mask target,
        g.population n, bit_count(g.mask) ones, bit_count(g.mask # c.mask) needed,
        -- At least one earlier group must touch the candidate or ten
        -- contributions survive. Probe directly only on short arrays.
        CASE WHEN c.n BETWEEN 10 AND 40 AND g.population<=80
            THEN g.members && ids ELSE true END touches
    FROM (
        SELECT members,mask,population FROM quorum_private.releases WHERE hospital=site
        UNION ALL
        SELECT members,mask,population FROM quorum_private.background WHERE hospital=site
    ) g CROSS JOIN candidate c
    WHERE g.mask<>c.mask OR g.members<>ids
), possible AS MATERIALIZED (
    SELECT seq,mask,target,n,ones,needed,touches FROM earlier
    WHERE EXISTS (SELECT FROM (SELECT DISTINCT ones FROM earlier) sizes
                  WHERE abs(needed-sizes.ones)<=9)
), pairs AS (
    SELECT DISTINCT hit.seq first_id,hit.other second_id
    FROM generate_series(1,1280,128) band
    CROSS JOIN LATERAL (
        SELECT x.seq,y.seq other FROM possible x JOIN possible y
          ON substring(x.target FROM band FOR 128)=substring(y.mask FROM band FOR 128)
        WHERE x.touches AND (x.seq<y.seq OR (NOT y.touches AND x.seq<>y.seq))
          AND abs(x.needed-y.ones)<=9 AND abs(y.needed-x.ones)<=9
          AND (abs(cardinality(ids)-x.n-y.n)<=18 OR abs(cardinality(ids)-abs(x.n-y.n))<=18)
          AND bit_count(x.target # y.mask)<10
        OFFSET 0
    ) hit
)
SELECT EXISTS (
    SELECT FROM pairs p JOIN earlier a ON a.seq=p.first_id JOIN earlier b ON b.seq=p.second_id
    WHERE a.members<>b.members AND EXISTS (
        SELECT FROM (
            SELECT count(*) FILTER (WHERE s<>2*i) minus_i,
                   count(*) FILTER (WHERE s<>2*j) minus_j,
                   count(*) FILTER (WHERE s<>2*k) minus_k
            FROM (
                SELECT person,count(*) s,count(*) FILTER (WHERE src=1) i,
                    count(*) FILTER (WHERE src=2) j,count(*) FILTER (WHERE src=3) k
                FROM (
                    SELECT unnest(ids) person,1 src
                    UNION ALL SELECT unnest(a.members),2
                    UNION ALL SELECT unnest(b.members),3
                ) contributions GROUP BY person
            ) weights
        ) exact WHERE minus_i BETWEEN 1 AND 9 OR minus_j BETWEEN 1 AND 9 OR minus_k BETWEEN 1 AND 9
    )
)
$$;

-- Hold the shared publication lock for both reads. Serialize only the decision.
DROP FUNCTION IF EXISTS quorum_api.ask(jsonb);
DROP FUNCTION IF EXISTS quorum_private.decide(uuid,jsonb,text,uuid[]);
CREATE OR REPLACE FUNCTION quorum_private.decide_group(site uuid,p jsonb,origin text,expected uuid[],requesters uuid[])
RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE
    ids uuid[] := quorum_private.cohort(site,p);
    n integer := cardinality(ids);
    previous record;
    signature bit(1280);
    changed integer;
    known text;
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
        signature := quorum_private.parity(ids);
        FOR previous IN
            SELECT id,members,description FROM (
                SELECT id,members,mask,population,NULL::text description FROM quorum_private.releases WHERE hospital=site
                UNION ALL
                SELECT NULL,members,mask,population,description FROM quorum_private.background WHERE hospital=site
            ) candidates WHERE population BETWEEN n-9 AND n+9
              AND bit_count(mask # signature)<10 ORDER BY id,description='All patients' DESC NULLS LAST,description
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
                known := previous.description;
                EXIT;
            END IF;
            changed := NULL;
        END LOOP;
        IF outcome='released' AND quorum_private.small_combination(site,ids) THEN
            outcome := 'small_combination';
            reference_id := NULL;
        END IF;
        IF outcome='released' AND (session_user::text LIKE 'quorum_demo_public_%' OR origin='public_example') THEN
            IF NOT quorum_private.whole_families(site,ids) THEN
                outcome := 'protected_group';
                reference_id := NULL;
            END IF;
        END IF;
        IF outcome='released' AND reference_id IS NULL THEN
            INSERT INTO quorum_private.releases(hospital,members) VALUES(site,ids) RETURNING id INTO reference_id;
        END IF;
    END IF;
    INSERT INTO quorum_private.decisions(hospital,snapshot,source,plan,reason,release_id,difference,actor,known_group,report,revision)
      SELECT site,snapshot_digest,origin,p,outcome,reference_id,changed,requester,known,c.report,c.revision
      FROM quorum_private.sites LEFT JOIN quorum_private.current_review c USING(hospital)
      CROSS JOIN unnest(requesters) requester WHERE hospital=site;
    IF outcome='membership_mismatch' THEN RETURN '{"status":"unavailable"}'; END IF;
    IF session_user::text LIKE 'quorum_demo_%' AND outcome IN ('small_difference','small_combination') THEN
        RETURN '{"status":"refused","reason":"Too close to another group."}';
    END IF;
    IF outcome<>'released' THEN RETURN '{"status":"refused","reason":"Privacy rules prevent release."}'; END IF;
    RETURN jsonb_build_object('status','released','count',n,'recount',cardinality(verified),'verified',true,
        'held_tests',ARRAY(
            SELECT DISTINCT g.code FROM quorum_private.gaps g
            JOIN jsonb_array_elements(jsonb_build_array(p->'anchor') || (p->'all') || (p->'any')) e
              ON e->>'kind'='lab' AND g.code=e->>'term'
            WHERE g.hospital=site AND g.source='observations' ORDER BY g.code
        ),
        'limitations',quorum_private.coverage(site,p));
END $$;

CREATE OR REPLACE FUNCTION quorum_private.decide(site uuid,p jsonb,origin text,expected uuid[] DEFAULT NULL,requester uuid DEFAULT NULL)
RETURNS jsonb LANGUAGE sql AS $$
    SELECT quorum_private.decide_group(site,p,origin,expected,ARRAY[requester])
$$;

REVOKE ALL ON ALL FUNCTIONS IN SCHEMA quorum_private FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA quorum_api FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA quorum_private FROM PUBLIC;
