BEGIN;

CREATE OR REPLACE FUNCTION public.is_account_login_locked(
    target_identifier text,
    target_client_fingerprint text
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    normalized_identifier text;
    target_user_id uuid;
BEGIN
    IF COALESCE(auth.role(), '') <> 'service_role' THEN
        RAISE EXCEPTION 'Authorized server required.'
            USING ERRCODE = '42501';
    END IF;
    IF target_client_fingerprint IS NULL
       OR target_client_fingerprint !~ '^[0-9a-f]{64}$' THEN
        RAISE EXCEPTION 'Invalid client fingerprint.'
            USING ERRCODE = '22023';
    END IF;

    normalized_identifier := lower(btrim(COALESCE(target_identifier, '')));
    IF normalized_identifier = ''
       OR length(normalized_identifier) > 320
       OR normalized_identifier ~ '[[:cntrl:]]' THEN
        RETURN FALSE;
    END IF;

    SELECT account.id
    INTO target_user_id
    FROM auth.users AS account
    WHERE lower(account.email) = normalized_identifier
    LIMIT 1;

    IF target_user_id IS NULL THEN
        RETURN FALSE;
    END IF;

    RETURN EXISTS (
        SELECT 1
        FROM public.account_login_lockouts AS lockout
        WHERE lockout.user_id = target_user_id
          AND lockout.client_fingerprint = target_client_fingerprint
          AND lockout.locked_until > statement_timestamp()
    );
END;
$$;

REVOKE ALL ON FUNCTION public.is_account_login_locked(text, text)
    FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.is_account_login_locked(text, text)
    TO service_role;

NOTIFY pgrst, 'reload schema';
COMMIT;
