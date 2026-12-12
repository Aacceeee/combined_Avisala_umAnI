-- Retired manual login-lockout SQL.
-- Use supabase/migrations/20261230000000_secure_client_scoped_login_lockout.sql
-- and deploy supabase/functions/login-lockout/index.ts with the Supabase CLI.
-- Do not paste this retired file into a Dashboard SQL Editor.
DO $$
BEGIN
    RAISE EXCEPTION
        'This manual SQL file is retired. Apply the client-scoped lockout migration and deploy the login-lockout Edge Function.';
END;
$$;
