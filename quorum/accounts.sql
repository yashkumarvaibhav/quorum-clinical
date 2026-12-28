-- Separate trust domains for password verification, normal requests and demos.
CREATE TABLE IF NOT EXISTS quorum_private.accounts (
    id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    hospital uuid NOT NULL REFERENCES quorum_private.sites,
    email text NOT NULL,
    role text NOT NULL CHECK(role IN ('researcher','manager','officer','admin')),
    demo boolean NOT NULL DEFAULT false,
    blocked boolean NOT NULL DEFAULT false,
    verifier bytea,
    invitation bytea UNIQUE,
    deadline timestamptz,
    UNIQUE(hospital,email)
);
CREATE TABLE IF NOT EXISTS quorum_private.sessions (
    digest bytea PRIMARY KEY,
    account uuid NOT NULL REFERENCES quorum_private.accounts,
    expires timestamptz NOT NULL
);
CREATE TABLE IF NOT EXISTS quorum_private.attempts (
    hospital uuid NOT NULL REFERENCES quorum_private.sites,
    address bytea NOT NULL,
    attempts int NOT NULL,
    until_at timestamptz NOT NULL,
    PRIMARY KEY(hospital,address)
);
ALTER TABLE quorum_private.attempts ADD COLUMN IF NOT EXISTS next_try timestamptz;
CREATE INDEX IF NOT EXISTS expired_attempts ON quorum_private.attempts(hospital,until_at);
CREATE INDEX IF NOT EXISTS expired_sessions ON quorum_private.sessions(expires);
CREATE INDEX IF NOT EXISTS account_sessions ON quorum_private.sessions(account);
CREATE INDEX IF NOT EXISTS recent_decisions ON quorum_private.decisions(hospital,seq DESC);

CREATE OR REPLACE FUNCTION quorum_private.site() RETURNS uuid
LANGUAGE sql STABLE AS $$
    SELECT hospital FROM quorum_private.readers WHERE login=session_user
$$;

CREATE OR REPLACE FUNCTION quorum_private.authorize(token bytea,required text DEFAULT NULL)
RETURNS quorum_private.accounts LANGUAGE plpgsql AS $$
DECLARE a quorum_private.accounts;
BEGIN
    IF current_setting('transaction_isolation') <> 'read committed' THEN
        RAISE insufficient_privilege;
    END IF;
    SELECT u.* INTO a FROM quorum_private.sessions s JOIN quorum_private.accounts u ON u.id=s.account
      WHERE s.digest=token AND u.hospital=quorum_private.site()
        AND u.demo=(session_user::text LIKE 'quorum_demo_%')
        AND NOT u.blocked AND s.expires>clock_timestamp()
      FOR SHARE OF u,s;
    IF NOT FOUND OR (required IS NOT NULL AND a.role<>required) THEN
        RAISE insufficient_privilege;
    END IF;
    RETURN a;
END $$;

CREATE OR REPLACE FUNCTION quorum_api.identity(token bytea,required text)
RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts := quorum_private.authorize(token,required);
BEGIN
    RETURN jsonb_build_object('role',a.role,'email',CASE WHEN a.demo THEN 'Demo '||a.role ELSE a.email END);
END $$;

CREATE OR REPLACE FUNCTION quorum_api.logout(token bytea) RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
    DELETE FROM quorum_private.sessions s USING quorum_private.accounts a
    WHERE digest=token AND a.id=s.account AND a.hospital=quorum_private.site()
$$;

-- Reserve attempts in a separate committed transaction before password hashing.
CREATE OR REPLACE FUNCTION quorum_api.attempt(address_text text) RETURNS TABLE(allowed boolean, verifier bytea)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE site uuid := quorum_private.site();
    tries int;
