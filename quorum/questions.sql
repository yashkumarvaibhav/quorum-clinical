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

-- Relational division. Each required event must match at least once.
-- Criterion zero is the first dated anchor, chosen before age filtering.
CREATE OR REPLACE FUNCTION quorum_private.cohort(site uuid, p jsonb)
RETURNS uuid[] LANGUAGE sql STABLE AS $$
WITH criteria AS (
    SELECT i, e->>'kind' AS kind, e->>'term' AS term, e->>'when' AS timing,
           e->>'op' AS op, (e->>'value')::numeric AS threshold, e->>'unit' AS unit
    FROM jsonb_array_elements((p->'all')) WITH ORDINALITY AS x(e,i)
), rules AS (
    SELECT * FROM criteria
    UNION ALL
    SELECT 0, a->>'kind', a->>'term', 'any', a->>'op', (a->>'value')::numeric, a->>'unit'
    FROM (SELECT p->'anchor' AS a) s WHERE a <> 'null'::jsonb
), hits AS MATERIALIZED (
    SELECT r.patient,r.day,r.age,q.i,q.timing
    FROM rules q JOIN quorum_private.records r ON r.hospital=site AND r.patient IS NOT NULL
    AND r.source=CASE q.kind WHEN 'diagnosis' THEN 'conditions' WHEN 'lab' THEN 'observations'
                    WHEN 'product' THEN 'medications' WHEN 'drug' THEN 'medications' END
    AND CASE WHEN q.kind='drug' THEN q.term=ANY(string_to_array(r.ingredients,'+'))
             ELSE r.code=q.term END
    WHERE (r.disposition='kept' OR (q.kind='product' AND r.rule='drug')
       OR (q.kind='lab' AND q.op IS NULL AND r.day IS NOT NULL
           AND r.rule NOT IN ('chronology','protein_chronology')))
    AND (q.op IS NULL OR (r.unit=q.unit AND CASE q.op
        WHEN '>' THEN r.measurement>q.threshold WHEN '>=' THEN r.measurement>=q.threshold
        WHEN '=' THEN r.measurement=q.threshold WHEN '<' THEN r.measurement<q.threshold
        WHEN '<=' THEN r.measurement<=q.threshold END))
), first_dates AS (
    SELECT DISTINCT ON (patient) patient,day,age FROM hits
    WHERE i=0 AND day IS NOT NULL ORDER BY patient,day
), eligible AS (
    SELECT r.patient
    FROM quorum_private.records r LEFT JOIN first_dates a USING(patient)
    LEFT JOIN hits h ON h.patient=r.patient AND h.i>0 AND CASE h.timing
       WHEN 'any' THEN true WHEN 'before' THEN h.day<a.day WHEN 'after' THEN h.day>a.day
       WHEN 'on_or_before' THEN h.day<=a.day WHEN 'on_or_after' THEN h.day>=a.day
       WHEN 'same' THEN h.day=a.day END
    WHERE r.hospital=site AND r.source='patients' AND r.patient IS NOT NULL
      AND (p->>'sex' IS NULL OR r.sex=p->>'sex')
      AND (p->>'anchor' IS NULL OR a.day IS NOT NULL)
      AND (p->>'min_age' IS NULL OR a.age>=(p->>'min_age')::integer)
      AND (p->>'max_age' IS NULL OR a.age<=(p->>'max_age')::integer)
    GROUP BY r.patient HAVING count(DISTINCT h.i)=jsonb_array_length(p->'all')
)
SELECT ARRAY(SELECT patient FROM eligible ORDER BY patient)
$$;

-- Independent walk. Visit each person's relevant records chronologically.
-- For each condition remember earliest/latest days and any anchor-day match.
CREATE OR REPLACE FUNCTION quorum_private.recount(site uuid,p jsonb)
RETURNS uuid[] LANGUAGE plpgsql STABLE AS $$
DECLARE
    rules jsonb[] := ARRAY(SELECT jsonb_array_elements(jsonb_build_array(p->'anchor') || (p->'all')));
    codes text[] := ARRAY(SELECT e->>'term' FROM unnest(rules) e WHERE e->>'kind'<>'drug');
    drugs text[] := ARRAY(SELECT e->>'term' FROM unnest(rules) e WHERE e->>'kind'='drug');
    person uuid;
    result uuid[] := '{}';
    found_event boolean[];
    earliest date[];
    latest date[];
    same_day boolean[];
    anchor_day date;
    anchor_age integer;
    sex_ok boolean;
    ok boolean;
    r record;
    i integer;
    e jsonb;
    term text;
    comparison integer;
