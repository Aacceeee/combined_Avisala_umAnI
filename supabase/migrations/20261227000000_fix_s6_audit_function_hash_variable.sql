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
    computed_entry_hash text;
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
        audit_event.entry_hash,
        public.audit_genesis_hash()
    )
    INTO last_hash
    FROM public.audit_events AS audit_event
    WHERE audit_event.sequence_no IS NOT NULL
    ORDER BY audit_event.sequence_no DESC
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

    computed_entry_hash := encode(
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
        computed_entry_hash,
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
