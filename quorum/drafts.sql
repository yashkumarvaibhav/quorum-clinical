-- Drafts never participate in releases or the decision log. Only a signed-in
-- researcher can claim a turn or consume a reviewed draft.
CREATE TABLE IF NOT EXISTS quorum_private.drafts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    hospital uuid NOT NULL REFERENCES quorum_private.sites,
    owner uuid NOT NULL REFERENCES quorum_private.accounts,
    started date NOT NULL DEFAULT (clock_timestamp() AT TIME ZONE 'UTC')::date,
    revision int NOT NULL DEFAULT 0,
    state text NOT NULL CHECK(state IN ('thinking','needs_answer','ready','gave_up')),
    data jsonb NOT NULL,
    deadline timestamptz,
    remaining interval NOT NULL DEFAULT interval '20 seconds',
    pending boolean NOT NULL DEFAULT false,
    used boolean NOT NULL DEFAULT false
);
-- Demo identities are shared, so scope each draft to one signed-in session.
ALTER TABLE quorum_private.drafts ADD COLUMN IF NOT EXISTS demo_session bytea;
-- Only the local operator can register the in-process evaluation session.
-- Allow repeated measurements separately from reviewers. All attempts use ai_spend.
CREATE TABLE IF NOT EXISTS quorum_private.evaluations (
    token_digest bytea PRIMARY KEY REFERENCES quorum_private.sessions(digest) ON DELETE CASCADE
);
ALTER TABLE quorum_private.drafts ADD COLUMN IF NOT EXISTS evaluation boolean NOT NULL DEFAULT false;
CREATE INDEX IF NOT EXISTS daily_drafts ON quorum_private.drafts(owner,started);

-- One ledger across hospitals. Amounts are integer millionths of a dollar.
-- Keep reservations after an interrupted call, including a process crash.
CREATE TABLE IF NOT EXISTS quorum_private.ai_spend (
    draft uuid REFERENCES quorum_private.drafts,
    revision int,
    charged date NOT NULL DEFAULT (clock_timestamp() AT TIME ZONE 'UTC')::date,
    micros int NOT NULL CHECK(micros BETWEEN 0 AND 6000),
    PRIMARY KEY(draft,revision)
);

ALTER TABLE quorum_private.drafts ADD COLUMN IF NOT EXISTS created timestamptz;
ALTER TABLE quorum_private.drafts ADD COLUMN IF NOT EXISTS expires timestamptz;
ALTER TABLE quorum_private.drafts ADD COLUMN IF NOT EXISTS policy_version bigint;
-- Old approvals and confirmation screens cannot satisfy the new evidence checks.
CREATE OR REPLACE FUNCTION quorum_api.draft_format() RETURNS integer
LANGUAGE sql IMMUTABLE AS $$ SELECT 3 $$;
-- Old drafts cannot demonstrate a matching approval. Retain only quota metadata.
UPDATE quorum_private.drafts SET used=true,data='{}',pending=false WHERE policy_version IS NULL AND NOT used;
DROP FUNCTION IF EXISTS quorum_api.new_draft(bytea,text);
CREATE OR REPLACE FUNCTION quorum_api.new_draft(token bytea,question text,v bigint) RETURNS uuid
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts := quorum_private.authorize(token,'researcher');
    result uuid; hours int; born timestamptz:=clock_timestamp();
    trial boolean := a.demo AND EXISTS(SELECT FROM quorum_private.evaluations WHERE token_digest=token);
BEGIN
    SELECT draft_hours INTO hours FROM quorum_private.ai_policy WHERE hospital=a.hospital AND demo=a.demo
      AND chosen IS NOT NULL AND version=v FOR SHARE;
    IF NOT FOUND THEN RETURN NULL; END IF;
    PERFORM pg_advisory_xact_lock(hashtext(a.id::text));
    IF (SELECT count(*) FROM quorum_private.drafts WHERE owner=a.id AND evaluation=trial
        AND started=(clock_timestamp() AT TIME ZONE 'UTC')::date) >= (CASE WHEN trial THEN 160 ELSE 30 END) THEN RETURN NULL; END IF;
    INSERT INTO quorum_private.drafts(hospital,owner,state,data,deadline,demo_session,evaluation,created,expires,policy_version)
    VALUES(a.hospital,a.id,'thinking',jsonb_build_object('question',question,'steps','[]'::jsonb),
           clock_timestamp()+interval '20 seconds',CASE WHEN a.demo THEN token END,trial,born,born+make_interval(hours=>hours),v) RETURNING id INTO result;
    RETURN result;
END $$;

CREATE OR REPLACE FUNCTION quorum_api.draft(token bytea,which uuid) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts := quorum_private.authorize(token,'researcher');
    d quorum_private.drafts;
BEGIN
    SELECT * INTO d FROM quorum_private.drafts WHERE id=which AND hospital=a.hospital
        AND owner=a.id AND (NOT a.demo OR demo_session=token) AND NOT used AND expires>clock_timestamp()
        AND policy_version=(SELECT version FROM quorum_private.ai_policy WHERE hospital=a.hospital AND demo=a.demo AND chosen IS NOT NULL) FOR UPDATE;
    IF NOT FOUND THEN RETURN NULL; END IF;
    IF d.state='thinking' AND d.deadline<=clock_timestamp() THEN
        UPDATE quorum_private.drafts SET state='gave_up',pending=false,revision=revision+1,
          data=data - ARRAY['feedback','topics','choices','prompt','trace']
          WHERE id=which RETURNING * INTO d;
    END IF;
    RETURN jsonb_build_object('policy_version',d.policy_version,'state',d.state,'revision',d.revision,'pending',d.pending,
        'data',d.data,'seconds',extract(epoch FROM d.deadline-clock_timestamp()));