BEGIN
    DELETE FROM quorum_private.attempts WHERE hospital=site AND until_at<=clock_timestamp();
    INSERT INTO quorum_private.attempts AS old(hospital,address,attempts,until_at)
    VALUES(site,sha256(convert_to(address_text,'UTF8')),1,clock_timestamp()+interval '15 minutes')
    ON CONFLICT(hospital,address) DO UPDATE SET attempts=least(6,old.attempts+1),
        next_try=CASE WHEN old.attempts>=5 THEN clock_timestamp()+interval '1 second' END
      WHERE old.next_try IS NULL OR old.next_try<=clock_timestamp()
    RETURNING attempts INTO tries;
    -- At most one paced check per second across all processes. Never hand
    -- out a verifier for a refused reservation. A missing account with a
    -- reservation still takes the same dummy scrypt path as a bad password.
    IF NOT FOUND THEN RETURN QUERY SELECT false,NULL::bytea; RETURN; END IF;
    RETURN QUERY SELECT tries<=5, coalesce((SELECT a.verifier FROM quorum_private.accounts a
        WHERE a.hospital=site AND a.email=address_text AND NOT a.blocked AND NOT a.demo),''::bytea);
END $$;

CREATE OR REPLACE FUNCTION quorum_private.issue(person uuid,token bytea) RETURNS void
LANGUAGE plpgsql AS $$
BEGIN
    DELETE FROM quorum_private.sessions WHERE expires<=clock_timestamp();
    INSERT INTO quorum_private.sessions VALUES(token,person,clock_timestamp()+interval '8 hours');
END $$;

-- Only the password-verifying service login can complete a password login.
CREATE OR REPLACE FUNCTION quorum_api.complete(address_text text,checked bytea,token bytea) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE site uuid := quorum_private.site();
    person uuid;
BEGIN
    SELECT id INTO person FROM quorum_private.accounts WHERE hospital=site AND email=address_text
        AND NOT blocked AND NOT demo AND verifier=checked FOR SHARE;
    IF NOT FOUND THEN RETURN false; END IF;
    DELETE FROM quorum_private.attempts WHERE hospital=site AND address=sha256(convert_to(address_text,'UTF8'));
    PERFORM quorum_private.issue(person,token);
    RETURN true;
END $$;

CREATE OR REPLACE FUNCTION quorum_api.demo(chosen text, token bytea) RETURNS void
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE person uuid;
BEGIN
    IF chosen='researcher' THEN
        INSERT INTO quorum_private.accounts(hospital,email,role,demo)
            VALUES(quorum_private.site(),'Visitor '||gen_random_uuid(),chosen,true) RETURNING id INTO person;
    ELSE
        SELECT id INTO STRICT person FROM quorum_private.accounts WHERE hospital=quorum_private.site()
            AND demo AND role=chosen AND NOT blocked FOR SHARE;
    END IF;
    PERFORM quorum_private.issue(person,token);
END $$;

CREATE OR REPLACE FUNCTION quorum_api.invite(token bytea,address_text text,chosen text,ticket bytea)
RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts := quorum_private.authorize(token,'admin');
    target uuid;
BEGIN
    IF a.demo THEN RAISE insufficient_privilege; END IF;
    INSERT INTO quorum_private.accounts(hospital,email,role,invitation,deadline)
      VALUES(a.hospital,address_text,chosen,ticket,clock_timestamp()+interval '24 hours')
      ON CONFLICT(hospital,email) DO UPDATE SET invitation=ticket,role=chosen,deadline=excluded.deadline
        WHERE accounts.verifier IS NULL AND NOT accounts.blocked AND NOT accounts.demo
      RETURNING id INTO target;
    IF NOT FOUND THEN RETURN false; END IF;
    PERFORM quorum_private.record_change(a.hospital,'invite',a.id,target,chosen);
    RETURN true;
END $$;

