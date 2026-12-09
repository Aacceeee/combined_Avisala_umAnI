-- Account lockout: 5 failed password attempts within 15 minutes locks for 15 minutes.
-- Run only against project ref qkxndanevpgpednluixv.
BEGIN;

DO $$
BEGIN
    IF to_regclass('auth.users') IS NULL
       OR to_regclass('public.user_roles') IS NULL
       OR to_regclass('public.profiles') IS NULL
       OR to_regclass('public.buyer_profiles') IS NULL
       OR to_regprocedure('public.current_user_access_status()') IS NULL
       OR to_regprocedure('public.record_audit_event(uuid,text,text,text,text,text,text,jsonb)') IS NULL
       OR to_regprocedure('public.mask_audit_identifier(text)') IS NULL THEN
        RAISE EXCEPTION
            'Apply the existing G1, G5, and G3 login migrations before this lockout patch.';
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS public.account_login_lockouts (
    user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    failed_attempts smallint NOT NULL
        CHECK (failed_attempts BETWEEN 1 AND 5),
    window_started_at timestamptz NOT NULL,
    locked_until timestamptz,
    updated_at timestamptz NOT NULL DEFAULT statement_timestamp()
);

ALTER TABLE public.account_login_lockouts ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.account_login_lockouts
    FROM PUBLIC, anon, authenticated, service_role;

CREATE OR REPLACE FUNCTION public.login_lock_status(target_identifier text)
RETURNS TABLE (is_locked boolean, retry_after_seconds integer)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    WITH requested_identifier AS (
        SELECT CASE
            WHEN target_identifier IS NULL
              OR length(btrim(target_identifier)) > 320
              OR target_identifier ~ '[[:cntrl:]]'
                THEN NULL
            ELSE lower(btrim(target_identifier))
        END AS normalized_email
    )
    SELECT
        COALESCE(
            lockout.locked_until > statement_timestamp(),
            FALSE
        ) AS is_locked,
        CASE
            WHEN lockout.locked_until > statement_timestamp()
                THEN GREATEST(
                    1,
                    ceil(
                        extract(
                            epoch FROM (
                                lockout.locked_until - statement_timestamp()
                            )
                        )
                    )::integer
                )
            ELSE 0
        END AS retry_after_seconds
    FROM requested_identifier requested
    LEFT JOIN auth.users account
      ON lower(account.email) = requested.normalized_email
    LEFT JOIN public.account_login_lockouts lockout
      ON lockout.user_id = account.id;
$$;

CREATE OR REPLACE FUNCTION public.record_login_failure_and_lock(
    target_identifier text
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
    normalized_identifier := lower(btrim(COALESCE(target_identifier, '')));
    IF normalized_identifier = ''
       OR length(normalized_identifier) > 320
       OR normalized_identifier ~ '[[:cntrl:]]' THEN
        normalized_identifier := '[invalid identifier]';
    ELSE
        SELECT account.id
        INTO target_user_id
        FROM auth.users account
        WHERE lower(account.email) = normalized_identifier
        LIMIT 1;
    END IF;

    IF target_user_id IS NOT NULL THEN
        INSERT INTO public.account_login_lockouts AS existing (
            user_id,
            failed_attempts,
            window_started_at,
            locked_until,
            updated_at
        )
        VALUES (
            target_user_id,
            1,
            attempt_time,
            NULL,
            attempt_time
        )
        ON CONFLICT (user_id) DO UPDATE
        SET failed_attempts = CASE
                WHEN existing.locked_until > attempt_time
                    THEN existing.failed_attempts
                WHEN existing.window_started_at
                    <= attempt_time - interval '15 minutes'
                    THEN 1
                ELSE existing.failed_attempts + 1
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

    PERFORM public.record_audit_event(
        NULL,
        'authentication',
        'login',
        'auth.users',
        NULL,
        'failure',
        public.mask_audit_identifier(normalized_identifier),
        jsonb_build_object('source', 'client_reported')
    );
END;
$$;

CREATE OR REPLACE FUNCTION public.record_login_failure(target_identifier text)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    PERFORM public.record_login_failure_and_lock(target_identifier);
END;
$$;

CREATE OR REPLACE FUNCTION public.clear_login_lockout()
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF auth.uid() IS NULL THEN
        RAISE EXCEPTION 'Authentication required.'
            USING ERRCODE = '42501';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM public.account_login_lockouts lockout
        WHERE lockout.user_id = auth.uid()
          AND lockout.locked_until > statement_timestamp()
    ) THEN
        RETURN FALSE;
    END IF;

    DELETE FROM public.account_login_lockouts
    WHERE user_id = auth.uid();
    RETURN TRUE;
END;
$$;

CREATE OR REPLACE FUNCTION public.current_user_access_status()
RETURNS TABLE (role_key text, is_active boolean)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp
AS $$
    WITH selected_role AS (
        SELECT ur.role_key, p.is_active AS profile_is_active
        FROM public.user_roles ur
        JOIN public.profiles p ON p.id = ur.user_id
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
                FROM public.buyer_profiles bp
                WHERE bp.user_id = auth.uid()
            ) THEN EXISTS (
                SELECT 1
                FROM public.buyer_profiles bp
                WHERE bp.user_id = auth.uid()
                  AND bp.is_active IS TRUE
            )
            ELSE TRUE
        END
        AND NOT EXISTS (
            SELECT 1
            FROM public.account_login_lockouts lockout
            WHERE lockout.user_id = auth.uid()
              AND lockout.locked_until > statement_timestamp()
        )
    FROM selected_role;
$$;

REVOKE ALL ON FUNCTION public.login_lock_status(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.login_lock_status(text) TO anon, authenticated;
REVOKE ALL ON FUNCTION public.record_login_failure_and_lock(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.record_login_failure_and_lock(text)
    TO anon, authenticated;
REVOKE ALL ON FUNCTION public.record_login_failure(text) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION public.record_login_failure(text) TO anon, authenticated;
REVOKE ALL ON FUNCTION public.clear_login_lockout() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.clear_login_lockout() TO authenticated;
REVOKE ALL ON FUNCTION public.current_user_access_status() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.current_user_access_status() TO authenticated;

NOTIFY pgrst, 'reload schema';
COMMIT;
