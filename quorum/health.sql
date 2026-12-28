-- Only the calling hospital's operational state. No account or data totals.
CREATE OR REPLACE FUNCTION quorum_api.health() RETURNS jsonb
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
 SELECT jsonb_build_object('schema',i.version,'count_revision',s.count_revision,
     'draft_format',quorum_api.draft_format(),
     'cleanup',coalesce(p.cleaned>clock_timestamp()-interval '150 seconds',false))
 FROM quorum_private.installation i CROSS JOIN quorum_private.sites s
 JOIN quorum_private.ai_policy p ON p.hospital=s.hospital AND p.demo=(session_user::text LIKE 'quorum_demo_%')
 WHERE s.hospital=quorum_private.site() AND s.snapshot_digest IS NOT NULL
$$;
REVOKE ALL ON FUNCTION quorum_api.health() FROM PUBLIC;

CREATE OR REPLACE FUNCTION quorum_api.schema_version() RETURNS integer
LANGUAGE sql SECURITY DEFINER SET search_path=pg_catalog,pg_temp AS $$
 SELECT version FROM quorum_private.installation
$$;
REVOKE ALL ON FUNCTION quorum_api.schema_version() FROM PUBLIC;