CREATE OR REPLACE FUNCTION quorum_api.accept(ticket bytea,checked bytea) RETURNS boolean
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE person uuid;
BEGIN
    UPDATE quorum_private.accounts SET verifier=checked,invitation=NULL,deadline=NULL
      WHERE hospital=quorum_private.site() AND invitation=ticket AND NOT blocked AND NOT demo
        AND deadline>clock_timestamp() AND verifier IS NULL RETURNING id INTO person;
    IF NOT FOUND THEN RETURN false; END IF;
    PERFORM quorum_private.record_change(quorum_private.site(),'accept',person);
    RETURN true;
END $$;

CREATE OR REPLACE FUNCTION quorum_api.members(token bytea) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts := quorum_private.authorize(token,'admin');
BEGIN
    RETURN (SELECT jsonb_agg(jsonb_build_object(
        'email',email,'role',role,'self',id=a.id,
        'status',CASE WHEN blocked THEN 'Blocked' WHEN verifier IS NULL AND NOT demo
                      THEN 'Invited' ELSE 'Active' END) ORDER BY email)
        FROM quorum_private.accounts WHERE hospital=a.hospital AND demo=a.demo
          AND (NOT a.demo OR email='Demo '||role));
END $$;

-- Serialize BEFORE locking the caller. Every change must leave its author
-- active, signed in and an administrator. Two admins cannot remove each other.
CREATE OR REPLACE FUNCTION quorum_private.manage(token bytea,address_text text,disabled boolean,chosen text)
RETURNS boolean LANGUAGE plpgsql AS $$
DECLARE a quorum_private.accounts;
    target uuid;
BEGIN
    PERFORM pg_advisory_xact_lock(2,hashtext(quorum_private.site()::text));
    a := quorum_private.authorize(token,'admin');
    IF a.demo THEN RAISE insufficient_privilege; END IF;
    UPDATE quorum_private.accounts SET blocked=coalesce(disabled,blocked),
        role=coalesce(chosen,role),
        invitation=CASE WHEN disabled THEN NULL ELSE invitation END,
        deadline=CASE WHEN disabled THEN NULL ELSE deadline END
      WHERE hospital=a.hospital AND email=address_text AND id<>a.id AND NOT demo
        AND (disabled IS NOT NULL OR (chosen IS NOT NULL AND verifier IS NOT NULL))
      RETURNING id INTO target;
    IF NOT FOUND THEN RETURN false; END IF;
    DELETE FROM quorum_private.sessions WHERE account=target;
    PERFORM quorum_private.record_change(a.hospital,
        CASE WHEN disabled THEN 'block' WHEN NOT disabled THEN 'unblock' ELSE 'role' END,
        a.id,target,chosen);
    RETURN true;
END $$;

CREATE OR REPLACE FUNCTION quorum_api.block(token bytea,address_text text,disabled boolean)
RETURNS boolean LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
    SELECT quorum_private.manage(token,address_text,disabled,NULL)
$$;

CREATE OR REPLACE FUNCTION quorum_api.change_role(token bytea,address_text text,chosen text)
RETURNS boolean LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
    SELECT quorum_private.manage(token,address_text,NULL,chosen)
$$;

