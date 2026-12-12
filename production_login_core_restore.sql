-- Retired manual restoration script. Apply the ordered files in
-- supabase/migrations/ to an explicitly selected project instead.
-- Do not paste this retired file into a Dashboard SQL Editor.
DO $$
BEGIN
    RAISE EXCEPTION
        'This manual SQL file is retired. Apply committed Supabase migrations to the explicitly selected project.';
END;
$$;