BEGIN
    FOR r IN
        SELECT patient,source,disposition,rule,day,age,sex,ingredients,code,unit,measurement
        FROM quorum_private.records
        WHERE hospital=site AND patient IS NOT NULL AND
          (source='patients' OR code=ANY(codes) OR
           (source='medications' AND EXISTS (
             SELECT FROM unnest(drugs) d WHERE strpos('+'||ingredients||'+','+'||d||'+')>0)))
        UNION ALL
        SELECT NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL,NULL
        ORDER BY patient NULLS LAST, day NULLS LAST
    LOOP
        -- The final null row flushes the last patient.
        IF r.patient IS DISTINCT FROM person THEN
            ok := sex_ok AND (rules[1]='null'::jsonb OR anchor_day IS NOT NULL);
            IF p->>'min_age' IS NOT NULL THEN ok := ok AND anchor_age >= (p->>'min_age')::int; END IF;
            IF p->>'max_age' IS NOT NULL THEN ok := ok AND anchor_age <= (p->>'max_age')::int; END IF;
            FOR i IN 2..cardinality(rules) LOOP
                ok := ok AND found_event[i] AND CASE rules[i]->>'when'
                    WHEN 'before' THEN earliest[i]<anchor_day
                    WHEN 'after' THEN latest[i]>anchor_day
                    WHEN 'on_or_before' THEN earliest[i]<=anchor_day
                    WHEN 'on_or_after' THEN latest[i]>=anchor_day
                    WHEN 'same' THEN same_day[i] OR latest[i]=anchor_day
                    ELSE true END;
            END LOOP;
            IF ok THEN result := array_append(result,person); END IF;
            person := r.patient;
            sex_ok := false;
            anchor_day := NULL;
            anchor_age := NULL;
            found_event := '{}';
            earliest := '{}';
            latest := '{}';
            same_day := '{}';
        END IF;
        EXIT WHEN r.patient IS NULL;
        IF r.source='patients' THEN
            sex_ok := p->>'sex' IS NULL OR p->>'sex'=r.sex;
            CONTINUE;
        END IF;
        FOR i IN 1..cardinality(rules) LOOP
            e := rules[i];
            CONTINUE WHEN e='null'::jsonb OR (i=1 AND (anchor_day IS NOT NULL OR r.day IS NULL));
            term := e->>'term';
            CASE e->>'kind'
                WHEN 'drug' THEN
                    CONTINUE WHEN r.source<>'medications' OR r.disposition<>'kept'
                      OR coalesce(strpos('+'||r.ingredients||'+','+'||term||'+'),0)=0;
                WHEN 'product' THEN
                    CONTINUE WHEN r.source<>'medications' OR r.code IS DISTINCT FROM term
                      OR (r.disposition<>'kept' AND r.rule<>'drug');
                WHEN 'diagnosis' THEN
                    CONTINUE WHEN r.source<>'conditions' OR r.code IS DISTINCT FROM term OR r.disposition<>'kept';
                WHEN 'lab' THEN
                    CONTINUE WHEN r.source<>'observations' OR r.code IS DISTINCT FROM term OR r.day IS NULL
                      OR r.rule IN ('chronology','protein_chronology');
                    IF e->>'op' IS NOT NULL THEN
                        CONTINUE WHEN r.disposition<>'kept' OR r.measurement IS NULL OR r.unit IS DISTINCT FROM (e->>'unit');
                        comparison := sign(r.measurement-(e->>'value')::numeric);
                        CONTINUE WHEN CASE e->>'op'
                            WHEN '>' THEN comparison<>1 WHEN '>=' THEN comparison<0 WHEN '=' THEN comparison<>0
                            WHEN '<' THEN comparison<>-1 WHEN '<=' THEN comparison>0 ELSE true END;
                    END IF;
            END CASE;
            IF i=1 THEN
                anchor_day := r.day;
                anchor_age := r.age;
                FOR j IN 2..cardinality(rules) LOOP
                    same_day[j] := latest[j]=anchor_day;
                END LOOP;
            ELSE
                found_event[i] := true;
                earliest[i] := coalesce(earliest[i],r.day);
                latest[i] := coalesce(r.day,latest[i]);
                IF r.day=anchor_day THEN same_day[i] := true; END IF;
            END IF;
        END LOOP;
    END LOOP;
    RETURN result;
END $$;

-- Only site-level coverage flags may accompany released counts.
CREATE TABLE IF NOT EXISTS quorum_private.gaps (
    hospital uuid REFERENCES quorum_private.sites,
    source text NOT NULL, code text, rule text NOT NULL
);

CREATE OR REPLACE FUNCTION quorum_private.coverage(site uuid,p jsonb)
RETURNS jsonb LANGUAGE sql STABLE AS $$
WITH requested AS (
    SELECT e->>'kind' kind,e->>'term' term,e->>'op' op
    FROM jsonb_array_elements(jsonb_build_array(p->'anchor') || (p->'all')) e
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
)
SELECT coalesce(jsonb_agg(notice ORDER BY notice),'[]') FROM notices
$$;

-- Called in the publication transaction or under the API hospital lock.
CREATE OR REPLACE FUNCTION quorum_private.decide(site uuid,p jsonb,origin text,expected uuid[] DEFAULT NULL)
RETURNS jsonb LANGUAGE plpgsql AS $$
DECLARE
    ids uuid[] := quorum_private.cohort(site,p);
    n integer := cardinality(ids);
    previous record;
    changed integer;
    reference_id bigint;
    outcome text := 'released';
BEGIN
    IF ids IS NULL OR ids IS DISTINCT FROM quorum_private.recount(site,p)
       OR (expected IS NOT NULL AND expected IS DISTINCT FROM ids) THEN
        outcome := 'membership_mismatch';
    ELSIF n<10 THEN
        outcome := 'below_minimum';
    ELSE
        FOR previous IN SELECT id,members FROM quorum_private.releases
                         WHERE hospital=site AND abs(cardinality(members)-n)<10 ORDER BY id
        LOOP
            IF previous.members=ids THEN
                reference_id := previous.id;
                EXIT;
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
        IF reference_id IS NULL THEN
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
    -- Separate statement after waiting: READ COMMITTED sees the winner's commit.
    PERFORM pg_advisory_xact_lock(1,hashtext(site::text));
    RETURN quorum_private.decide(site,p,'api');
END $$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA quorum_private FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA quorum_api FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA quorum_private FROM PUBLIC;
