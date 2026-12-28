-- One independent policy for each hospital and login realm. The demo can
-- never enable a real account, even when it uses the same synthetic load.
CREATE TABLE IF NOT EXISTS quorum_private.ai_policy (
 hospital uuid REFERENCES quorum_private.sites, demo boolean, version bigint NOT NULL DEFAULT 0,
 chosen text, draft_hours int NOT NULL DEFAULT 24 CHECK(draft_hours BETWEEN 1 AND 24),
 sent_hours int NOT NULL DEFAULT 168 CHECK(sent_hours BETWEEN 1 AND 168),
 cleaned timestamptz, PRIMARY KEY(hospital,demo)
);
CREATE TABLE IF NOT EXISTS quorum_private.ai_connections (
 hospital uuid, demo boolean, service text CHECK(service IN ('openai','muse','groq','inside')),
 endpoint text NOT NULL, model text NOT NULL,
 PRIMARY KEY(hospital,demo,service), FOREIGN KEY(hospital,demo) REFERENCES quorum_private.ai_policy
);
CREATE TABLE IF NOT EXISTS quorum_private.ai_activity (
 seq bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY, hospital uuid NOT NULL, demo boolean NOT NULL,
 actor uuid NOT NULL REFERENCES quorum_private.accounts, happened timestamptz NOT NULL DEFAULT clock_timestamp(),
 event text NOT NULL, destination jsonb NOT NULL, draft uuid, revision int, original bigint,
 outcome text, body text, expires timestamptz, visitor bytea,
 UNIQUE(draft,revision)
);
CREATE INDEX IF NOT EXISTS recent_ai ON quorum_private.ai_activity(hospital,demo,seq DESC);
CREATE INDEX IF NOT EXISTS expire_ai ON quorum_private.ai_activity(hospital,expires) WHERE body IS NOT NULL;

CREATE OR REPLACE FUNCTION quorum_private.ai_settings(h uuid, sample boolean) RETURNS jsonb
LANGUAGE sql STABLE SET search_path=pg_catalog,pg_temp AS $$
 SELECT jsonb_build_object('version',p.version,'draft_hours',p.draft_hours,'sent_hours',p.sent_hours,
 'cleaned',p.cleaned,'demo',sample,'chosen',p.chosen,
 'connections',coalesce((SELECT jsonb_agg(jsonb_build_object('service',service,'endpoint',endpoint,'model',model) ORDER BY service)
 FROM quorum_private.ai_connections WHERE hospital=h AND demo=sample),'[]'::jsonb))
 FROM quorum_private.ai_policy p WHERE hospital=h AND demo=sample
$$;
CREATE OR REPLACE FUNCTION quorum_api.ai_status(t bytea) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts:=quorum_private.authorize(t);
BEGIN
 IF a.role NOT IN ('researcher','admin','officer') THEN RAISE insufficient_privilege; END IF;
 RETURN quorum_private.ai_settings(a.hospital,a.demo);
END $$;

CREATE OR REPLACE FUNCTION quorum_api.ai_clean() RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE h uuid:=quorum_private.site(); at_time timestamptz:=clock_timestamp();
BEGIN
 -- Same lock order as settings changes and dispatch.
 PERFORM 1 FROM quorum_private.ai_policy WHERE hospital=h ORDER BY demo FOR UPDATE;
 UPDATE quorum_private.drafts SET data='{}',used=true,pending=false,revision=revision+1
 WHERE hospital=h AND expires<=at_time AND NOT used;
 UPDATE quorum_private.ai_activity SET body=NULL WHERE hospital=h AND expires<=at_time AND body IS NOT NULL;
 IF session_user::text LIKE 'quorum_demo_public_%' THEN
    DELETE FROM quorum_private.visitors WHERE joined<=at_time-interval '7 days';
 END IF;
 UPDATE quorum_private.ai_policy SET cleaned=at_time WHERE hospital=h;
END $$;

CREATE OR REPLACE FUNCTION quorum_api.ai_change(t bytea,expected bigint,action text,svc text,base text,model_id text,dh int,sh int)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts:=quorum_private.authorize(t,CASE WHEN action IN ('policy','stop') THEN 'officer' ELSE 'admin' END);
 h uuid:=a.hospital; p quorum_private.ai_policy;