CREATE OR REPLACE FUNCTION quorum_api.ask(token bytea,p jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts;
BEGIN
    PERFORM pg_advisory_xact_lock_shared(4,hashtext(quorum_private.site()::text));
    a := quorum_private.authorize(token,'researcher');
    -- Upgrading shared functions does not rebuild another site's projection.
    IF NOT EXISTS (SELECT FROM quorum_private.sites WHERE hospital=a.hospital AND count_revision=2) THEN
        RETURN '{"status":"unavailable"}';
    END IF;
    RETURN quorum_private.decide(a.hospital,p,'api',NULL,a.id) || '{"count_revision":2}'::jsonb;
END $$;

-- A batch contains exactly one typed manual plan in one realm. Lock every
-- authorized account and session through commit. Bad cookies and other roles
-- receive no decision, even alongside a valid researcher.
CREATE OR REPLACE FUNCTION quorum_api.ask_batch(tokens bytea[],p jsonb) RETURNS jsonb
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE h uuid:=quorum_private.site(); t bytea; a quorum_private.accounts;
    actors uuid[]:='{}'; allowed boolean[]:='{}'; answer jsonb;
BEGIN
    IF cardinality(tokens) NOT BETWEEN 1 AND 96 THEN RAISE insufficient_privilege; END IF;
    PERFORM pg_advisory_xact_lock_shared(4,hashtext(h::text));
    FOREACH t IN ARRAY tokens LOOP
        BEGIN
            a:=quorum_private.authorize(t,'researcher');
            actors:=array_append(actors,a.id);
            allowed:=array_append(allowed,true);
        EXCEPTION WHEN insufficient_privilege THEN
            allowed:=array_append(allowed,false);
        END;
    END LOOP;
    IF cardinality(actors)>0 AND EXISTS(
        SELECT FROM quorum_private.sites WHERE hospital=h AND count_revision=2
    ) THEN
        answer:=quorum_private.decide_group(h,p,'api',NULL,actors) || '{"count_revision":2}'::jsonb;
    END IF;
    RETURN jsonb_build_object('allowed',allowed,'answer',answer);
END $$;

-- Return structured selectors only. Never expose a refusal's size, delta,
-- internal reference, membership, snapshot, source row or submitted free text.
-- Resolve an earlier visible answer here, before pagination. Keep the same
-- return signature so installing this function preserves other sites' grants.
CREATE OR REPLACE FUNCTION quorum_api.logbook(token bytea,audit boolean,before_id bigint)
RETURNS TABLE(cursor_id bigint,stamp timestamptz,who text,criteria jsonb,outcome text,total integer)
LANGUAGE plpgsql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
DECLARE a quorum_private.accounts := quorum_private.authorize(token,CASE WHEN audit THEN 'officer' ELSE 'researcher' END);
BEGIN
    RETURN QUERY
    SELECT d.seq,d.decided_at,CASE
        WHEN d.source='load' THEN 'Data import'
        WHEN d.source IN ('example','public_example') THEN 'Page example'
        WHEN a.demo OR u.demo THEN 'Visitor'
        ELSE coalesce(u.email,'Earlier request') END,
        CASE WHEN audit AND d.reason='small_difference' THEN
            jsonb_build_object('question',d.plan,'previous',prior.plan,'time',prior.decided_at,
                'group',d.known_group)
            ELSE jsonb_build_object('question',d.plan) END,
        CASE WHEN audit OR d.reason='released' THEN d.reason ELSE 'refused' END,
        CASE WHEN d.reason='released' AND NOT audit THEN cardinality(r.members) END
    FROM quorum_private.decisions d
    LEFT JOIN quorum_private.accounts u ON u.id=d.actor AND u.hospital=a.hospital
    LEFT JOIN quorum_private.releases r ON r.id=d.release_id AND r.hospital=a.hospital
    LEFT JOIN LATERAL (
        SELECT earlier.plan, earlier.decided_at
        FROM quorum_private.decisions earlier
        LEFT JOIN quorum_private.accounts owner ON owner.id=earlier.actor AND owner.hospital=a.hospital
        WHERE audit AND d.reason='small_difference' AND earlier.hospital=a.hospital
          AND earlier.release_id=d.release_id AND earlier.reason='released' AND earlier.seq<d.seq
          AND (NOT a.demo OR owner.demo OR earlier.source IN ('load','example','public_example'))
        ORDER BY earlier.seq DESC LIMIT 1
    ) prior ON true
    WHERE d.hospital=a.hospital AND (d.seq<before_id OR before_id IS NULL)
      AND (CASE WHEN audit THEN NOT a.demo OR u.demo OR d.source IN ('load','example','public_example') ELSE d.actor=a.id END)
    ORDER BY d.seq DESC LIMIT 50;
END $$;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA quorum_private FROM PUBLIC;
REVOKE ALL ON ALL FUNCTIONS IN SCHEMA quorum_api FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA quorum_private FROM PUBLIC;
