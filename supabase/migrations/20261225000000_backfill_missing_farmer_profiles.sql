DO $$
BEGIN
    IF to_regclass('public.profiles') IS NULL
       OR to_regclass('public.farmer_profiles') IS NULL
       OR to_regclass('auth.users') IS NULL THEN
        RAISE EXCEPTION
            'The public profile schema must exist before repairing farmer profiles.';
    END IF;
END
$$;

INSERT INTO public.farmer_profiles (
    user_id,
    phone_number,
    location
)
SELECT
    profile.id,
    NULLIF(btrim(account.raw_user_meta_data ->> 'phone_number'), ''),
    NULLIF(btrim(account.raw_user_meta_data ->> 'location'), '')
FROM public.profiles AS profile
JOIN auth.users AS account ON account.id = profile.id
WHERE profile.role::text = 'farmer'
  AND NOT EXISTS (
      SELECT 1
      FROM public.farmer_profiles AS farmer
      WHERE farmer.user_id = profile.id
  )
ON CONFLICT DO NOTHING;
