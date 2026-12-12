BEGIN;

CREATE TABLE IF NOT EXISTS public.account_login_lockouts (
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    client_fingerprint text NOT NULL
        CHECK (client_fingerprint ~ '^[0-9a-f]{64}$'),
    failed_attempts smallint NOT NULL
        CHECK (failed_attempts BETWEEN 1 AND 5),
    window_started_at timestamptz NOT NULL,
    locked_until timestamptz,
    updated_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    PRIMARY KEY (user_id, client_fingerprint)
);

DO $$
BEGIN
    IF to_regclass('auth.users') IS NULL
       OR to_regclass('public.auditor_access_requests') IS NULL
       OR to_regclass('public.user_roles') IS NULL
       OR to_regclass('public.profiles') IS NULL
       OR to_regclass('public.buyer_profiles') IS NULL
       OR to_regprocedure(
           'public.has_recent_password_authentication(integer)'
       ) IS NULL
       OR to_regprocedure(
           'public.append_audit_event(uuid,text,text,text,text,text,text,jsonb,text,text)'
       ) IS NULL
       OR to_regprocedure('public.mask_audit_identifier(text)') IS NULL THEN
        RAISE EXCEPTION
           'Apply the Auth, RBAC, Auditor-request, and S6 audit migrations first.';
    END IF;
END
$$;

ALTER TABLE public.account_login_lockouts
    ADD COLUMN IF NOT EXISTS client_fingerprint text;

DO $$
DECLARE
    primary_key_name text;
    primary_key_definition text;
BEGIN
    -- Existing account-wide lockouts cannot safely be mapped to a client.
    DELETE FROM public.account_login_lockouts
    WHERE client_fingerprint IS NULL
       OR client_fingerprint !~ '^[0-9a-f]{64}$';

    ALTER TABLE public.account_login_lockouts
        ALTER COLUMN client_fingerprint SET NOT NULL;

    SELECT constraint_row.conname, pg_get_constraintdef(constraint_row.oid)
    INTO primary_key_name, primary_key_definition
    FROM pg_constraint AS constraint_row
    WHERE constraint_row.conrelid =
        'public.account_login_lockouts'::regclass
      AND constraint_row.contype = 'p';

    IF primary_key_name IS NOT NULL
       AND primary_key_definition NOT LIKE
           '%(user_id, client_fingerprint)%' THEN
        EXECUTE format(
            'ALTER TABLE public.account_login_lockouts DROP CONSTRAINT %I',
            primary_key_name
        );
        primary_key_name := NULL;
    END IF;

    IF primary_key_name IS NULL THEN
        ALTER TABLE public.account_login_lockouts
            ADD CONSTRAINT account_login_lockouts_pkey
            PRIMARY KEY (user_id, client_fingerprint);
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint AS constraint_row
        WHERE constraint_row.conrelid =
            'public.account_login_lockouts'::regclass
          AND constraint_row.conname =
            'account_login_lockouts_client_fingerprint_check'
    ) THEN
        ALTER TABLE public.account_login_lockouts
            ADD CONSTRAINT account_login_lockouts_client_fingerprint_check
            CHECK (client_fingerprint ~ '^[0-9a-f]{64}$');
    END IF;
END
$$;

ALTER TABLE public.account_login_lockouts ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.account_login_lockouts
    FROM PUBLIC, anon, authenticated, service_role;

DROP FUNCTION IF EXISTS public.record_login_failure(text);
DROP FUNCTION IF EXISTS public.record_login_failure_and_lock(text);
DROP FUNCTION IF EXISTS public.login_lock_status(text);
DROP FUNCTION IF EXISTS public.clear_login_lockout();

