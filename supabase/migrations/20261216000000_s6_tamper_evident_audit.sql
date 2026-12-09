DO $$
BEGIN
    IF to_regclass('public.audit_events') IS NULL THEN
        RAISE EXCEPTION 'Apply the G5-G7 RBAC migration before S6.';
    END IF;
END
$$;

CREATE EXTENSION IF NOT EXISTS pgcrypto WITH SCHEMA extensions;

CREATE TABLE IF NOT EXISTS public.audit_chain_key_registry (
    key_id text PRIMARY KEY,
    vault_secret_name text NOT NULL,
    active boolean NOT NULL DEFAULT false,
    created_at timestamptz NOT NULL DEFAULT now(),
    retired_at timestamptz,
    CHECK ((active AND retired_at IS NULL) OR (NOT active))
);

INSERT INTO public.audit_chain_key_registry (
    key_id,
    vault_secret_name,
    active
)
VALUES (
    'v1',
    'UMANI_AUDIT_HMAC_KEY_V1',
    true
)
ON CONFLICT (key_id) DO UPDATE
SET vault_secret_name = EXCLUDED.vault_secret_name,
    active = EXCLUDED.active;

ALTER TABLE public.audit_chain_key_registry ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.audit_chain_key_registry
FROM PUBLIC, anon, authenticated, service_role;

ALTER TABLE public.audit_events
    ADD COLUMN IF NOT EXISTS sequence_no bigint,
    ADD COLUMN IF NOT EXISTS previous_hash text,
    ADD COLUMN IF NOT EXISTS entry_hash text,
    ADD COLUMN IF NOT EXISTS hmac_key_id text,
    ADD COLUMN IF NOT EXISTS chain_version integer,
    ADD COLUMN IF NOT EXISTS canonical_payload text,
    ADD COLUMN IF NOT EXISTS canonical_details text,
    ADD COLUMN IF NOT EXISTS backfill_key text,
    ADD COLUMN IF NOT EXISTS source_table text,
    ADD COLUMN IF NOT EXISTS source_id text,
    ADD COLUMN IF NOT EXISTS source_class text,
    ADD COLUMN IF NOT EXISTS provenance text;

ALTER TABLE public.audit_events
    DROP CONSTRAINT IF EXISTS audit_events_source_class_check,
    DROP CONSTRAINT IF EXISTS audit_events_chain_version_check,
    DROP CONSTRAINT IF EXISTS audit_events_sequence_no_check;

ALTER TABLE public.audit_events
    ADD CONSTRAINT audit_events_source_class_check
        CHECK (
            source_class IS NULL
            OR source_class IN (
                'verified_supabase_auth',
                'client_observed',
                'database_trigger',
                'authorized_server',
                'legacy'
            )
        ),
    ADD CONSTRAINT audit_events_chain_version_check
        CHECK (chain_version IS NULL OR chain_version = 1),
    ADD CONSTRAINT audit_events_sequence_no_check
        CHECK (sequence_no IS NULL OR sequence_no > 0);

CREATE OR REPLACE FUNCTION public.audit_genesis_hash()
RETURNS text
LANGUAGE sql
IMMUTABLE
STRICT
SET search_path = ''
AS $$ SELECT repeat('0', 64); $$;

CREATE OR REPLACE FUNCTION public.mask_audit_identifier(value text)
RETURNS text
LANGUAGE sql
IMMUTABLE
STRICT
SET search_path = ''
AS $$
    SELECT CASE
        WHEN value IS NULL OR btrim(value) = '' THEN '[invalid identifier]'
        WHEN strpos(lower(value), '@') > 1 THEN
            substr(lower(btrim(value)), 1, 1)
            || '***@'
            || substr(
                lower(btrim(value)),
                strpos(lower(btrim(value)), '@') + 1
            )
        ELSE '[identifier]'
    END;
$$;

CREATE OR REPLACE FUNCTION public.redact_audit_json(value jsonb)
RETURNS jsonb
LANGUAGE plpgsql
IMMUTABLE
STRICT
SET search_path = ''
AS $$
DECLARE
    result jsonb;
