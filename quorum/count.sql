-- Match a selector to the narrowest lossless event index.
CREATE OR REPLACE FUNCTION quorum_private.event_kind(e jsonb,anchor boolean,compact boolean)
RETURNS text LANGUAGE sql IMMUTABLE AS $$
    SELECT CASE WHEN compact AND NOT anchor AND e->>'when'='any' AND e->>'kind'='drug'
                    AND (e->>'min_count')::int=1 THEN 'ever_drug'
              WHEN NOT anchor AND e->>'when'='any' AND e->>'op' IS NOT NULL
                AND e->>'term' NOT IN ('2885-2','10834-0')
             THEN CASE WHEN (e->>'first')::boolean THEN 'first_lab'
                       WHEN (e->>'latest')::boolean THEN 'last_lab'
                       WHEN compact AND (e->>'min_count')::int=1 AND e->>'upper_op' IS NULL
                          AND e->>'op' IN ('>','>=') THEN 'high_lab'
                       WHEN compact AND (e->>'min_count')::int=1 AND e->>'upper_op' IS NULL
                          AND e->>'op' IN ('<','<=') THEN 'low_lab'
                       ELSE e->>'kind' END
             ELSE e->>'kind' END
$$;

-- Primary path: relational division on the indexed event projection.
CREATE OR REPLACE FUNCTION quorum_private.cohort(site uuid,p jsonb)
RETURNS uuid[] LANGUAGE plpgsql STABLE SET jit=off SET plan_cache_mode=force_custom_plan AS $$
DECLARE compact boolean := (SELECT h.compact FROM quorum_private.sites h WHERE hospital=site);
    single jsonb := p->'all'->0;
BEGIN
-- Positive single selectors without a demographic filter need no vote table.
-- Projection rows are already linked to a patient in this hospital.
IF p->>'anchor' IS NULL AND p->>'sex' IS NULL AND jsonb_array_length(p->'all')=1
  AND jsonb_array_length(p->'any')=0 AND NOT (single->>'exclude')::boolean
  AND NOT (single->>'first')::boolean AND NOT (single->>'latest')::boolean
  AND (single->>'min_count')::int=1 AND single->>'upper_op' IS NULL THEN
    RETURN ARRAY(SELECT DISTINCT r.patient FROM quorum_private.events r
        WHERE r.hospital=site AND r.kind=quorum_private.event_kind(single,false,compact)
          AND r.term=ANY(ARRAY(SELECT jsonb_array_elements_text(single->'terms')))
          AND (single->>'op' IS NULL OR (r.unit=single->>'unit' AND CASE single->>'op'
            WHEN '>' THEN r.measurement>(single->>'value')::numeric
            WHEN '>=' THEN r.measurement>=(single->>'value')::numeric
            WHEN '=' THEN r.measurement=(single->>'value')::numeric
            WHEN '<' THEN r.measurement<(single->>'value')::numeric
            WHEN '<=' THEN r.measurement<=(single->>'value')::numeric END))
        ORDER BY r.patient);
