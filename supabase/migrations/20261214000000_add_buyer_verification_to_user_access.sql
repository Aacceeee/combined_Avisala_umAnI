BEGIN;

DROP FUNCTION IF EXISTS public.admin_list_user_access();

CREATE FUNCTION public.admin_list_user_access()
RETURNS TABLE(
    user_id uuid,
    email text,
    username text,
    full_name text,
    is_active boolean,
    role_keys text[],
    verification_status text
)
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF auth.uid() IS NULL OR NOT public.has_permission('admin.users.read') THEN
        RAISE EXCEPTION 'Unauthorized: Admin access required.'
            USING ERRCODE = '42501';
    END IF;

    RETURN QUERY
    SELECT
        profile.id,
        account.email::text,
        profile.username,
        profile.full_name,
        profile.is_active,
        COALESCE(
            array_agg(user_role.role_key ORDER BY user_role.role_key)
                FILTER (WHERE user_role.role_key IS NOT NULL),
            ARRAY[]::text[]
        ),
        CASE
            WHEN EXISTS (
                SELECT 1
                FROM public.user_roles AS buyer_role
                WHERE buyer_role.user_id = profile.id
                    AND buyer_role.role_key = 'buyer'
            ) THEN (
                SELECT buyer.verification_status::text
                FROM public.buyer_profiles AS buyer
                WHERE buyer.user_id = profile.id
                LIMIT 1
            )
            ELSE NULL::text
        END
    FROM public.profiles AS profile
    JOIN auth.users AS account ON account.id = profile.id
    LEFT JOIN public.user_roles AS user_role ON user_role.user_id = profile.id
    GROUP BY
        profile.id,
        account.email,
        profile.username,
        profile.full_name,
        profile.is_active,
        profile.created_at
    ORDER BY profile.created_at DESC;
END;
$$;

GRANT EXECUTE ON FUNCTION public.admin_list_user_access() TO authenticated;
REVOKE ALL ON FUNCTION public.admin_list_user_access() FROM PUBLIC, anon;

NOTIFY pgrst, 'reload schema';

COMMIT;
