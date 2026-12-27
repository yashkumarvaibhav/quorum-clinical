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
    ANALYZE quorum_private.events;
    ANALYZE quorum_private.records;
END $$;
REVOKE ALL ON FUNCTION quorum_private.project(uuid) FROM PUBLIC;