END IF;
RETURN (WITH rules AS MATERIALIZED (
    SELECT i, quorum_private.event_kind(e,i=1,compact) kind, ARRAY(SELECT jsonb_array_elements_text(e->'terms')) terms,
        e->>'when' timing, (e->>'within_days')::int span, (e->>'min_count')::int minimum,
        (e->>'exclude')::boolean negative, (e->>'latest')::boolean latest,
        (e->>'first')::boolean earliest, (e->>'distinct_days')::boolean separate,
        e->>'upper_op' upper_op, (e->>'upper_value')::numeric ceiling,
        e->>'op' op, e->>'unit' unit, (e->>'value')::numeric threshold
    FROM jsonb_array_elements(jsonb_build_array(p->'anchor') || (p->'all') || (p->'any'))
        WITH ORDINALITY x(e,i) WHERE e<>'null' LIMIT 9
), anchor AS (
    SELECT DISTINCT ON (r.patient) r.patient,r.day,r.age
    FROM rules q JOIN quorum_private.events r
       ON r.hospital=site AND r.kind=q.kind AND r.term=ANY(q.terms)
    WHERE q.i=1 AND r.day IS NOT NULL AND (q.op IS NULL OR (r.unit=q.unit AND CASE q.op
        WHEN '>' THEN r.measurement>q.threshold WHEN '>=' THEN r.measurement>=q.threshold
        WHEN '=' THEN r.measurement=q.threshold WHEN '<' THEN r.measurement<q.threshold
        WHEN '<=' THEN r.measurement<=q.threshold END
        AND CASE q.upper_op WHEN '<' THEN r.measurement<q.ceiling
            WHEN '<=' THEN r.measurement<=q.ceiling ELSE true END))
    ORDER BY r.patient,CASE WHEN q.latest THEN r.day END DESC,r.day
), people AS MATERIALIZED (
    SELECT r.patient,a.day
    FROM quorum_private.records r LEFT JOIN anchor a USING(patient)
    WHERE r.hospital=site AND r.source='patients' AND r.patient IS NOT NULL
      AND (p->>'sex' IS NULL OR r.sex=p->>'sex')
      AND (p->>'anchor' IS NULL OR a.day IS NOT NULL)
      AND (p->>'min_age' IS NULL OR a.age>=(p->>'min_age')::integer)
      AND (p->>'max_age' IS NULL OR a.age<=(p->>'max_age')::integer)
), timed AS NOT MATERIALIZED (
    SELECT q.i,q.minimum,q.latest,q.earliest,q.separate,r.patient,r.position,r.day,
       (q.op IS NULL OR CASE q.op
        WHEN '>' THEN r.measurement>q.threshold WHEN '>=' THEN r.measurement>=q.threshold
        WHEN '=' THEN r.measurement=q.threshold WHEN '<' THEN r.measurement<q.threshold
        WHEN '<=' THEN r.measurement<=q.threshold END
        AND CASE q.upper_op WHEN '<' THEN r.measurement<q.ceiling
            WHEN '<=' THEN r.measurement<=q.ceiling ELSE true END) passed
    FROM rules q JOIN quorum_private.events r
       ON r.hospital=site AND r.kind=q.kind AND r.term=ANY(q.terms)
    JOIN people a ON a.patient=r.patient
    WHERE q.i>1 AND (q.op IS NULL OR (r.unit=q.unit AND r.measurement IS NOT NULL))
      AND (q.span IS NULL OR abs(r.day-a.day)<=q.span)
      AND CASE q.timing WHEN 'any' THEN true WHEN 'before' THEN r.day<a.day
        WHEN 'after' THEN r.day>a.day WHEN 'on_or_before' THEN r.day<=a.day
        WHEN 'on_or_after' THEN r.day>=a.day WHEN 'same' THEN r.day=a.day END
), satisfied AS MATERIALIZED (
    -- Common occurrence checks need neither ordering nor a row per ingredient.
    SELECT DISTINCT patient,i FROM timed WHERE NOT (latest OR earliest) AND minimum=1 AND passed
    UNION ALL
    SELECT patient,i FROM timed WHERE minimum>1 AND passed
    GROUP BY patient,i,minimum,separate
    HAVING count(DISTINCT CASE WHEN separate THEN day-date '2000-01-01' ELSE position END)>=minimum
    UNION ALL
    -- Rank days before applying the value predicate. Keep every tied reading.
    SELECT patient,i FROM (
        SELECT patient,i,passed,rank() OVER (PARTITION BY patient,i
            ORDER BY CASE WHEN latest THEN day END DESC,day) ordinal
        FROM timed WHERE latest OR earliest
    ) ranked WHERE ordinal=1 GROUP BY patient,i HAVING bool_and(passed)
), votes AS (
    SELECT a.patient, q.i>1+jsonb_array_length(p->'all') alternative,
           (s.patient IS NOT NULL)<>q.negative AS passed
    FROM people a LEFT JOIN rules q ON q.i>1
    LEFT JOIN satisfied s ON s.patient=a.patient AND s.i=q.i
)
SELECT ARRAY(SELECT patient FROM votes GROUP BY patient
    HAVING coalesce(bool_and(passed) FILTER (WHERE NOT alternative),true)
       AND coalesce(bool_or(passed) FILTER (WHERE alternative),true)
    ORDER BY patient));
END $$;

-- The verifier bypasses the projection, using the original disposition, code,
-- ingredient list and per-row validity. A combination is one prescription.
CREATE OR REPLACE FUNCTION quorum_private.history(site uuid,e jsonb)
RETURNS TABLE(person uuid, d date, years int, row_no bigint, reading numeric)
LANGUAGE plpgsql STABLE SET plan_cache_mode=force_custom_plan AS $$
DECLARE
    k text := e->>'kind';
    src text := CASE k WHEN 'diagnosis' THEN 'conditions' WHEN 'lab' THEN 'observations' ELSE 'medications' END;
    ingredients_wanted text[] := ARRAY(SELECT jsonb_array_elements_text(e->'terms'));
