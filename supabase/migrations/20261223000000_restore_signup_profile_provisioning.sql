DO $$
BEGIN
    IF to_regclass('auth.users') IS NULL
       OR to_regclass('public.profiles') IS NULL
       OR to_regclass('public.buyer_profiles') IS NULL
       OR to_regclass('public.farmer_profiles') IS NULL
       OR to_regprocedure('public.handle_new_user()') IS NULL THEN
        RAISE EXCEPTION
            'Auth and profile schema must exist before restoring signup provisioning.';
    END IF;
END
$$;

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
AFTER INSERT ON auth.users
FOR EACH ROW
EXECUTE FUNCTION public.handle_new_user();

WITH eligible_signups AS (
    SELECT
        account.id,
        btrim(account.raw_user_meta_data ->> 'username') AS username,
        btrim(account.raw_user_meta_data ->> 'full_name') AS full_name,
        account.raw_user_meta_data ->> 'role' AS role,
        account.created_at,
        row_number() OVER (
            PARTITION BY lower(btrim(account.raw_user_meta_data ->> 'username'))
            ORDER BY account.created_at DESC, account.id DESC
        ) AS username_rank
    FROM auth.users AS account
    LEFT JOIN public.profiles AS profile ON profile.id = account.id
    WHERE profile.id IS NULL
      AND account.raw_user_meta_data ->> 'role' IN ('farmer', 'buyer')
      AND NULLIF(btrim(account.raw_user_meta_data ->> 'username'), '') IS NOT NULL
      AND NULLIF(btrim(account.raw_user_meta_data ->> 'full_name'), '') IS NOT NULL
)
INSERT INTO public.profiles (
    id,
    username,
    full_name,
    role
)
SELECT
    signup.id,
    signup.username,
    signup.full_name,
    signup.role
FROM eligible_signups AS signup
WHERE signup.username_rank = 1
  AND NOT EXISTS (
      SELECT 1
      FROM public.profiles AS existing
      WHERE lower(existing.username) = lower(signup.username)
  )
ON CONFLICT DO NOTHING;

INSERT INTO public.buyer_profiles (
    user_id,
    business_name,
    business_type,
    address,
    contact_number
)
SELECT
    account.id,
    NULLIF(btrim(account.raw_user_meta_data ->> 'business_name'), ''),
    NULLIF(btrim(account.raw_user_meta_data ->> 'business_type'), ''),
    NULLIF(btrim(account.raw_user_meta_data ->> 'address'), ''),
    NULL
FROM auth.users AS account
JOIN public.profiles AS profile
    ON profile.id = account.id
   AND profile.role::text = 'buyer'
LEFT JOIN public.buyer_profiles AS buyer
    ON buyer.user_id = account.id
WHERE account.raw_user_meta_data ->> 'role' = 'buyer'
  AND buyer.user_id IS NULL
ON CONFLICT DO NOTHING;

INSERT INTO public.farmer_profiles (
    user_id,
    phone_number,
    location
)
SELECT
    account.id,
    NULLIF(btrim(account.raw_user_meta_data ->> 'phone_number'), ''),
    NULLIF(btrim(account.raw_user_meta_data ->> 'location'), '')
FROM auth.users AS account
JOIN public.profiles AS profile
    ON profile.id = account.id
   AND profile.role::text = 'farmer'
LEFT JOIN public.farmer_profiles AS farmer
    ON farmer.user_id = account.id
WHERE account.raw_user_meta_data ->> 'role' = 'farmer'
  AND farmer.user_id IS NULL
ON CONFLICT DO NOTHING;
