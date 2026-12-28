-- One receipt per committed load. Consecutive identical projections share an
-- immutable report and review. Replacing a projection starts a new review.
CREATE TABLE IF NOT EXISTS quorum_private.loads (
    hospital uuid REFERENCES quorum_private.sites,
    batch bigint NOT NULL,
    report bigint NOT NULL,
    loaded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    checks jsonb NOT NULL,
    matched bigint NOT NULL,
    outside_lifespan bigint NOT NULL,
    PRIMARY KEY(hospital,batch),
    FOREIGN KEY(hospital,report) REFERENCES quorum_private.loads(hospital,batch)
);
ALTER TABLE quorum_private.loads ADD COLUMN IF NOT EXISTS date_check jsonb;
ALTER TABLE quorum_private.loads ADD COLUMN IF NOT EXISTS original_count bigint;
ALTER TABLE quorum_private.loads ADD COLUMN IF NOT EXISTS shift_decision bigint;
ALTER TABLE quorum_private.loads ADD COLUMN IF NOT EXISTS input_digest bytea;

CREATE TABLE IF NOT EXISTS quorum_private.rule_groups (
    hospital uuid, report bigint, group_no bigint,
    source text NOT NULL, disposition text NOT NULL, rule text NOT NULL, reason text NOT NULL,
    positions bigint[] NOT NULL,
    PRIMARY KEY(hospital,report,group_no),
    FOREIGN KEY(hospital,report) REFERENCES quorum_private.loads(hospital,batch)
);
-- Never expose these readings, positions paired across tests or patient keys.
CREATE TABLE IF NOT EXISTS quorum_private.panel_originals (
    hospital uuid, report bigint,
    protein_row bigint, globulin_row bigint NOT NULL,
    protein numeric NOT NULL, globulin numeric NOT NULL, albumin numeric NOT NULL,
    protein_unit text NOT NULL, globulin_unit text NOT NULL,
    PRIMARY KEY(hospital,report,protein_row),
    UNIQUE(hospital,report,globulin_row),
    FOREIGN KEY(hospital,report) REFERENCES quorum_private.loads(hospital,batch)
);
CREATE TABLE IF NOT EXISTS quorum_private.reviews (
    hospital uuid, report bigint, revision int,
    approved boolean NOT NULL, actor uuid NOT NULL REFERENCES quorum_private.accounts,
    recorded_at timestamptz NOT NULL DEFAULT clock_timestamp(),
    policy text NOT NULL DEFAULT 'Protein units v1',
    PRIMARY KEY(hospital,report,revision),
    FOREIGN KEY(hospital,report) REFERENCES quorum_private.loads(hospital,batch)
);
ALTER TABLE quorum_private.decisions ADD COLUMN IF NOT EXISTS report bigint;
ALTER TABLE quorum_private.decisions ADD COLUMN IF NOT EXISTS revision int;

CREATE OR REPLACE VIEW quorum_private.current_review AS
SELECT l.hospital,l.report,coalesce(r.revision,0) revision,coalesce(r.approved,false) approved
FROM (SELECT DISTINCT ON (hospital) hospital,report FROM quorum_private.loads ORDER BY hospital,batch DESC) l
LEFT JOIN LATERAL (
    SELECT revision,approved FROM quorum_private.reviews
    WHERE hospital=l.hospital AND report=l.report ORDER BY revision DESC LIMIT 1
) r ON true;

CREATE OR REPLACE FUNCTION quorum_private.receipt(site uuid,replay boolean,results jsonb)
RETURNS void LANGUAGE plpgsql AS $$
DECLARE last_load quorum_private.loads;
    num bigint;