BEGIN
    IF jsonb_typeof(value) = 'object' THEN
        SELECT COALESCE(
            jsonb_object_agg(
                entry.key,
                CASE
                    WHEN lower(entry.key) IN (
                        'password', 'password_hash', 'password_digest',
                        'access_token', 'refresh_token', 'id_token', 'token',
                        'credential', 'credentials', 'secret', 'api_key',
                        'apikey', 'authorization', 'otp', 'recovery_token',
                        'confirmation_token', 'invitation_token',
                        'contact_number', 'phone_number', 'address',
                        'location', 'latitude', 'longitude', 'email',
                        'email_address', 'rejection_reason', 'status_note',
                        'phone', 'session_id'
                    ) THEN '[REDACTED]'
                    ELSE public.redact_audit_json(entry.value)
                END
            ),
            '{}'::jsonb
        )
        INTO result
        FROM jsonb_each(value) AS entry;
        RETURN result;
    ELSIF jsonb_typeof(value) = 'array' THEN
        SELECT COALESCE(
            jsonb_agg(public.redact_audit_json(item.value)),
            '[]'::jsonb
        )
        INTO result
        FROM jsonb_array_elements(value) AS item(value);
        RETURN result;
    END IF;
    RETURN value;
END;
$$;

CREATE OR REPLACE FUNCTION public.audit_canonical_json(value jsonb)
RETURNS text
LANGUAGE plpgsql
IMMUTABLE
SET search_path = ''
AS $$
DECLARE
    canonical text;
    canonical_number text;
    item jsonb;