END $$;

-- Read, lock and reserve in ONE short transaction. Never hold a lock over HTTP.
CREATE OR REPLACE FUNCTION quorum_api.claim_draft(token bytea,which uuid,expected int,reply text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE current_draft jsonb := quorum_api.draft(token,which);
    today date; reserve int:=6000;
    online boolean:=session_user::text LIKE 'quorum_demo_public_%';
    -- Include the owner's four cents of pre-launch provider tests.
    trial_micros constant int := 40000;
    trial_day constant date := date '2026-12-27'; -- UTC
BEGIN
    IF current_draft IS NULL OR (current_draft->>'revision')::int<>expected
        OR (current_draft->>'pending')::boolean OR expected>=6
        OR current_draft->>'state'<>(CASE WHEN reply IS NULL THEN 'thinking' ELSE 'needs_answer' END)
        THEN RETURN NULL; END IF;
    PERFORM pg_advisory_xact_lock(hashtext('quorum.ai_spend'));
    today := (clock_timestamp() AT TIME ZONE 'UTC')::date;
    IF EXISTS(SELECT FROM quorum_private.drafts d JOIN quorum_private.ai_policy p
        ON p.hospital=d.hospital AND p.demo=(d.demo_session IS NOT NULL)
        WHERE d.id=which AND p.version=d.policy_version AND p.chosen='inside') THEN reserve:=0; END IF;
    IF online THEN
        IF quorum_private.network_full((SELECT owner FROM quorum_private.drafts WHERE id=which),today) THEN
            UPDATE quorum_private.drafts SET state='gave_up',revision=revision+1,
              data=(data - ARRAY['feedback','topics','choices','prompt','trace']) || '{"reason":"network_limit"}'::jsonb
              WHERE id=which;
            RETURN NULL;
        END IF;
    END IF;
    IF reply='' OR (reserve>0 AND (SELECT (NOT online AND coalesce(sum(micros),0)+trial_micros+6000>5000000) OR
        coalesce(sum(micros) FILTER(WHERE charged=today),0)+6000
            + CASE WHEN NOT online AND today=trial_day THEN trial_micros ELSE 0 END >1000000
        FROM quorum_private.ai_spend)) THEN
        UPDATE quorum_private.drafts SET state='gave_up',revision=revision+1,
            data=(data - ARRAY['feedback','topics','choices','prompt','trace']) ||
              CASE WHEN online AND reply IS DISTINCT FROM '' THEN '{"reason":"daily_limit"}'::jsonb ELSE '{}'::jsonb END WHERE id=which;
        RETURN NULL;
    END IF;
    UPDATE quorum_private.drafts SET revision=revision+1,state='thinking',pending=true,
        deadline=coalesce(deadline,clock_timestamp()+remaining),
        data=CASE WHEN reply IS NULL THEN data ELSE
            (data-'prompt') || jsonb_build_object('question',data->>'question'||E'\n'||reply) END
        WHERE id=which;
    INSERT INTO quorum_private.ai_spend VALUES(which,expected+1,today,reserve);
    RETURN quorum_api.draft(token,which);
END $$;

CREATE OR REPLACE FUNCTION quorum_api.finish_draft(token bytea,which uuid,expected int,
    next_state text,body jsonb,cost int) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE d jsonb := quorum_api.draft(token,which);
BEGIN
    IF (d->>'revision')::int=expected AND (d->>'pending')::boolean THEN
        UPDATE quorum_private.ai_spend SET micros=cost WHERE draft=which AND revision=expected;
        IF expected>=6 AND next_state<>'ready' THEN next_state := 'gave_up'; END IF;
        UPDATE quorum_private.drafts SET pending=false,state=next_state,
            data=CASE WHEN next_state='gave_up' THEN body - ARRAY['feedback','topics','choices','prompt','trace'] ELSE body END,
            remaining=deadline-clock_timestamp(),
            deadline=CASE WHEN next_state='thinking' THEN deadline END
            WHERE id=which;
    END IF;
    RETURN quorum_api.draft(token,which);
END $$;

-- A failed or pre-compiler draft cannot authorize a release. Edits are
-- independent manual questions after the user leaves draft review.
DROP FUNCTION IF EXISTS quorum_api.consume_draft(bytea,uuid);
CREATE OR REPLACE FUNCTION quorum_api.consume_draft(token bytea,which uuid,submitted jsonb) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts := quorum_private.authorize(token,'researcher');
BEGIN
    UPDATE quorum_private.drafts SET used=true,data='{}'::jsonb
        WHERE id=which AND hospital=a.hospital AND owner=a.id AND (NOT a.demo OR demo_session=token) AND state='ready'
          AND (data->>'compiled')=quorum_api.draft_format()::text AND data->'plan'=submitted AND NOT pending
          AND NOT used AND expires>clock_timestamp() AND NOT evaluation;
    RETURN FOUND;
END $$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA quorum_api FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA quorum_private FROM PUBLIC;