BEGIN
    SELECT * INTO last_load FROM quorum_private.loads WHERE hospital=site ORDER BY batch DESC LIMIT 1;
    num := coalesce(last_load.batch,0)+1;
    INSERT INTO quorum_private.loads(hospital,batch,report,checks,matched,outside_lifespan)
    SELECT site,num,CASE WHEN replay THEN coalesce(last_load.report,num) ELSE num END,results,
        count(*),count(*) FILTER (WHERE outside_lifespan)
    FROM (
        SELECT bool_or(rule='protein_chronology') outside_lifespan
        FROM quorum_private.records WHERE hospital=site AND source='observations' AND panel IS NOT NULL
        GROUP BY patient,panel
        HAVING count(*)=3 AND count(DISTINCT code)=3 AND count(measurement)=3
          AND count(*) FILTER (WHERE rule IN ('protein','protein_chronology'))=2
    ) matched;
    IF replay AND last_load.report IS NOT NULL THEN RETURN; END IF;
    INSERT INTO quorum_private.rule_groups
    SELECT site,num,row_number() OVER (ORDER BY source,disposition,rule,reason),
           source,disposition,rule,reason,array_agg(position ORDER BY position)
    FROM quorum_private.records WHERE hospital=site GROUP BY source,disposition,rule,reason;

    -- Require an unambiguous triplet. Only the two flagged units can change.
    -- Keep invalid dates, chronology, ambiguous panels and outliers on hold.
    INSERT INTO quorum_private.panel_originals
    SELECT site,num,max(position) FILTER (WHERE code='2885-2'),
        max(position) FILTER (WHERE code='10834-0'),
        max(measurement) FILTER (WHERE code='2885-2'),
        max(measurement) FILTER (WHERE code='10834-0'),
        max(measurement) FILTER (WHERE code='1751-7'),
        max(unit) FILTER (WHERE code='2885-2'),max(unit) FILTER (WHERE code='10834-0')
    FROM quorum_private.records
    WHERE hospital=site AND source='observations' AND panel IS NOT NULL
    GROUP BY patient,panel
    HAVING count(*)=3 AND count(day)=3
      AND count(*) FILTER (WHERE rule='protein' AND code='2885-2' AND unit='g/dL' AND measurement BETWEEN 60 AND 200)=1
      AND count(*) FILTER (WHERE rule='protein' AND code='10834-0' AND unit='g/L' AND measurement>=0 AND measurement<10)=1
      AND count(*) FILTER (WHERE disposition='kept' AND code='1751-7' AND unit='g/dL')=1;
    ANALYZE quorum_private.panel_originals;
END $$;

CREATE OR REPLACE VIEW quorum_private.panel_stats AS
SELECT hospital,report,count(*) panels,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY abs(protein-albumin-globulin*0.1)) original_gap,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY abs(protein*0.1-albumin-globulin)) proposed_gap
FROM quorum_private.panel_originals GROUP BY hospital,report;

-- Apply the overlay only to numeric event values. Occurrence, dates and the
-- source-position ledger are unchanged. Also used after an unchanged replay.
CREATE OR REPLACE FUNCTION quorum_private.apply_review(site uuid) RETURNS void
LANGUAGE plpgsql SET enable_nestloop=off AS $$
DECLARE state quorum_private.current_review;
    affected bigint;
BEGIN
    SELECT * INTO STRICT state FROM quorum_private.current_review WHERE hospital=site;
    WITH changes AS (
        SELECT protein_row pos,'2885-2' code,protein*0.1 reading
        FROM quorum_private.panel_originals WHERE hospital=site AND report=state.report
        UNION ALL
        SELECT globulin_row,'10834-0',globulin
        FROM quorum_private.panel_originals WHERE hospital=site AND report=state.report
    )
    UPDATE quorum_private.events e
      SET measurement=CASE WHEN state.approved THEN c.reading END,
          unit=CASE WHEN state.approved THEN 'g/dL' END
    FROM changes c
    WHERE e.hospital=site AND e.kind='lab' AND e.term=c.code AND e.position=c.pos
      AND e.term IN ('2885-2','10834-0');
    GET DIAGNOSTICS affected = ROW_COUNT;
    IF affected <> (SELECT count(*)*2 FROM quorum_private.panel_originals
                    WHERE hospital=site AND report=state.report) THEN
        RAISE EXCEPTION 'incomplete projection';
    END IF;
    DELETE FROM quorum_private.gaps WHERE hospital=site AND rule='protein';
    INSERT INTO quorum_private.gaps
    SELECT DISTINCT site,'observations',r.code,'protein' FROM quorum_private.records r
    WHERE r.hospital=site AND r.source='observations' AND r.rule='protein' AND r.code IN ('2885-2','10834-0')
      AND (NOT state.approved OR r.position NOT IN (
          SELECT protein_row FROM quorum_private.panel_originals WHERE hospital=site AND report=state.report
          UNION ALL
          SELECT globulin_row FROM quorum_private.panel_originals WHERE hospital=site AND report=state.report
      ));
END $$;