BEGIN
 IF a.demo OR action IS NULL OR action NOT IN ('register','remove','policy','stop') THEN RAISE insufficient_privilege; END IF;
 SELECT * INTO p FROM quorum_private.ai_policy WHERE hospital=h AND NOT demo FOR UPDATE;
 IF NOT FOUND THEN RETURN false; END IF;
 IF action='stop' THEN
   -- Emergency revocation must work even from an old browser tab.
   svc:=NULL;
   UPDATE quorum_private.ai_policy SET chosen=NULL,version=version+1 WHERE hospital=h AND NOT demo;
 ELSIF p.version IS DISTINCT FROM expected THEN RETURN false;
 ELSIF action='policy' THEN
   IF svc IS NOT NULL AND NOT EXISTS(SELECT FROM quorum_private.ai_connections
    WHERE hospital=h AND NOT demo AND service=svc) THEN RETURN false; END IF;
   UPDATE quorum_private.ai_policy SET chosen=svc,version=version+1,draft_hours=dh,sent_hours=sh
    WHERE hospital=h AND NOT demo;
   UPDATE quorum_private.drafts SET expires=least(expires,created+make_interval(hours=>dh))
    WHERE hospital=h AND demo_session IS NULL AND NOT used;
   UPDATE quorum_private.ai_activity SET expires=least(expires,happened+make_interval(hours=>sh))
    WHERE hospital=h AND NOT demo AND body IS NOT NULL;
   PERFORM quorum_api.ai_clean();
 ELSE
   IF action='register' THEN
     INSERT INTO quorum_private.ai_connections VALUES(h,false,svc,base,model_id)
      ON CONFLICT(hospital,demo,service) DO UPDATE SET endpoint=excluded.endpoint,model=excluded.model;
   ELSE
     DELETE FROM quorum_private.ai_connections WHERE hospital=h AND NOT demo AND service=svc;
   END IF;
   -- Never inherit an approval when an administrator changes the connection.
   UPDATE quorum_private.ai_policy SET chosen=CASE WHEN chosen<>svc THEN chosen END,version=version+1
     WHERE hospital=h AND NOT demo;
 END IF;
 INSERT INTO quorum_private.ai_activity(hospital,demo,actor,event,destination)
 VALUES(h,false,a.id,action,quorum_private.ai_settings(h,false)||jsonb_build_object('service',svc));
 PERFORM quorum_private.record_change(h,action,a.id,NULL,svc,
    CASE WHEN action='policy' THEN dh END,CASE WHEN action='policy' THEN sh END);
 RETURN true;
END $$;

-- Short transaction. Commit the exact UTF-8 body before opening a socket.
CREATE OR REPLACE FUNCTION quorum_api.ai_record(t bytea,which uuid,r int,v bigint,svc text,base text,model_id text,content text)
RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts:=quorum_private.authorize(t,'researcher'); rec bigint; p quorum_private.ai_policy;
BEGIN
 SELECT * INTO p FROM quorum_private.ai_policy WHERE hospital=a.hospital AND demo=a.demo
   AND version=v AND chosen=svc FOR SHARE;
 IF NOT FOUND OR octet_length(content)>27000 OR content IS NULL OR NOT EXISTS(
  SELECT FROM quorum_private.ai_connections WHERE hospital=a.hospital AND demo=a.demo AND service=svc
  AND endpoint=base AND model=model_id) THEN RETURN NULL; END IF;
 INSERT INTO quorum_private.ai_activity(hospital,demo,actor,event,destination,draft,revision,outcome,body,expires,visitor)
 SELECT a.hospital,a.demo,a.id,'request',jsonb_build_object('service',svc,'endpoint',base,'model',model_id,'version',v),
 d.id,r,'unconfirmed',content,clock_timestamp()+make_interval(hours=>p.sent_hours),d.demo_session
 FROM quorum_private.drafts d WHERE d.id=which AND d.hospital=a.hospital AND d.owner=a.id
 AND (NOT a.demo OR d.demo_session=t) AND d.pending AND NOT d.used AND d.revision=r AND d.policy_version=v
 AND d.deadline>clock_timestamp() AND d.expires>clock_timestamp()
 ON CONFLICT DO NOTHING RETURNING seq INTO rec;
 RETURN rec;