BEGIN
    IF k='drug' THEN
        IF (SELECT compact FROM quorum_private.sites WHERE hospital=site) THEN
            RETURN QUERY SELECT patient,day,age,position,NULL::numeric FROM quorum_private.records
            WHERE hospital=site AND source='medications' AND disposition='kept'
              AND ingredients=ANY(ARRAY(SELECT ingredients FROM quorum_private.formulations
                  WHERE hospital=site AND string_to_array(ingredients,'+') && ingredients_wanted));
            RETURN;
        END IF;
        RETURN QUERY SELECT patient,day,age,position,NULL::numeric FROM quorum_private.records
        WHERE hospital=site AND source='medications' AND disposition='kept'
          AND string_to_array(ingredients,'+') && ingredients_wanted;
    ELSE
        RETURN QUERY SELECT patient,day,age,position,measurement FROM quorum_private.records
        WHERE hospital=site AND source=src AND code=e->>'term' AND patient IS NOT NULL
          AND CASE WHEN k='lab' AND e->>'op' IS NULL
                   THEN day IS NOT NULL AND rule NOT IN ('chronology','protein_chronology')
                   WHEN k='lab' THEN disposition='kept' AND unit=e->>'unit' AND measurement IS NOT NULL
                   WHEN k='product' THEN disposition='kept' OR rule='drug'
                   ELSE disposition='kept' END;
        -- Independently read the original restricted rows. A review grants
        -- eligibility by position only, never by a magnitude-wide rewrite.
        IF k='lab' AND e->>'op' IS NOT NULL AND e->>'unit'='g/dL'
          AND e->>'term' IN ('2885-2','10834-0') THEN
            RETURN QUERY SELECT r.patient,r.day,r.age,r.position,
                CASE WHEN r.code='2885-2' THEN r.measurement*0.1 ELSE r.measurement END
            FROM quorum_private.records r
            JOIN quorum_private.current_review c USING(hospital)
            JOIN quorum_private.panel_originals o USING(hospital,report)
            WHERE r.hospital=site AND c.approved AND r.source='observations'
              AND r.rule='protein' AND r.code=e->>'term'
              AND r.position=CASE WHEN e->>'term'='2885-2' THEN o.protein_row ELSE o.globulin_row END;
        END IF;
    END IF;
END $$;

-- Second path: construct the anchor map, then intersect, subtract or union
-- sets one criterion at a time. No reuse of primary hits or matching SQL.
CREATE OR REPLACE FUNCTION quorum_private.recount(site uuid,p jsonb)
RETURNS uuid[] LANGUAGE plpgsql STABLE SET jit=off SET plan_cache_mode=force_custom_plan AS $$
DECLARE
    a jsonb := p->'anchor';
    e jsonb;
    ids uuid[];
    days date[];
    allowed uuid[];
    alternatives uuid[] := '{}';
    matches uuid[];
    i int := 0;
    low_ int;
    high_ int;
    span int;
    signs int[];
    remaining uuid[];
    fast boolean;
    threshold numeric;
    upper_bound numeric;
    upper_inclusive boolean;
    boundary boolean;
