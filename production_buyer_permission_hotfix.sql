-- Buyer login compatibility for a database with G1/G5 applied before S4/S5.
-- Run only against project ref qkxndanevpgpednluixv.
BEGIN;

DO $$
BEGIN
    IF to_regclass('public.permissions') IS NULL
       OR to_regclass('public.role_permissions') IS NULL
       OR to_regclass('public.user_roles') IS NULL
       OR to_regprocedure('public.has_active_account()') IS NULL
       OR to_regprocedure('public.has_recent_password_authentication(integer)') IS NULL
       OR to_regprocedure('public.has_permission(text)') IS NULL THEN
        RAISE EXCEPTION
            'Apply G1, G5, and G3 before the Buyer permission compatibility patch.';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM public.role_permissions rp
        JOIN public.permissions p
          ON p.permission_key = rp.permission_key
        WHERE rp.role_key = 'buyer'
          AND p.permission_key = 'buyer.profile.read_own'
    ) THEN
        RAISE EXCEPTION
            'The existing Buyer profile-read permission is missing; no change was made.';
    END IF;
END
$$;

CREATE OR REPLACE FUNCTION public.has_permission(target_permission_key text)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    WITH requested_permission AS (
        SELECT CASE
            WHEN target_permission_key = 'buyer.offer:create_own'
                THEN 'buyer.offer.submit_own'
            WHEN strpos(target_permission_key, ':') > 0
                THEN left(
                    target_permission_key,
                    strpos(target_permission_key, ':') - 1
                )
                || '.'
                || substr(
                    target_permission_key,
                    strpos(target_permission_key, ':') + 1
                )
            ELSE target_permission_key
        END AS permission_key
    )
    SELECT auth.uid() IS NOT NULL
       AND target_permission_key IS NOT NULL
       AND public.has_active_account()
       AND EXISTS (
            SELECT 1
            FROM public.user_roles ur
            JOIN public.role_permissions rp ON rp.role_key = ur.role_key
            JOIN public.permissions p ON p.permission_key = rp.permission_key
            CROSS JOIN requested_permission requested
            WHERE ur.user_id = auth.uid()
              AND p.permission_key = requested.permission_key
       )
       AND (
            (SELECT permission_key FROM requested_permission) NOT IN (
                'admin.buyer_verification.review',
                'admin.buyer_accounts.activate',
                'admin.buyer_offers.review',
                'admin.buyer_records.update',
                'admin.users.create',
                'admin.users.set_active',
                'admin.users.reset_password',
                'admin.roles.assign',
                'admin.roles.revoke'
            )
            OR public.has_recent_password_authentication()
       );
$$;

REVOKE ALL ON FUNCTION public.has_permission(text) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.has_permission(text) TO authenticated;

COMMIT;
