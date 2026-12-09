DO $$
BEGIN
    IF to_regclass('public.user_roles') IS NULL
       OR to_regprocedure('public.current_user_access_status()') IS NULL
       OR to_regprocedure('public.has_active_account()') IS NULL
       OR to_regclass('public.audit_events') IS NULL
       OR to_regprocedure('public.record_login_success()') IS NULL
       OR to_regprocedure('public.record_login_failure(text)') IS NULL THEN
        RAISE EXCEPTION
            'Apply the complete G1-G4 and G5-G7 migrations before this migration.';
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS public.revoked_auth_sessions (
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    session_id text NOT NULL CHECK (length(session_id) BETWEEN 1 AND 128),
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    PRIMARY KEY (user_id, session_id)
);

CREATE INDEX IF NOT EXISTS revoked_auth_sessions_expiry_idx
    ON public.revoked_auth_sessions (expires_at);

ALTER TABLE public.revoked_auth_sessions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.revoked_auth_sessions
    FROM PUBLIC, anon, authenticated, service_role;

CREATE OR REPLACE FUNCTION public.revoke_current_auth_session()
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    current_user_id uuid := auth.uid();
    claims jsonb := auth.jwt();
    current_session_id text;
    expiration_text text;
    expiration_epoch numeric;
BEGIN
    IF current_user_id IS NULL THEN
        RAISE EXCEPTION 'An authenticated session is required.'
            USING ERRCODE = '28000';
    END IF;

    current_session_id := NULLIF(claims ->> 'session_id', '');
    expiration_text := claims ->> 'exp';
    IF current_session_id IS NULL
       OR length(current_session_id) > 128
       OR expiration_text IS NULL
       OR expiration_text !~ '^[0-9]+([.][0-9]+)?$' THEN
        RAISE EXCEPTION 'The current authentication session is invalid.'
            USING ERRCODE = '28000';
    END IF;

    expiration_epoch := expiration_text::numeric;
    IF expiration_epoch <= extract(epoch FROM statement_timestamp()) THEN
        RAISE EXCEPTION 'The current authentication session has expired.'
            USING ERRCODE = '28000';
    END IF;

    DELETE FROM public.revoked_auth_sessions
    WHERE expires_at <= statement_timestamp();

    INSERT INTO public.revoked_auth_sessions (
        user_id,
        session_id,
        expires_at
    )
    VALUES (
        current_user_id,
        current_session_id,
        to_timestamp(expiration_epoch::double precision)
    )
    ON CONFLICT (user_id, session_id) DO NOTHING;

    RETURN TRUE;
END;
$$;

GRANT EXECUTE ON FUNCTION public.revoke_current_auth_session() TO authenticated;
REVOKE ALL ON FUNCTION public.revoke_current_auth_session() FROM PUBLIC, anon;

CREATE OR REPLACE FUNCTION public.has_active_account()
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    SELECT auth.uid() IS NOT NULL
       AND NULLIF(auth.jwt() ->> 'session_id', '') IS NOT NULL
       AND NOT EXISTS (
            SELECT 1
            FROM public.revoked_auth_sessions revoked
            WHERE revoked.user_id = auth.uid()
              AND revoked.session_id = auth.jwt() ->> 'session_id'
              AND revoked.expires_at > statement_timestamp()
       )
       AND COALESCE(
            (
                SELECT access.is_active
                FROM public.current_user_access_status() AS access
                LIMIT 1
            ),
            FALSE
       );
$$;

GRANT EXECUTE ON FUNCTION public.has_active_account() TO authenticated;
REVOKE ALL ON FUNCTION public.has_active_account() FROM PUBLIC, anon;

NOTIFY pgrst, 'reload schema';