END $$;

-- Held for the body handoff only. Revocation can win while connecting.
CREATE OR REPLACE FUNCTION quorum_api.ai_dispatch(t bytea,n bigint) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts:=quorum_private.authorize(t,'researcher');
BEGIN
 PERFORM 1 FROM quorum_private.ai_policy p JOIN quorum_private.ai_activity x USING(hospital,demo)
 JOIN quorum_private.drafts d ON d.id=x.draft
 WHERE p.hospital=a.hospital AND p.demo=a.demo AND x.actor=a.id AND x.seq=n AND x.outcome='unconfirmed'
 AND p.version=d.policy_version AND p.chosen=x.destination->>'service' AND x.body IS NOT NULL
 AND (session_user::text NOT LIKE 'quorum_demo_public_%' OR EXISTS (
   SELECT FROM quorum_private.ai_spend s WHERE s.draft=d.id AND s.revision=d.revision
     AND s.charged=(clock_timestamp() AT TIME ZONE 'UTC')::date AND s.micros=6000))
 AND d.pending AND d.revision=x.revision AND d.deadline>clock_timestamp() AND d.expires>clock_timestamp()
 AND (NOT a.demo OR x.visitor=t) FOR SHARE OF p,d;
 IF NOT FOUND THEN RETURN false; END IF;
 UPDATE quorum_private.ai_activity SET outcome='sent' WHERE seq=n AND outcome='unconfirmed';
 RETURN FOUND;
END $$;

CREATE OR REPLACE FUNCTION quorum_api.ai_outcome(t bytea,n bigint,result text) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts:=quorum_private.authorize(t,'researcher');
BEGIN
 UPDATE quorum_private.ai_activity SET outcome=result WHERE hospital=a.hospital AND demo=a.demo
 AND actor=a.id AND (NOT a.demo OR visitor=t) AND seq=n AND outcome IN ('unconfirmed','sent')
 AND result IN ('responded','cancelled','delivery uncertain','service error');
END $$;

CREATE OR REPLACE FUNCTION quorum_api.ai_history(t bytea,prior bigint) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts:=quorum_private.authorize(t);
BEGIN
 IF a.role NOT IN ('officer','researcher') THEN RAISE insufficient_privilege; END IF;
 RETURN coalesce((SELECT jsonb_agg(item ORDER BY seq DESC) FROM (
 SELECT x.seq,jsonb_build_object('id',x.seq,'at',x.happened,'who',CASE WHEN u.demo THEN 'Visitor' ELSE u.email END,'event',x.event,'target',x.destination,
 'original',x.original,'expires',x.expires,'outcome',x.outcome,
 'available',x.body IS NOT NULL AND x.expires>clock_timestamp() AND (NOT a.demo OR x.visitor=t)) item
 FROM quorum_private.ai_activity x JOIN quorum_private.accounts u ON u.id=x.actor
 WHERE x.hospital=a.hospital AND x.demo=a.demo AND (prior IS NULL OR x.seq<prior)
 AND (session_user::text NOT LIKE 'quorum_demo_public_%' OR x.visitor=t)
 AND (a.role='officer' OR (x.actor=a.id AND (NOT a.demo OR x.visitor=t)))
 ORDER BY x.seq DESC LIMIT 40) q),'[]'::jsonb);
END $$;

CREATE OR REPLACE FUNCTION quorum_api.ai_open(t bytea,n bigint) RETURNS text
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts:=quorum_private.authorize(t); x quorum_private.ai_activity;
BEGIN
 SELECT * INTO x FROM quorum_private.ai_activity WHERE hospital=a.hospital AND demo=a.demo AND seq=n
 AND body IS NOT NULL AND expires>clock_timestamp() AND (NOT a.demo OR visitor=t)
 AND (a.role='officer' OR (a.role='researcher' AND actor=a.id)) FOR SHARE;
 IF NOT FOUND THEN RETURN NULL; END IF;
 INSERT INTO quorum_private.ai_activity(hospital,demo,actor,event,destination,original,visitor)
 VALUES(a.hospital,a.demo,a.id,'opened',x.destination,n,x.visitor);
 RETURN x.body;
END $$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA quorum_private FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA quorum_api FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA quorum_private FROM PUBLIC;