BEGIN
    IF value IS NULL THEN
        RETURN 'null';
    END IF;

    CASE jsonb_typeof(value)
        WHEN 'null' THEN
            RETURN 'null';
        WHEN 'string' THEN
            RETURN to_jsonb(value #>> '{}')::text;
        WHEN 'boolean' THEN
            RETURN value::text;
        WHEN 'number' THEN
            canonical_number := (value::text)::numeric::text;
            IF strpos(canonical_number, '.') > 0 THEN
                canonical_number := rtrim(rtrim(canonical_number, '0'), '.');
            END IF;
            RETURN canonical_number;
        WHEN 'array' THEN
            SELECT COALESCE(
                '[' || string_agg(
                    public.audit_canonical_json(item.value),
                    ',' ORDER BY item.ordinality
                ) || ']',
                '[]'
            )
            INTO canonical
            FROM jsonb_array_elements(value) WITH ORDINALITY AS item(value, ordinality);
            RETURN canonical;
        WHEN 'object' THEN
            SELECT COALESCE(
                '{' || string_agg(
                    to_jsonb(entry.key)::text
                    || ':'
                    || public.audit_canonical_json(entry.value),
                    ',' ORDER BY encode(convert_to(entry.key, 'UTF8'), 'hex')
                ) || '}',
                '{}'
            )
            INTO canonical
            FROM jsonb_each(value) AS entry;
            RETURN canonical;
        ELSE
            RAISE EXCEPTION 'Unsupported JSON value type in audit details.';
    END CASE;
END;
$$;

CREATE OR REPLACE FUNCTION public.audit_canonical_field(value text)
RETURNS text
LANGUAGE sql
IMMUTABLE
STRICT
SET search_path = ''
AS $$
    SELECT octet_length(convert_to(COALESCE(value, ''), 'UTF8'))::text
        || ':'
        || COALESCE(value, '');
$$;

CREATE OR REPLACE FUNCTION public.audit_canonical_payload(
    previous_hash text,
    sequence_no bigint,
    chain_timestamp text,
    actor_user_id uuid,
    actor_identifier text,
    event_type text,
    event_action text,
    resource text,
    resource_id text,
    outcome text,
    source_class text,
    provenance text,
    details jsonb
)
RETURNS text
LANGUAGE plpgsql
IMMUTABLE
SET search_path = ''
AS $$
DECLARE
    canonical_details text;
BEGIN
    IF sequence_no IS NULL OR chain_timestamp IS NULL THEN
        RAISE EXCEPTION 'Audit sequence and timestamp are required.'
            USING ERRCODE = '22023';
    END IF;
    canonical_details := public.audit_canonical_json(details);
    RETURN
        public.audit_canonical_field('v1')
        || public.audit_canonical_field(COALESCE(previous_hash, public.audit_genesis_hash()))
        || public.audit_canonical_field(sequence_no::text)
        || public.audit_canonical_field(chain_timestamp)
        || public.audit_canonical_field(COALESCE(actor_user_id::text, ''))
        || public.audit_canonical_field(COALESCE(actor_identifier, ''))
        || public.audit_canonical_field(COALESCE(event_type, ''))
        || public.audit_canonical_field(COALESCE(event_action, ''))
        || public.audit_canonical_field(COALESCE(resource, ''))
        || public.audit_canonical_field(COALESCE(resource_id, ''))
        || public.audit_canonical_field(COALESCE(outcome, ''))
        || public.audit_canonical_field(COALESCE(source_class, ''))
        || public.audit_canonical_field(COALESCE(provenance, ''))
        || public.audit_canonical_field(canonical_details);
END;
$$;

CREATE OR REPLACE FUNCTION public.append_audit_event(
    actor_user_id uuid,
    event_type text,
    event_action text,
    resource text,
    resource_id text,
    outcome text,
    actor_identifier text DEFAULT NULL,
    details jsonb DEFAULT '{}'::jsonb,
    source_class text DEFAULT 'authorized_server',
    provenance text DEFAULT 'service'
)
RETURNS bigint
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    active_key record;
    signing_secret text;
    last_hash text;
    next_sequence bigint;
    chain_timestamp text;
    redacted_actor_identifier text;
    redacted_details jsonb;
    canonical_details text;
    canonical_payload text;
    entry_hash text;
    event_id bigint;
BEGIN
    IF event_type IS NULL
       OR event_action IS NULL
       OR resource IS NULL
       OR outcome IS NULL
       OR outcome NOT IN ('success', 'failure', 'denied') THEN
        RAISE EXCEPTION 'Invalid audit event fields.'
            USING ERRCODE = '22023';
    END IF;

    IF to_regnamespace('vault') IS NULL THEN
        RAISE EXCEPTION 'The Supabase Vault secret store is unavailable.'
            USING ERRCODE = '42501';
    END IF;

    PERFORM pg_advisory_xact_lock(
        hashtext('umani.audit_events.chain'),
        hashtext('v1')
    );

    SELECT key_id, vault_secret_name
    INTO active_key
    FROM public.audit_chain_key_registry
    WHERE active IS TRUE
    LIMIT 1
    FOR UPDATE;

    IF active_key.key_id IS NULL THEN
        RAISE EXCEPTION 'No active audit HMAC key is configured.'
            USING ERRCODE = '42501';
    END IF;

    EXECUTE
        'SELECT decrypted_secret
         FROM vault.decrypted_secrets
         WHERE name = $1
         LIMIT 1'
    INTO signing_secret
    USING active_key.vault_secret_name;

    IF signing_secret IS NULL OR length(signing_secret) < 32 THEN
        RAISE EXCEPTION 'The audit HMAC signing secret is missing or too short.'
            USING ERRCODE = '42501';
    END IF;

    redacted_actor_identifier := CASE
        WHEN actor_identifier IS NULL OR btrim(actor_identifier) = '' THEN NULL
        ELSE public.mask_audit_identifier(actor_identifier)
    END;

    SELECT COALESCE(MAX(sequence_no), 0)
    INTO next_sequence
    FROM public.audit_events;
    next_sequence := next_sequence + 1;

    SELECT COALESCE(
        entry_hash,
        public.audit_genesis_hash()
    )
    INTO last_hash
    FROM public.audit_events
    WHERE sequence_no IS NOT NULL
    ORDER BY sequence_no DESC
    LIMIT 1;

    IF last_hash IS NULL THEN
        last_hash := public.audit_genesis_hash();
    END IF;

    redacted_details := public.redact_audit_json(COALESCE(details, '{}'::jsonb));
    canonical_details := public.audit_canonical_json(redacted_details);
    chain_timestamp := to_char(
        statement_timestamp() AT TIME ZONE 'UTC',
        'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'
    );
    canonical_payload := public.audit_canonical_payload(
        last_hash,
        next_sequence,
        chain_timestamp,
        actor_user_id,
        redacted_actor_identifier,
        event_type,
        event_action,
        resource,
        resource_id,
        outcome,
        source_class,
        provenance,
        redacted_details
    );

    entry_hash := encode(
        extensions.hmac(
            convert_to(canonical_payload, 'UTF8'),
            convert_to(signing_secret, 'UTF8'),
            'sha256'
        ),
        'hex'
    );

    INSERT INTO public.audit_events (
        actor_user_id,
        actor_identifier,
        event_type,
        action,
        resource,
        resource_id,
        outcome,
        details,
        created_at,
        sequence_no,
        previous_hash,
        entry_hash,
        hmac_key_id,
        chain_version,
        canonical_payload,
        canonical_details,
        source_class,
        provenance
    )
    VALUES (
        actor_user_id,
        redacted_actor_identifier,
        event_type,
        event_action,
        resource,
        resource_id,
        outcome,
        redacted_details,
        statement_timestamp(),
        next_sequence,
        last_hash,
        entry_hash,
        active_key.key_id,
        1,
        canonical_payload,
        canonical_details,
        source_class,
        provenance
    )
    RETURNING id INTO event_id;

    RETURN event_id;
END;
$$;

REVOKE ALL ON FUNCTION public.append_audit_event(
    uuid, text, text, text, text, text, text, jsonb, text, text
) FROM PUBLIC, anon, authenticated;

GRANT EXECUTE ON FUNCTION public.append_audit_event(
    uuid, text, text, text, text, text, text, jsonb, text, text
) TO service_role;

CREATE OR REPLACE FUNCTION public.record_audit_event(
    actor_user_id uuid,
    event_type text,
    event_action text,
    resource text,
    resource_id text,
    outcome text,
    actor_identifier text DEFAULT NULL,
    details jsonb DEFAULT '{}'::jsonb
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    PERFORM public.append_audit_event(
        actor_user_id,
        event_type,
        event_action,
        resource,
        resource_id,
        outcome,
        actor_identifier,
        details,
        'authorized_server',
        'service_role'
    );
END;
$$;

CREATE OR REPLACE FUNCTION public.record_permission_denial(
    actor_user_id uuid,
    permission_key text,
    resource text,
    resource_id text DEFAULT NULL
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF actor_user_id IS NULL OR permission_key IS NULL OR resource IS NULL THEN
        RAISE EXCEPTION 'A verified actor and permission are required.'
            USING ERRCODE = '22023';
    END IF;
    PERFORM public.append_audit_event(
        actor_user_id,
        'authorization',
        'permission_denied',
        resource,
        resource_id,
        'denied',
        NULL,
        jsonb_build_object('permission_key', permission_key),
        'authorized_server',
        'edge_permission_check'
    );
END;
$$;

CREATE OR REPLACE FUNCTION public.record_login_success()
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF auth.uid() IS NULL THEN
        RAISE EXCEPTION 'Authentication required.'
            USING ERRCODE = '42501';
    END IF;
    PERFORM public.append_audit_event(
        auth.uid(),
        'authentication',
        'login',
        'auth.users',
        auth.uid()::text,
        'success',
        NULL,
        '{}'::jsonb,
        'verified_supabase_auth',
        'supabase_auth_client'
    );
END;
$$;

CREATE OR REPLACE FUNCTION public.record_login_failure(target_identifier text)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    normalized_identifier text;
BEGIN
    normalized_identifier := lower(btrim(COALESCE(target_identifier, '')));
    IF normalized_identifier = ''
       OR length(normalized_identifier) > 320
       OR normalized_identifier ~ '[[:cntrl:]]' THEN
        normalized_identifier := '[invalid identifier]';
    END IF;
    PERFORM public.append_audit_event(
        NULL,
        'authentication',
        'login',
        'auth.users',
        NULL,
        'failure',
        public.mask_audit_identifier(normalized_identifier),
        jsonb_build_object('source', 'client_observed'),
        'client_observed',
        'application_auth_client'
    );
END;
$$;

DO $$
DECLARE
    active_key record;
    signing_secret text;
    existing_event record;
    legacy_log record;
    existing_backfill record;
    masked_actor_identifier text;
    next_sequence bigint := 0;
    last_hash text := public.audit_genesis_hash();
    chain_timestamp text;
    canonical_payload text;
    entry_hash text;
    redacted_details jsonb;
    canonical_details text;
BEGIN
    SELECT key_id, vault_secret_name
    INTO active_key
    FROM public.audit_chain_key_registry
    WHERE active IS TRUE
    LIMIT 1;

    IF active_key.key_id IS NULL THEN
        RAISE EXCEPTION 'No active audit HMAC key is configured.'
            USING ERRCODE = '42501';
    END IF;

    EXECUTE
        'SELECT decrypted_secret
         FROM vault.decrypted_secrets
         WHERE name = $1
         LIMIT 1'
    INTO signing_secret
    USING active_key.vault_secret_name;

    IF signing_secret IS NULL OR length(signing_secret) < 32 THEN
        RAISE EXCEPTION 'The audit HMAC signing secret is missing or too short.'
            USING ERRCODE = '42501';
    END IF;

    SELECT COALESCE(MAX(sequence_no), 0)
    INTO next_sequence
    FROM public.audit_events;

    SELECT COALESCE(
        (
            SELECT entry_hash
            FROM public.audit_events
            WHERE sequence_no IS NOT NULL
            ORDER BY sequence_no DESC
            LIMIT 1
        ),
        public.audit_genesis_hash()
    )
    INTO last_hash;

    IF EXISTS (
        SELECT 1
        FROM public.audit_events
        WHERE sequence_no IS NULL
          AND backfill_key IS NOT NULL
    ) THEN
        RAISE EXCEPTION
            'Conflicting partial audit backfill detected.'
            USING ERRCODE = '40001';
    END IF;

    FOR existing_event IN
        SELECT *
        FROM public.audit_events
        WHERE sequence_no IS NULL
          AND backfill_key IS NULL
        ORDER BY id ASC
        FOR UPDATE
    LOOP
        next_sequence := next_sequence + 1;
        redacted_details := public.redact_audit_json(
            COALESCE(existing_event.details, '{}'::jsonb)
        );
        canonical_details := public.audit_canonical_json(redacted_details);
        chain_timestamp := to_char(
            existing_event.created_at AT TIME ZONE 'UTC',
            'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'
        );
        masked_actor_identifier := CASE
            WHEN existing_event.actor_identifier IS NULL THEN NULL
            ELSE public.mask_audit_identifier(existing_event.actor_identifier)
        END;
        canonical_payload := public.audit_canonical_payload(
            last_hash,
            next_sequence,
            chain_timestamp,
            existing_event.actor_user_id,
            masked_actor_identifier,
            existing_event.event_type,
            existing_event.action,
            existing_event.resource,
            existing_event.resource_id,
            existing_event.outcome,
            'legacy',
            'pre_s6_migration_redacted',
            redacted_details
        );
        entry_hash := encode(
            extensions.hmac(
                convert_to(canonical_payload, 'UTF8'),
                convert_to(signing_secret, 'UTF8'),
                'sha256'
            ),
            'hex'
        );

        UPDATE public.audit_events
        SET sequence_no = next_sequence,
            previous_hash = last_hash,
            entry_hash = entry_hash,
            hmac_key_id = active_key.key_id,
            chain_version = 1,
            canonical_payload = canonical_payload,
            canonical_details = canonical_details,
            actor_identifier = masked_actor_identifier,
            backfill_key = 'audit_events:' || existing_event.id::text,
            source_table = 'audit_events',
            source_id = existing_event.id::text,
            source_class = 'legacy',
            provenance = 'pre_s6_migration_redacted',
            details = redacted_details
        WHERE id = existing_event.id;
        last_hash := entry_hash;
    END LOOP;

    IF to_regclass('public.audit_logs') IS NOT NULL THEN
        FOR legacy_log IN
            SELECT *
            FROM public.audit_logs
            ORDER BY id ASC
        LOOP
            SELECT *
            INTO existing_backfill
            FROM public.audit_events
            WHERE backfill_key = 'audit_logs:' || legacy_log.id::text;

            IF existing_backfill.id IS NOT NULL THEN
                IF existing_backfill.actor_user_id IS DISTINCT FROM legacy_log.actor_user_id
                   OR existing_backfill.action IS DISTINCT FROM lower(legacy_log.action)
                   OR existing_backfill.resource IS DISTINCT FROM legacy_log.table_name
                   OR existing_backfill.resource_id IS DISTINCT FROM legacy_log.record_id
                   OR existing_backfill.outcome IS DISTINCT FROM 'success'
                   OR existing_backfill.event_type IS DISTINCT FROM 'data_change'
                   OR existing_backfill.actor_identifier IS NOT NULL
                   OR existing_backfill.created_at IS DISTINCT FROM legacy_log.created_at
                   OR existing_backfill.source_table IS DISTINCT FROM 'audit_logs'
                   OR existing_backfill.source_id IS DISTINCT FROM legacy_log.id::text
                   OR existing_backfill.provenance IS DISTINCT FROM
                      'pre_s6_migration_audit_logs_redacted'
                   OR existing_backfill.canonical_details IS DISTINCT FROM
                      public.audit_canonical_json(
                          public.redact_audit_json(
                              jsonb_build_object(
                                  'old', legacy_log.old_values,
                                  'new', legacy_log.new_values
                              )
                          )
                      ) THEN
                    RAISE EXCEPTION
                        'Conflicting audit log backfill identity for audit_logs.id=%.',
                        legacy_log.id
                        USING ERRCODE = '40001';
                END IF;
                CONTINUE;
            END IF;

            next_sequence := next_sequence + 1;
            redacted_details := public.redact_audit_json(
                jsonb_build_object(
                    'old', legacy_log.old_values,
                    'new', legacy_log.new_values
                )
            );
            canonical_details := public.audit_canonical_json(redacted_details);
            chain_timestamp := to_char(
                legacy_log.created_at AT TIME ZONE 'UTC',
                'YYYY-MM-DD"T"HH24:MI:SS.US"Z"'
            );
            canonical_payload := public.audit_canonical_payload(
                last_hash,
                next_sequence,
                chain_timestamp,
                legacy_log.actor_user_id,
                NULL,
                'data_change',
                lower(legacy_log.action),
                legacy_log.table_name,
                legacy_log.record_id,
                'success',
                'legacy',
                'pre_s6_migration_audit_logs_redacted',
                redacted_details
            );
            entry_hash := encode(
                extensions.hmac(
                    convert_to(canonical_payload, 'UTF8'),
                    convert_to(signing_secret, 'UTF8'),
                    'sha256'
                ),
                'hex'
            );

            INSERT INTO public.audit_events (
                actor_user_id,
                actor_identifier,
                event_type,
                action,
                resource,
                resource_id,
                outcome,
                details,
                created_at,
                sequence_no,
                previous_hash,
                entry_hash,
                hmac_key_id,
                chain_version,
                canonical_payload,
                canonical_details,
                backfill_key,
                source_table,
                source_id,
                source_class,
                provenance
            )
            VALUES (
                legacy_log.actor_user_id,
                NULL,
                'data_change',
                lower(legacy_log.action),
                legacy_log.table_name,
                legacy_log.record_id,
                'success',
                redacted_details,
                legacy_log.created_at,
                next_sequence,
                last_hash,
                entry_hash,
                active_key.key_id,
                1,
                canonical_payload,
                canonical_details,
                'audit_logs:' || legacy_log.id::text,
                'audit_logs',
                legacy_log.id::text,
                'legacy',
                'pre_s6_migration_audit_logs_redacted'
            );
            last_hash := entry_hash;
        END LOOP;
    END IF;
END
$$;

-- Backfill order is intentionally stable by source and ID, not globally
-- chronological; source timestamps remain the event-time record.
-- G1 and G5 may have recorded the same mutation in separate audit stores.
-- Preserve both source identities rather than deduplicating uncertain matches.
ALTER TABLE public.audit_events
    DROP CONSTRAINT IF EXISTS audit_events_sequence_no_unique,
    DROP CONSTRAINT IF EXISTS audit_events_backfill_key_unique;

ALTER TABLE public.audit_events
    ADD CONSTRAINT audit_events_sequence_no_unique UNIQUE (sequence_no),
    ADD CONSTRAINT audit_events_backfill_key_unique UNIQUE (backfill_key);

ALTER TABLE public.audit_events
    ALTER COLUMN sequence_no SET NOT NULL,
    ALTER COLUMN previous_hash SET NOT NULL,
    ALTER COLUMN entry_hash SET NOT NULL,
    ALTER COLUMN hmac_key_id SET NOT NULL,
    ALTER COLUMN chain_version SET NOT NULL,
    ALTER COLUMN canonical_payload SET NOT NULL,
    ALTER COLUMN canonical_details SET NOT NULL,
    ALTER COLUMN source_class SET NOT NULL,
    ALTER COLUMN provenance SET NOT NULL;

CREATE OR REPLACE FUNCTION public.capture_umani_audit_event()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    previous_row jsonb;
    current_row jsonb;
    row_id text;
BEGIN
    IF TG_OP IN ('UPDATE', 'DELETE') THEN
        previous_row := public.redact_audit_json(to_jsonb(OLD));
    END IF;
    IF TG_OP IN ('INSERT', 'UPDATE') THEN
        current_row := public.redact_audit_json(to_jsonb(NEW));
    END IF;

    row_id := COALESCE(
        current_row ->> 'id',
        previous_row ->> 'id',
        current_row ->> 'user_id',
        previous_row ->> 'user_id'
    );

    PERFORM public.append_audit_event(
        auth.uid(),
        CASE WHEN TG_TABLE_NAME = 'user_roles' THEN 'role_change' ELSE 'data_change' END,
        lower(TG_OP),
        TG_TABLE_SCHEMA || '.' || TG_TABLE_NAME,
        row_id,
        'success',
        NULL,
        jsonb_build_object(
            'old', previous_row,
            'new', current_row
        ),
        'database_trigger',
        'postgres_trigger'
    );

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

DO $$
DECLARE
    table_name text;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'profiles',
        'farmer_profiles',
        'buyer_profiles',
        'buyer_offers',
        'comparisons',
        'comparison_results',
        'user_roles'
    ]
    LOOP
        EXECUTE format(
            'DROP TRIGGER IF EXISTS umani_audit_log_changes ON public.%I',
            table_name
        );
        EXECUTE format(
            'DROP TRIGGER IF EXISTS umani_audit_event_changes ON public.%I',
            table_name
        );
        EXECUTE format(
            'CREATE TRIGGER umani_audit_event_changes '
            'AFTER INSERT OR UPDATE OR DELETE ON public.%I '
            'FOR EACH ROW EXECUTE FUNCTION public.capture_umani_audit_event()',
            table_name
        );
    END LOOP;
END
$$;

-- Retain the G1 SECURITY DEFINER reader, which returns redacted legacy rows,
-- but prevent direct authenticated reads of unredacted historical audit_logs.
REVOKE SELECT ON TABLE public.audit_logs FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION public.auditor_read_events()
RETURNS SETOF jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF auth.uid() IS NULL
       OR NOT public.has_permission('audit.logs.read') THEN
        RAISE EXCEPTION 'Insufficient permission to read audit events.'
            USING ERRCODE = '42501';
    END IF;

    RETURN QUERY
    SELECT jsonb_build_object(
        'id', event_row.id,
        'sequence_no', event_row.sequence_no,
        'actor_user_id', event_row.actor_user_id,
        'actor_identifier', public.mask_audit_identifier(event_row.actor_identifier),
        'event_type', event_row.event_type,
        'action', event_row.action,
        'resource', event_row.resource,
        'resource_id', event_row.resource_id,
        'outcome', event_row.outcome,
        'details', public.redact_audit_json(event_row.details),
        'created_at', event_row.created_at,
        'previous_hash', event_row.previous_hash,
        'entry_hash', event_row.entry_hash,
        'hmac_key_id', event_row.hmac_key_id,
        'chain_version', event_row.chain_version,
        'canonical_details', event_row.canonical_details,
        'backfill_key', event_row.backfill_key,
        'source_table', event_row.source_table,
        'source_id', event_row.source_id,
        'source_class', event_row.source_class,
        'provenance', event_row.provenance
    )
    FROM public.audit_events AS event_row
    WHERE event_row.sequence_no IS NOT NULL
    ORDER BY event_row.sequence_no ASC;
END;
$$;

REVOKE ALL ON TABLE public.audit_events
FROM PUBLIC, anon, authenticated;
REVOKE INSERT, UPDATE, DELETE, TRUNCATE
ON TABLE public.audit_events
FROM PUBLIC, anon, authenticated, service_role;

REVOKE ALL ON FUNCTION public.record_login_failure(text)
FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.record_login_failure(text)
TO anon, authenticated;

REVOKE ALL ON FUNCTION public.record_login_success()
FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.record_login_success()
TO authenticated;

REVOKE ALL ON FUNCTION public.record_permission_denial(
    uuid, text, text, text
) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.record_permission_denial(
    uuid, text, text, text
) TO service_role;

REVOKE ALL ON FUNCTION public.record_audit_event(
    uuid, text, text, text, text, text, text, jsonb
) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.record_audit_event(
    uuid, text, text, text, text, text, text, jsonb
) TO service_role;

REVOKE ALL ON FUNCTION public.auditor_read_events()
FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.auditor_read_events()
TO authenticated;

NOTIFY pgrst, 'reload schema';