CREATE OR REPLACE FUNCTION public.record_account_login_failure(
    target_identifier text,
    target_client_fingerprint text
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    normalized_identifier text;
    target_user_id uuid;
    attempt_time timestamptz := statement_timestamp();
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
        normalized_identifier := '[invalid identifier]';
    ELSE
        SELECT account.id
        INTO target_user_id
        FROM auth.users AS account
        WHERE lower(account.email) = normalized_identifier
        LIMIT 1;
    END IF;

    IF target_user_id IS NOT NULL THEN
        INSERT INTO public.account_login_lockouts AS existing (
            user_id,
            client_fingerprint,
            failed_attempts,
            window_started_at,
            locked_until,
            updated_at
        )
        VALUES (
            target_user_id,
            target_client_fingerprint,
            1,
            attempt_time,
            NULL,
            attempt_time
        )
        ON CONFLICT (user_id, client_fingerprint) DO UPDATE
        SET failed_attempts = CASE
                WHEN existing.locked_until > attempt_time
                    THEN existing.failed_attempts
                WHEN existing.window_started_at
                    <= attempt_time - interval '15 minutes'
                    THEN 1
                ELSE LEAST(existing.failed_attempts + 1, 5)
            END,
            window_started_at = CASE
                WHEN existing.locked_until > attempt_time
                    THEN existing.window_started_at
                WHEN existing.window_started_at
                    <= attempt_time - interval '15 minutes'
                    THEN attempt_time
                ELSE existing.window_started_at
            END,
            locked_until = CASE
                WHEN existing.locked_until > attempt_time
                    THEN existing.locked_until
                WHEN existing.window_started_at
                    <= attempt_time - interval '15 minutes'
                    THEN NULL
                WHEN existing.failed_attempts + 1 >= 5
                    THEN attempt_time + interval '15 minutes'
                ELSE NULL
            END,
            updated_at = attempt_time;
    END IF;

    PERFORM public.append_audit_event(
        NULL,
        'authentication',
        'login',
        'auth.users',
        NULL,
        'failure',
        public.mask_audit_identifier(normalized_identifier),
        jsonb_build_object(
            'source', 'server_verified_edge',
            'client_scoped', TRUE
        ),
        'authorized_server',
        'login_lockout_edge_function'
    );
END;
$$;

CREATE OR REPLACE FUNCTION public.clear_login_lockout(
    target_user_id uuid,
    target_client_fingerprint text
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF COALESCE(auth.role(), '') <> 'service_role' THEN
        RAISE EXCEPTION 'Authorized server required.'
            USING ERRCODE = '42501';
    END IF;
    IF target_user_id IS NULL
       OR target_client_fingerprint IS NULL
       OR target_client_fingerprint !~ '^[0-9a-f]{64}$' THEN
        RAISE EXCEPTION 'Invalid login lockout target.'
            USING ERRCODE = '22023';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM public.account_login_lockouts AS lockout
        WHERE lockout.user_id = target_user_id
          AND lockout.client_fingerprint = target_client_fingerprint
          AND lockout.locked_until > statement_timestamp()
    ) THEN
        RETURN FALSE;
    END IF;

    DELETE FROM public.account_login_lockouts
    WHERE user_id = target_user_id
      AND client_fingerprint = target_client_fingerprint;
    RETURN TRUE;
END;
$$;

CREATE OR REPLACE FUNCTION public.validate_login_lockout_clear()
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    SELECT auth.uid() IS NOT NULL
       AND public.has_recent_password_authentication(300);
$$;

REVOKE ALL ON FUNCTION public.record_account_login_failure(text, text)
    FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.record_account_login_failure(text, text)
    TO service_role;
REVOKE ALL ON FUNCTION public.clear_login_lockout(uuid, text)
    FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.clear_login_lockout(uuid, text)
    TO service_role;
REVOKE ALL ON FUNCTION public.validate_login_lockout_clear()
    FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.validate_login_lockout_clear()
    TO authenticated;

CREATE OR REPLACE FUNCTION public.current_user_access_status()
RETURNS TABLE (role_key text, is_active boolean)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp
AS $$
    WITH selected_role AS (
        SELECT ur.role_key, profile.is_active AS profile_is_active
        FROM public.user_roles AS ur
        JOIN public.profiles AS profile ON profile.id = ur.user_id
        WHERE ur.user_id = auth.uid()
        ORDER BY
            CASE ur.assignment_source WHEN 'manual' THEN 0 ELSE 1 END,
            ur.role_key
        LIMIT 1
    )
    SELECT
        selected_role.role_key,
        selected_role.profile_is_active IS TRUE
        AND CASE
            WHEN EXISTS (
                SELECT 1
                FROM public.buyer_profiles AS buyer
                WHERE buyer.user_id = auth.uid()
            ) THEN EXISTS (
                SELECT 1
                FROM public.buyer_profiles AS buyer
                WHERE buyer.user_id = auth.uid()
                  AND buyer.is_active IS TRUE
            )
            ELSE TRUE
        END
    FROM selected_role
    UNION ALL
    SELECT 'auditor_pending'::text, FALSE
    WHERE NOT EXISTS (SELECT 1 FROM selected_role)
      AND EXISTS (
          SELECT 1
          FROM public.auditor_access_requests AS request
          WHERE request.user_id = auth.uid()
            AND request.status = 'pending'
      );
$$;

REVOKE ALL ON FUNCTION public.current_user_access_status()
    FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.current_user_access_status()
    TO authenticated;

NOTIFY pgrst, 'reload schema';
COMMIT;
