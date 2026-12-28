CREATE SCHEMA IF NOT EXISTS quorum_private;
REVOKE ALL ON SCHEMA quorum_private FROM PUBLIC;
CREATE TABLE IF NOT EXISTS quorum_private.sites (
    hospital uuid PRIMARY KEY,
    key_tag bytea NOT NULL
);
CREATE TABLE IF NOT EXISTS quorum_private.identities (
    hospital uuid REFERENCES quorum_private.sites,
    fingerprint bytea NOT NULL,
    patient uuid NOT NULL,
    PRIMARY KEY (hospital, fingerprint),
    UNIQUE (hospital, patient)
);
-- One disposition per input record. Access to exceptions stays with the loader.
CREATE TABLE IF NOT EXISTS quorum_private.records (
    hospital uuid NOT NULL,
    source text NOT NULL,
    position bigint NOT NULL CHECK (position > 0),
    disposition text NOT NULL CHECK (disposition IN ('kept','removed','aside')),
    rule text NOT NULL,
    reason text NOT NULL,
    patient uuid,
    day date,
    stop_day date,
    age integer CHECK (age >= 0),
    code text,
    ingredients text,
    measurement numeric,
    unit text,
    panel uuid,
    PRIMARY KEY (hospital,source,position),
    FOREIGN KEY (hospital,patient) REFERENCES quorum_private.identities(hospital,patient)
);
-- Upgrade the first release in place without touching the identity map.
ALTER TABLE quorum_private.sites ADD COLUMN IF NOT EXISTS snapshot_digest bytea;
ALTER TABLE quorum_private.sites ADD COLUMN IF NOT EXISTS count_revision integer;
ALTER TABLE quorum_private.records ADD COLUMN IF NOT EXISTS sex text CHECK(sex IN ('F','M','O','U'));
ALTER TABLE quorum_private.records DROP CONSTRAINT IF EXISTS records_check;
DO $upgrade$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_constraint WHERE conrelid='quorum_private.records'::regclass AND conname='usable_fields') THEN
        ALTER TABLE quorum_private.records ADD CONSTRAINT usable_fields CHECK (
            disposition <> 'kept' OR (patient IS NOT NULL AND
            (day IS NOT NULL OR source IN ('patients','conditions','medications'))));
    END IF;
END $upgrade$;
REVOKE ALL ON ALL TABLES IN SCHEMA quorum_private FROM PUBLIC;
CREATE TABLE IF NOT EXISTS quorum_private.installation (
    singleton boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    version integer NOT NULL
);
REVOKE ALL ON quorum_private.installation FROM PUBLIC;

-- Preserve original measurements and make the two scale hypotheses inspectable.
CREATE OR REPLACE VIEW quorum_private.protein_evidence AS
WITH panels AS (
    SELECT hospital, patient, panel,
           max(measurement) FILTER (WHERE code='2885-2') AS protein,
           max(measurement) FILTER (WHERE code='10834-0') AS globulin,
           max(measurement) FILTER (WHERE code='1751-7') AS albumin
    FROM quorum_private.records
    WHERE panel IS NOT NULL
    GROUP BY hospital, patient, panel
    HAVING count(*)=3 AND count(DISTINCT code)=3
       AND count(*) FILTER (WHERE rule IN ('protein','protein_chronology'))=2
)
SELECT *, abs(protein-albumin-globulin/10) AS recorded_gap,
          abs(protein/10-albumin-globulin) AS proposed_gap
FROM panels;
