-- Cover the original normalized rows for the independent recount.
CREATE INDEX IF NOT EXISTS question_codes ON quorum_private.records (hospital,source,code)
    INCLUDE(patient,day,age,position,disposition,rule,measurement,unit) WHERE code IS NOT NULL;
CREATE INDEX IF NOT EXISTS question_drugs ON quorum_private.records
    USING gin (string_to_array(ingredients,'+')) WHERE source='medications';

-- An ordered, narrow projection for the primary evaluation. One occurrence
-- per event and selector. Never materialize answers or patient combinations.
CREATE TABLE IF NOT EXISTS quorum_private.events (
    hospital uuid NOT NULL, kind text NOT NULL, term text NOT NULL, patient uuid NOT NULL,
    day date, age integer, position bigint NOT NULL, measurement numeric, unit text
);
CREATE INDEX IF NOT EXISTS question_events ON quorum_private.events (hospital,kind,term);
REVOKE ALL ON quorum_private.events FROM PUBLIC;

-- The independent reader can look up complete ingredient strings on the
-- original prescription rows, including products with several ingredients.
CREATE INDEX IF NOT EXISTS original_prescriptions ON quorum_private.records
    (hospital,ingredients,patient,day) INCLUDE (age,position)
    WHERE source='medications' AND disposition='kept';
CREATE TABLE IF NOT EXISTS quorum_private.formulations (
    hospital uuid, ingredients text, PRIMARY KEY(hospital,ingredients)
);

-- One occurrence per person and ingredient, and per-person lab extremes.
-- These are selector indexes. Ranges, ties, repeats and comparisons involving
-- a date still use the detailed event stream.
ALTER TABLE quorum_private.sites ADD COLUMN IF NOT EXISTS compact boolean NOT NULL DEFAULT false;
CREATE OR REPLACE FUNCTION quorum_private.compact_events(site uuid) RETURNS void
LANGUAGE plpgsql AS $$
BEGIN
    DELETE FROM quorum_private.formulations WHERE hospital=site;
    INSERT INTO quorum_private.formulations
        SELECT DISTINCT hospital,ingredients FROM quorum_private.records
        WHERE hospital=site AND source='medications' AND disposition='kept' AND ingredients IS NOT NULL;
    INSERT INTO quorum_private.events
    SELECT site,'ever_drug',term,patient,NULL,NULL,min(position),NULL,NULL
    FROM quorum_private.events WHERE hospital=site AND kind='drug'
    GROUP BY term,patient;
    INSERT INTO quorum_private.events
    SELECT site,edge.kind,term,patient,NULL,NULL,pos,edge.reading,unit
    FROM (
        SELECT term,patient,unit,min(position) pos,min(measurement) lo,max(measurement) hi
        FROM quorum_private.events WHERE hospital=site AND kind='lab'
          AND measurement IS NOT NULL AND term NOT IN ('2885-2','10834-0')
        GROUP BY term,patient,unit
    ) limits CROSS JOIN LATERAL (VALUES ('low_lab',lo),('high_lab',hi)) edge(kind,reading)
    ORDER BY 2,3,4;
    UPDATE quorum_private.sites SET compact=true WHERE hospital=site;
END $$;

CREATE OR REPLACE FUNCTION quorum_private.project(site uuid) RETURNS void
LANGUAGE plpgsql AS $$
BEGIN
    DELETE FROM quorum_private.events WHERE hospital=site;
    INSERT INTO quorum_private.events
    SELECT hospital,CASE source WHEN 'conditions' THEN 'diagnosis'
                       WHEN 'medications' THEN 'product' ELSE 'lab' END,
           code,patient,day,age,position,
           CASE WHEN disposition='kept' THEN measurement END,
           CASE WHEN disposition='kept' THEN unit END
    FROM quorum_private.records
    WHERE hospital=site AND patient IS NOT NULL AND code IS NOT NULL AND
      (disposition='kept' OR (source='medications' AND rule='drug')
        OR (source='observations' AND day IS NOT NULL AND rule NOT IN ('chronology','protein_chronology')))
    UNION ALL
    SELECT hospital,'drug',ingredient,patient,day,age,position,NULL,NULL
    FROM quorum_private.records CROSS JOIN LATERAL unnest(string_to_array(ingredients,'+')) ingredient
    WHERE hospital=site AND source='medications' AND disposition='kept' AND patient IS NOT NULL
    ORDER BY 2,3,4,5,7;
    -- Index just the first and last usable days for lifetime comparisons.
    -- Preserve every tied value, and always resolve mutable panels live.
    INSERT INTO quorum_private.events
    SELECT site,edge.kind,r.term,r.patient,r.day,r.age,r.position,r.measurement,r.unit
    FROM (
        SELECT term,patient,day,age,position,measurement,unit,
            min(day) OVER history first_day,max(day) OVER history last_day
        FROM quorum_private.events
        WHERE hospital=site AND kind='lab' AND measurement IS NOT NULL
          AND term NOT IN ('2885-2','10834-0')
        WINDOW history AS (PARTITION BY term,patient)
    ) r CROSS JOIN LATERAL (VALUES ('first_lab',first_day),('last_lab',last_day)) edge(kind,d)
    WHERE r.day=edge.d ORDER BY 2,3,4;
    PERFORM quorum_private.compact_events(site);
    ANALYZE quorum_private.events;
    ANALYZE quorum_private.records;
END $$;
REVOKE ALL ON FUNCTION quorum_private.project(uuid) FROM PUBLIC;

-- Locate usable days directly in the original records for the verifier.
CREATE INDEX IF NOT EXISTS ordered_originals ON quorum_private.records
    (hospital,code,patient,day) INCLUDE (measurement,unit)
    WHERE source='observations' AND disposition='kept' AND measurement IS NOT NULL;
