DO $$
BEGIN
    IF to_regprocedure('public.redact_legacy_audit_json(jsonb)') IS NULL THEN
        RAISE EXCEPTION
            'The public.redact_legacy_audit_json(jsonb) function must exist before fixing audit redaction.';
    END IF;
END
$$;

CREATE OR REPLACE FUNCTION public.redact_legacy_audit_json(value jsonb)
RETURNS jsonb
LANGUAGE plpgsql
IMMUTABLE
STRICT
SET search_path = pg_catalog, public, pg_temp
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
                        'contact_number', 'phone_number', 'phone',
                        'address', 'location', 'latitude', 'longitude',
                        'email', 'email_address', 'rejection_reason',
                        'status_note', 'session_id'
                    ) THEN to_jsonb('[REDACTED]'::text)
                    ELSE public.redact_legacy_audit_json(entry.value)
                END
            ),
            '{}'::jsonb
        )
        INTO result
        FROM jsonb_each(value) AS entry;
        RETURN result;
    ELSIF jsonb_typeof(value) = 'array' THEN
        SELECT COALESCE(
            jsonb_agg(public.redact_legacy_audit_json(item.value)),
            '[]'::jsonb
        )
        INTO result
        FROM jsonb_array_elements(value) AS item(value);
        RETURN result;
    END IF;
    RETURN value;
END;
$$;