BEGIN
    IF a='null'::jsonb THEN
        SELECT array_agg(patient) INTO ids FROM quorum_private.records
        WHERE hospital=site AND source='patients' AND patient IS NOT NULL
          AND (p->>'sex' IS NULL OR sex=p->>'sex');
    ELSE
        WITH starts AS (
            SELECT person, min(d) first_day, max(d) last_day,
                min(years) first_age,
                max(years) last_age
            FROM quorum_private.history(site,a)
            WHERE d IS NOT NULL AND (a->>'upper_op' IS NULL
                OR reading < (a->>'upper_value')::numeric
                OR (a->>'upper_op'='<=' AND reading=(a->>'upper_value')::numeric))
              AND CASE a->>'op'
                WHEN '>' THEN reading-(a->>'value')::numeric>0
                WHEN '<' THEN reading-(a->>'value')::numeric<0
                WHEN '=' THEN reading-(a->>'value')::numeric=0
                WHEN '>=' THEN reading-(a->>'value')::numeric>=0
                WHEN '<=' THEN reading-(a->>'value')::numeric<=0 ELSE true END
            GROUP BY person
        ), dated AS (
            SELECT person,CASE WHEN (a->>'latest')::boolean THEN last_day ELSE first_day END event_date,
                CASE WHEN (a->>'latest')::boolean THEN last_age ELSE first_age END completed
            FROM starts
        )
        SELECT array_agg(person ORDER BY person),array_agg(event_date ORDER BY person) INTO ids,days
        FROM dated JOIN quorum_private.records ON patient=person
        WHERE hospital=site AND source='patients' AND (p->>'sex' IS NULL OR sex=p->>'sex')
          AND (p->>'min_age' IS NULL OR completed >= (p->>'min_age')::int)
          AND (p->>'max_age' IS NULL OR completed <= (p->>'max_age')::int);
    END IF;
    allowed := coalesce(ids,'{}');
    FOR e IN SELECT jsonb_array_elements((p->'all') || (p->'any')) LOOP
        i := i+1;
        span := coalesce((e->>'within_days')::int, 4000000);
        low_ := CASE e->>'when' WHEN 'after' THEN 1 WHEN 'on_or_after' THEN 0 WHEN 'same' THEN 0 ELSE -span END;
        high_ := CASE e->>'when' WHEN 'before' THEN -1 WHEN 'on_or_before' THEN 0 WHEN 'same' THEN 0 ELSE span END;
        signs := CASE e->>'op' WHEN '<' THEN ARRAY[-1] WHEN '>' THEN ARRAY[1]
            WHEN '=' THEN ARRAY[0] WHEN '>=' THEN ARRAY[0,1] WHEN '<=' THEN ARRAY[-1,0] END;
        -- Required failures and already satisfied alternatives cannot
        -- change this vote. Restrict index walks to the remaining people.
        IF i<=jsonb_array_length(p->'all') THEN
            remaining := allowed;
        ELSE
            remaining := ARRAY(SELECT unnest(allowed) EXCEPT SELECT unnest(alternatives));
        END IF;
        EXIT WHEN cardinality(remaining)=0;
        boundary := e->>'kind'='lab' AND e->>'op' IS NOT NULL
          AND ((e->>'latest')::boolean OR (e->>'first')::boolean)
          AND e->>'term' NOT IN ('2885-2','10834-0');
        fast := boundary AND e->>'when'='any';
        -- A single untimed match does not require an anchor join or
        -- a materialized history. Read the source independently and
        -- apply both ends of a range to the same record. Reviewed
        -- protein panels still go through the per-row overlay below.
        IF e->>'when'='any' AND (e->>'min_count')::int=1
          AND NOT (e->>'latest')::boolean AND NOT (e->>'first')::boolean
          AND e->>'kind'='drug' THEN
            IF (SELECT compact FROM quorum_private.sites WHERE hospital=site) THEN
                SELECT ARRAY(SELECT DISTINCT patient FROM quorum_private.records
                  WHERE hospital=site AND source='medications' AND disposition='kept'
                    AND ingredients=ANY(ARRAY(SELECT ingredients FROM quorum_private.formulations
                        WHERE hospital=site AND string_to_array(ingredients,'+') &&
                            ARRAY(SELECT jsonb_array_elements_text(e->'terms'))))) INTO matches;
            ELSE
                SELECT ARRAY(SELECT DISTINCT person FROM quorum_private.history(site,e)) INTO matches;
            END IF;
        ELSIF e->>'kind'='lab' AND signs IS NULL AND e->>'when'='any'
          AND NOT (e->>'latest')::boolean AND NOT (e->>'first')::boolean THEN
            SELECT ARRAY(SELECT patient FROM quorum_private.records
              WHERE hospital=site AND source='observations' AND code=e->>'term'
                AND patient IS NOT NULL AND day IS NOT NULL AND rule NOT IN ('chronology','protein_chronology')
              GROUP BY patient HAVING
                CASE WHEN (e->>'distinct_days')::boolean THEN count(DISTINCT day)
                     ELSE count(*) END >=(e->>'min_count')::int) INTO matches;
        ELSIF (e->>'min_count')::int=1
          AND NOT (e->>'latest')::boolean AND NOT (e->>'first')::boolean
          AND e->>'kind'='lab' AND signs IS NOT NULL
          AND e->>'term' NOT IN ('2885-2','10834-0') THEN
            threshold := (e->>'value')::numeric;
            upper_bound := (e->>'upper_value')::numeric;
            upper_inclusive := e->>'upper_op'='<=';
            -- Join only records for people with a valid anchor. A lifetime
            -- request has no day test and does not require that join.
            SELECT ARRAY(SELECT DISTINCT patient FROM quorum_private.records
              LEFT JOIN unnest(ids,days) AS a(id,start_day) ON e->>'when'<>'any' AND patient=id
              WHERE hospital=site AND source='observations' AND disposition='kept'
                AND (e->>'when'='any' OR day-start_day BETWEEN low_ AND high_)
                AND code=e->>'term' AND unit=e->>'unit' AND measurement IS NOT NULL
                AND CASE e->>'op' WHEN '>' THEN threshold<measurement WHEN '>=' THEN threshold<=measurement
                    WHEN '<' THEN threshold>measurement WHEN '<=' THEN threshold>=measurement
                    WHEN '=' THEN threshold=measurement END
                AND (upper_bound IS NULL OR measurement<upper_bound
                    OR (upper_inclusive AND measurement=upper_bound))) INTO matches;
        ELSE
        WITH readings AS (
            SELECT person,reading,d FROM quorum_private.history(site,e)
            JOIN unnest(ids,days) AS anchors(id,anchor_date) ON person=id
            WHERE NOT boundary AND (e->>'when'='any' OR d-anchor_date BETWEEN low_ AND high_)
            UNION ALL
            SELECT patient,measurement,day FROM unnest(ids,days) AS a(id,start_day)
            JOIN quorum_private.records ON patient=id
            WHERE boundary AND NOT fast AND hospital=site AND source='observations'
              AND code=e->>'term' AND disposition='kept' AND measurement IS NOT NULL
              AND unit=e->>'unit' AND day-start_day BETWEEN low_ AND high_
            UNION ALL
            -- For a global boundary, group the original measurements by
            -- date. An interval must contain both extremes to cover a day.
            SELECT id,v,edge.day FROM unnest(remaining) people(id)
            CROSS JOIN LATERAL (
                SELECT r.day,min(r.measurement) lo,max(r.measurement) hi
                FROM quorum_private.records r
                WHERE r.hospital=site AND r.source='observations' AND r.code=e->>'term'
                  AND r.patient=id AND r.disposition='kept'
                  AND r.measurement IS NOT NULL AND r.unit=e->>'unit'
                GROUP BY r.day
                ORDER BY CASE WHEN (e->>'latest')::boolean THEN r.day END DESC,
                         CASE WHEN (e->>'first')::boolean THEN r.day END
                LIMIT 1
            ) edge CROSS JOIN LATERAL (VALUES(edge.lo),(edge.hi)) extrema(v)
            WHERE fast
        ), tests AS (
            SELECT person, d, signs IS NULL OR (
                 sign(reading-(e->>'value')::numeric)::int=ANY(signs)
                 AND (e->>'upper_op' IS NULL OR reading < (e->>'upper_value')::numeric
                    OR (e->>'upper_op'='<=' AND reading=(e->>'upper_value')::numeric))
                 ) AS passed
            FROM readings
        )
        -- A boundary day passes exactly when no failed reading lies on it.
        SELECT ARRAY(SELECT person FROM tests GROUP BY person HAVING
            CASE WHEN (e->>'latest')::boolean THEN max(d) IS DISTINCT FROM max(d) FILTER (WHERE NOT passed)
                 WHEN (e->>'first')::boolean THEN min(d) IS DISTINCT FROM min(d) FILTER (WHERE NOT passed)
                 WHEN (e->>'distinct_days')::boolean THEN count(DISTINCT d) FILTER (WHERE passed)>=(e->>'min_count')::int
                 ELSE sum(passed::int)>=(e->>'min_count')::int END) INTO matches;
        END IF;
        IF (e->>'exclude')::boolean THEN
            matches := ARRAY(SELECT unnest(remaining) EXCEPT SELECT unnest(matches));
        END IF;
        IF i<=jsonb_array_length(p->'all') THEN
            allowed := ARRAY(SELECT unnest(allowed) INTERSECT SELECT unnest(matches));
        ELSE
            alternatives := alternatives || matches;
        END IF;
    END LOOP;
    IF jsonb_array_length(p->'any')>0 THEN
        allowed := ARRAY(SELECT unnest(allowed) INTERSECT SELECT unnest(alternatives));
    END IF;
    RETURN ARRAY(SELECT unnest(allowed) ORDER BY 1);
END $$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA quorum_private FROM PUBLIC;