CREATE OR REPLACE FUNCTION quorum_api.review(token bytea,expected bigint,seen int,accept boolean)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts;
BEGIN
    PERFORM pg_advisory_xact_lock(3,hashtext(quorum_private.site()::text));
    PERFORM pg_advisory_xact_lock(4,hashtext(quorum_private.site()::text));
    a := quorum_private.authorize(token,'manager');
    IF a.demo THEN RAISE insufficient_privilege; END IF;
    INSERT INTO quorum_private.reviews(hospital,report,revision,approved,actor)
    SELECT c.hospital,c.report,c.revision+1,accept,a.id
    FROM quorum_private.current_review c JOIN quorum_private.panel_stats s USING(hospital,report)
    WHERE c.hospital=a.hospital AND c.report=expected AND c.revision=seen AND c.approved<>accept
      AND (NOT accept OR s.proposed_gap<s.original_gap);
    IF NOT FOUND THEN RETURN false; END IF;
    PERFORM quorum_private.apply_review(a.hospital);
    PERFORM quorum_private.record_change(a.hospital,CASE WHEN accept THEN 'correct' ELSE 'undo' END,a.id);
    RETURN true;
END $$;

CREATE OR REPLACE FUNCTION quorum_api.loads(token bytea) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts := quorum_private.authorize(token,'manager');
BEGIN
    RETURN (SELECT coalesce(jsonb_agg(jsonb_build_object('id',batch,'report',report,'time',loaded_at)
        ORDER BY batch DESC),'[]') FROM quorum_private.loads WHERE hospital=a.hospital);
END $$;

CREATE OR REPLACE FUNCTION quorum_api.report(token bytea,num bigint) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts := quorum_private.authorize(token,'manager');
BEGIN
    RETURN (SELECT jsonb_build_object('report',l.report,'checks',l.checks,
        'dateCheck',l.date_check || jsonb_build_object(
            'original',CASE WHEN r.id IS NOT NULL THEN l.original_count END,
            'shifted',cardinality(r.members)),
        'matched',l.matched,'outsideLifespan',l.outside_lifespan,
        'current',c.report=l.report,'panels',coalesce(s.panels,0),
        'originalGap',s.original_gap,'proposedGap',s.proposed_gap,
        'rules',(SELECT jsonb_agg(jsonb_build_object('id',group_no,'source',source,
            'outcome',disposition,'rule',rule,'reason',reason,'count',cardinality(positions))
            ORDER BY group_no) FROM quorum_private.rule_groups
            WHERE hospital=a.hospital AND report=l.report),
        'reviews',coalesce((SELECT jsonb_agg(jsonb_build_object(
            'approved',r.approved,'revision',r.revision,'time',r.recorded_at,
            'who',CASE WHEN a.demo THEN 'Data manager' ELSE u.email END,'policy',r.policy)
            ORDER BY r.revision DESC) FROM quorum_private.reviews r
            JOIN quorum_private.accounts u ON u.hospital=r.hospital AND u.id=r.actor
            WHERE r.hospital=a.hospital AND r.report=l.report),'[]'))
    FROM quorum_private.loads l JOIN quorum_private.current_review c USING(hospital)
    -- Only expose the pair for this exact load's approved research answer.
    LEFT JOIN quorum_private.decisions d ON d.hospital=l.hospital AND d.seq=l.shift_decision
        AND d.report=l.report AND d.source='load' AND d.reason='released'
    LEFT JOIN quorum_private.releases r ON r.hospital=l.hospital AND r.id=d.release_id
        AND cardinality(r.members)=l.original_count
    LEFT JOIN quorum_private.panel_stats s ON s.hospital=l.hospital AND s.report=l.report
    WHERE l.hospital=a.hospital AND l.batch=num);
END $$;

CREATE OR REPLACE FUNCTION quorum_api.positions(token bytea,num bigint,which bigint,start_at int)
RETURNS bigint[] LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts := quorum_private.authorize(token,'manager');
BEGIN
    RETURN (SELECT positions[start_at+1:start_at+10]
        FROM quorum_private.loads l JOIN quorum_private.rule_groups g USING(hospital,report)
        WHERE l.hospital=a.hospital AND l.batch=num AND g.group_no=which
          AND start_at>=0 AND start_at<cardinality(positions));
END $$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA quorum_private FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA quorum_api FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA quorum_private FROM PUBLIC;
