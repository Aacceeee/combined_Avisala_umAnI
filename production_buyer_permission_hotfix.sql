-- Retired manual hotfix. Use supabase/migrations/20261215000000_implement_s4_s5_resource_crud.sql
-- after verifying the intended project with the Supabase CLI. Do not paste this
-- retired file into a Dashboard SQL Editor.
DO $$
BEGIN
    RAISE EXCEPTION
        'This manual SQL file is retired. Apply the committed Supabase migration to the explicitly selected project.';
END;
$$;
