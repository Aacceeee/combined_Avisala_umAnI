DO $$
BEGIN
    IF to_regclass('public.roles') IS NULL
       OR to_regclass('public.permissions') IS NULL
       OR to_regclass('public.user_roles') IS NULL
       OR to_regclass('public.role_permissions') IS NULL
       OR to_regclass('public.audit_logs') IS NULL
       OR to_regprocedure('public.has_role(text)') IS NULL
       OR to_regprocedure('public.has_permission(text)') IS NULL
       OR to_regprocedure('public.has_active_account()') IS NULL
       OR to_regprocedure('public.current_user_access_status()') IS NULL THEN
        RAISE EXCEPTION
            'Apply the complete G1-G4 RBAC migration before this migration.';
    END IF;
END
$$;

INSERT INTO public.permissions (permission_key, description)
VALUES
    ('account.profile.read_own', 'Read the authenticated account profile.'),
    ('farmer.comparison.delete_own', 'Delete a comparison owned by the authenticated farmer.'),
    ('admin.user_profiles.read', 'Read account profiles for administration.'),
    ('admin.farmer_records.read', 'Read farmer records for administration.'),
    ('admin.comparisons.read', 'Read comparison records and results for administration.'),
    ('admin.users.read', 'Read account access records for administration.'),
    ('admin.users.create', 'Invite an account and assign its initial role.'),
    ('admin.users.set_active', 'Deactivate or reactivate an account.'),
    ('admin.users.reset_password', 'Send an account password-reset email.'),
    ('admin.roles.assign', 'Assign an account role.'),
    ('admin.roles.revoke', 'Revoke an account role.')
ON CONFLICT (permission_key) DO UPDATE
SET description = EXCLUDED.description;

INSERT INTO public.role_permissions (role_key, permission_key)
VALUES
    ('farmer', 'account.profile.read_own'),
    ('farmer', 'farmer.comparison.delete_own'),
    ('buyer', 'account.profile.read_own'),
    ('admin', 'account.profile.read_own'),
    ('admin', 'admin.user_profiles.read'),
    ('admin', 'admin.farmer_records.read'),
    ('admin', 'admin.comparisons.read'),
    ('admin', 'admin.users.read'),
    ('admin', 'admin.users.create'),
    ('admin', 'admin.users.set_active'),
    ('admin', 'admin.users.reset_password'),
    ('admin', 'admin.roles.assign'),
    ('admin', 'admin.roles.revoke'),
    ('auditor', 'account.profile.read_own')
ON CONFLICT DO NOTHING;

CREATE OR REPLACE FUNCTION public.has_recent_password_authentication(
    max_age_seconds integer DEFAULT 300
)
RETURNS boolean
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    authentication_method jsonb;
    methods jsonb;
    timestamp_text text;
    authenticated_at numeric;
    current_epoch numeric := extract(epoch FROM statement_timestamp());
BEGIN
    IF auth.uid() IS NULL OR max_age_seconds < 1 OR max_age_seconds > 900 THEN
        RETURN FALSE;
    END IF;

    methods := auth.jwt() -> 'amr';
    IF jsonb_typeof(methods) IS DISTINCT FROM 'array' THEN
        RETURN FALSE;
    END IF;

    FOR authentication_method IN
        SELECT entry.value
        FROM jsonb_array_elements(methods) AS entry(value)
    LOOP
        IF lower(COALESCE(authentication_method ->> 'method', '')) <> 'password' THEN
            CONTINUE;
        END IF;

        timestamp_text := authentication_method ->> 'timestamp';
        IF timestamp_text IS NULL
           OR timestamp_text !~ '^[0-9]+([.][0-9]+)?$' THEN
            CONTINUE;
        END IF;

        authenticated_at := timestamp_text::numeric;
        IF authenticated_at >= current_epoch - max_age_seconds
           AND authenticated_at <= current_epoch + 30 THEN
            RETURN TRUE;
        END IF;
    END LOOP;

    RETURN FALSE;
END;
$$;

CREATE OR REPLACE FUNCTION public.has_permission(target_permission_key text)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    SELECT auth.uid() IS NOT NULL
       AND target_permission_key IS NOT NULL
       AND public.has_active_account()
       AND EXISTS (
            SELECT 1
            FROM public.user_roles ur
            JOIN public.role_permissions rp ON rp.role_key = ur.role_key
            JOIN public.permissions p ON p.permission_key = rp.permission_key
            WHERE ur.user_id = auth.uid()
              AND p.permission_key = target_permission_key
       )
       AND (
            target_permission_key NOT IN (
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

REVOKE ALL ON FUNCTION public.has_recent_password_authentication(integer)
    FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION public.enforce_rbac_mutation()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    before_row jsonb;
    after_row jsonb;
    allowed boolean := FALSE;
BEGIN
    IF auth.uid() IS NULL THEN
        IF TG_OP = 'DELETE' THEN
            RETURN OLD;
        END IF;
        RETURN NEW;
    END IF;

    IF NOT public.has_active_account() OR public.has_role('auditor') THEN
        RAISE EXCEPTION 'This account is not permitted to modify this record.'
            USING ERRCODE = '42501';
    END IF;

    IF TG_OP IN ('UPDATE', 'DELETE') THEN
        before_row := to_jsonb(OLD);
    END IF;
    IF TG_OP IN ('INSERT', 'UPDATE') THEN
        after_row := to_jsonb(NEW);
    END IF;

    CASE TG_TABLE_NAME
        WHEN 'profiles' THEN
            allowed := TG_OP = 'UPDATE'
                AND (
                    (
                        before_row ->> 'is_active'
                            IS DISTINCT FROM after_row ->> 'is_active'
                        AND public.has_permission('admin.users.set_active')
                    )
                    OR (
                        before_row ->> 'role'
                            IS DISTINCT FROM after_row ->> 'role'
                        AND before_row ->> 'id' <> auth.uid()::text
                        AND after_row ->> 'role' IN ('farmer', 'buyer')
                        AND (
                            public.has_permission('admin.users.create')
                            OR public.has_permission('admin.roles.assign')
                        )
                    )
                );
        WHEN 'farmer_profiles' THEN
            IF TG_OP = 'INSERT' THEN
                allowed := after_row ->> 'user_id' = auth.uid()::text
                    AND public.has_permission('farmer.profile.create_own');
            ELSIF TG_OP = 'UPDATE' THEN
                allowed := before_row ->> 'user_id' = auth.uid()::text
                    AND after_row ->> 'user_id' = auth.uid()::text
                    AND public.has_permission('farmer.profile.update_own');
            ELSIF TG_OP = 'DELETE' THEN
                allowed := before_row ->> 'user_id' <> auth.uid()::text
                    AND (
                        public.has_permission('admin.users.create')
                        OR public.has_permission('admin.roles.assign')
                    );
            END IF;
        WHEN 'buyer_profiles' THEN
            IF TG_OP = 'INSERT' THEN
                allowed := after_row ->> 'user_id' = auth.uid()::text
                    AND public.has_permission('buyer.profile.create_own');
            ELSIF TG_OP = 'DELETE' THEN
                allowed := before_row ->> 'user_id' <> auth.uid()::text
                    AND (
                        public.has_permission('admin.users.create')
                        OR public.has_permission('admin.roles.assign')
                    );
            ELSIF TG_OP = 'UPDATE' THEN
                IF before_row ->> 'is_active' IS DISTINCT FROM after_row ->> 'is_active' THEN
                    allowed := public.has_permission('admin.buyer_accounts.activate');
                ELSIF before_row ->> 'verification_status'
                    IS DISTINCT FROM after_row ->> 'verification_status' THEN
                    allowed := public.has_permission('admin.buyer_verification.review');
                ELSIF before_row ->> 'user_id' = auth.uid()::text
                    AND after_row ->> 'user_id' = auth.uid()::text THEN
                    allowed := public.has_permission('buyer.profile.update_own');
                ELSE
                    allowed := public.has_permission('admin.buyer_records.update');
                END IF;
            END IF;
        WHEN 'buyer_offers' THEN
            IF TG_OP = 'INSERT' THEN
                allowed := public.has_permission('buyer.offer.submit_own')
                    AND EXISTS (
                        SELECT 1
                        FROM public.buyer_profiles bp
                        WHERE bp.id::text = after_row ->> 'buyer_id'
                          AND bp.user_id = auth.uid()
                    );
            ELSIF TG_OP = 'UPDATE' THEN
                IF after_row ->> 'verification_status' = 'Pending Admin Verification'
                    AND EXISTS (
                        SELECT 1
                        FROM public.buyer_profiles bp
                        WHERE bp.id::text = after_row ->> 'buyer_id'
                          AND bp.user_id = auth.uid()
                    ) THEN
                    allowed := public.has_permission('buyer.offer.update_own')
                        OR public.has_permission('buyer.offer.submit_own');
                ELSIF before_row ->> 'verification_status'
                    IS DISTINCT FROM after_row ->> 'verification_status'
                    OR before_row ->> 'status_note'
                    IS DISTINCT FROM after_row ->> 'status_note' THEN
                    allowed := public.has_permission('admin.buyer_offers.review');
                ELSE
                    allowed := public.has_permission('buyer.offer.update_own')
                        AND EXISTS (
                            SELECT 1
                            FROM public.buyer_profiles bp
                            WHERE bp.id::text = after_row ->> 'buyer_id'
                              AND bp.user_id = auth.uid()
                        );
                END IF;
            END IF;
        WHEN 'comparisons' THEN
            IF TG_OP = 'INSERT' THEN
                allowed := after_row ->> 'farmer_id' = auth.uid()::text
                    AND public.has_permission('farmer.comparison.create_own');
            ELSIF TG_OP = 'DELETE' THEN
                allowed := before_row ->> 'farmer_id' = auth.uid()::text
                    AND public.has_permission('farmer.comparison.delete_own');
            END IF;
        WHEN 'comparison_results' THEN
            allowed := TG_OP = 'INSERT'
                AND public.has_permission('farmer.comparison.create_own')
                AND EXISTS (
                    SELECT 1
                    FROM public.comparisons c
                    WHERE c.id::text = after_row ->> 'comparison_id'
                      AND c.farmer_id::text = auth.uid()::text
                );
        ELSE
            allowed := FALSE;
    END CASE;

    IF NOT allowed THEN
        RAISE EXCEPTION 'This operation is not permitted for the current role.'
            USING ERRCODE = '42501';
    END IF;

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

DROP POLICY IF EXISTS rbac_farmer_profile_read ON public.farmer_profiles;
CREATE POLICY rbac_farmer_profile_read
    ON public.farmer_profiles
    AS RESTRICTIVE
    FOR SELECT
    TO authenticated
    USING (
        (public.has_permission('farmer.profile.read_own') AND user_id = auth.uid())
        OR public.has_permission('admin.farmer_records.read')
    );

DROP POLICY IF EXISTS rbac_buyer_profile_read ON public.buyer_profiles;
CREATE POLICY rbac_buyer_profile_read
    ON public.buyer_profiles
    AS RESTRICTIVE
    FOR SELECT
    TO authenticated
    USING (
        (
            public.has_permission('buyer.profile.read_own')
            AND user_id = auth.uid()
        )
        OR (
            public.has_permission('marketplace.buyer.read')
            AND verification_status = 'Verified'
            AND is_active IS TRUE
        )
        OR public.has_permission('admin.buyer_records.read')
    );

DROP POLICY IF EXISTS rbac_buyer_offer_read ON public.buyer_offers;
CREATE POLICY rbac_buyer_offer_read
    ON public.buyer_offers
    AS RESTRICTIVE
    FOR SELECT
    TO authenticated
    USING (
        (
            public.has_permission('buyer.offer.read_own')
            AND EXISTS (
                SELECT 1
                FROM public.buyer_profiles bp
                WHERE bp.id = buyer_offers.buyer_id
                  AND bp.user_id = auth.uid()
            )
        )
        OR (
            public.has_permission('marketplace.offer.read')
            AND verification_status = 'Verified'
            AND is_current IS TRUE
            AND EXISTS (
                SELECT 1
                FROM public.buyer_profiles bp
                WHERE bp.id = buyer_offers.buyer_id
                  AND bp.verification_status = 'Verified'
                  AND bp.is_active IS TRUE
            )
        )
        OR public.has_permission('admin.buyer_offers.read')
    );

DROP POLICY IF EXISTS rbac_comparison_result_read_permission
    ON public.comparison_results;
CREATE POLICY rbac_comparison_result_read_permission
    ON public.comparison_results
    AS RESTRICTIVE
    FOR SELECT
    TO authenticated
    USING (
        (
            public.has_permission('farmer.comparison.read_own')
            AND EXISTS (
                SELECT 1
                FROM public.comparisons c
                WHERE c.id = comparison_results.comparison_id
                  AND c.farmer_id = auth.uid()
            )
        )
        OR public.has_permission('admin.comparisons.read')
    );

DROP POLICY IF EXISTS rbac_profiles_read ON public.profiles;
CREATE POLICY rbac_profiles_read
    ON public.profiles
    AS RESTRICTIVE
    FOR SELECT
    TO authenticated
    USING (
        (id = auth.uid() AND public.has_permission('account.profile.read_own'))
        OR public.has_permission('admin.user_profiles.read')
    );

DROP POLICY IF EXISTS rbac_admin_profiles_access ON public.profiles;
CREATE POLICY rbac_admin_profiles_access
    ON public.profiles
    AS PERMISSIVE
    FOR SELECT
    TO authenticated
    USING (public.has_permission('admin.user_profiles.read'));

DROP POLICY IF EXISTS rbac_admin_farmer_profiles_access ON public.farmer_profiles;
CREATE POLICY rbac_admin_farmer_profiles_access
    ON public.farmer_profiles
    AS PERMISSIVE
    FOR SELECT
    TO authenticated
    USING (public.has_permission('admin.farmer_records.read'));

DROP POLICY IF EXISTS rbac_admin_buyer_profiles_access ON public.buyer_profiles;
CREATE POLICY rbac_admin_buyer_profiles_access
    ON public.buyer_profiles
    AS PERMISSIVE
    FOR SELECT
    TO authenticated
    USING (public.has_permission('admin.buyer_records.read'));

DROP POLICY IF EXISTS rbac_admin_buyer_offers_access ON public.buyer_offers;
CREATE POLICY rbac_admin_buyer_offers_access
    ON public.buyer_offers
    AS PERMISSIVE
    FOR SELECT
    TO authenticated
    USING (public.has_permission('admin.buyer_offers.read'));

DROP POLICY IF EXISTS rbac_admin_comparison_results_access
    ON public.comparison_results;
CREATE POLICY rbac_admin_comparison_results_access
    ON public.comparison_results
    AS PERMISSIVE
    FOR SELECT
    TO authenticated
    USING (public.has_permission('admin.comparisons.read'));

DROP POLICY IF EXISTS rbac_comparison_delete_own ON public.comparisons;
CREATE POLICY rbac_comparison_delete_own
    ON public.comparisons
    AS RESTRICTIVE
    FOR DELETE
    TO authenticated
    USING (
        farmer_id = auth.uid()
        AND public.has_permission('farmer.comparison.delete_own')
    );

DROP POLICY IF EXISTS rbac_comparison_read_permission ON public.comparisons;
CREATE POLICY rbac_comparison_read_permission
    ON public.comparisons
    AS RESTRICTIVE
    FOR SELECT
    TO authenticated
    USING (
        (
            farmer_id = auth.uid()
            AND public.has_permission('farmer.comparison.read_own')
        )
        OR public.has_permission('admin.comparisons.read')
    );

DROP POLICY IF EXISTS rbac_admin_comparisons_access ON public.comparisons;
CREATE POLICY rbac_admin_comparisons_access
    ON public.comparisons
    AS PERMISSIVE
    FOR SELECT
    TO authenticated
    USING (public.has_permission('admin.comparisons.read'));

CREATE OR REPLACE FUNCTION public.admin_list_buyers()
RETURNS TABLE(
    buyer_profile_id uuid,
    user_id uuid,
    business_name text,
    business_type text,
    address text,
    contact_number text,
    verification_status text,
    rejection_reason text,
    is_active boolean,
    email text,
    offer_id uuid,
    offer_status text,
    buying_price_per_kg numeric,
    max_accepted_quantity_kg numeric,
    payment_method text,
    requirements text,
    submitted_at timestamp with time zone,
    status_note text
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF auth.uid() IS NULL
       OR NOT public.has_permission('admin.buyer_records.read')
       OR NOT public.has_permission('admin.buyer_offers.read') THEN
        RAISE EXCEPTION 'Unauthorized: Admin access required.'
            USING ERRCODE = '42501';
    END IF;

    RETURN QUERY
    SELECT
        bp.id,
        bp.user_id,
        bp.business_name,
        bp.business_type,
        bp.address,
        bp.contact_number,
        bp.verification_status,
        bp.rejection_reason,
        bp.is_active,
        u.email::text,
        bo.id,
        bo.verification_status,
        bo.buying_price_per_kg,
        bo.max_accepted_quantity_kg,
        bo.payment_method,
        bo.requirements,
        bo.submitted_at,
        bo.status_note
    FROM public.buyer_profiles AS bp
    JOIN auth.users AS u ON u.id = bp.user_id
    LEFT JOIN public.buyer_offers AS bo
        ON bo.buyer_id = bp.id
       AND bo.is_current = TRUE
    ORDER BY bp.created_at DESC;
END;
$$;

CREATE OR REPLACE FUNCTION public.admin_review_buyer(
    target_buyer_id uuid,
    new_status text,
    reason text DEFAULT NULL::text
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF auth.uid() IS NULL
       OR NOT public.has_permission('admin.buyer_verification.review') THEN
        RAISE EXCEPTION 'Unauthorized: Admin access required.'
            USING ERRCODE = '42501';
    END IF;
    IF new_status NOT IN ('Verified', 'Rejected') THEN
        RAISE EXCEPTION 'Invalid buyer verification status.';
    END IF;
    IF new_status = 'Rejected'
       AND NULLIF(BTRIM(reason), '') IS NULL THEN
        RAISE EXCEPTION 'A rejection reason is required.';
    END IF;

    UPDATE public.buyer_profiles
    SET verification_status = new_status,
        rejection_reason = CASE
            WHEN new_status = 'Rejected' THEN BTRIM(reason)
            ELSE NULL
        END,
        updated_at = NOW()
    WHERE id = target_buyer_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Buyer profile not found.';
    END IF;
END;
$$;

CREATE OR REPLACE FUNCTION public.admin_set_buyer_active(
    target_buyer_id uuid,
    new_is_active boolean
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF auth.uid() IS NULL
       OR NOT public.has_permission('admin.buyer_accounts.activate') THEN
        RAISE EXCEPTION 'Unauthorized: Admin access required.'
            USING ERRCODE = '42501';
    END IF;
    IF new_is_active IS NULL THEN
        RAISE EXCEPTION 'A valid account status is required.';
    END IF;

    UPDATE public.buyer_profiles
    SET is_active = new_is_active,
        updated_at = NOW()
    WHERE id = target_buyer_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Buyer profile not found.';
    END IF;
END;
$$;

CREATE OR REPLACE FUNCTION public.admin_review_offer(
    target_offer_id uuid,
    new_status text,
    note text DEFAULT NULL::text
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF auth.uid() IS NULL
       OR NOT public.has_permission('admin.buyer_offers.review') THEN
        RAISE EXCEPTION 'Unauthorized: Admin access required.'
            USING ERRCODE = '42501';
    END IF;
    IF new_status NOT IN ('Verified', 'Needs Confirmation') THEN
        RAISE EXCEPTION 'Invalid offer verification status.';
    END IF;

    UPDATE public.buyer_offers
    SET verification_status = new_status,
        status_note = NULLIF(BTRIM(note), ''),
        reviewed_at = NOW(),
        reviewed_by = auth.uid(),
        updated_at = NOW()
    WHERE id = target_offer_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Buyer offer not found.';
    END IF;
END;
$$;

CREATE OR REPLACE FUNCTION public.submit_buyer_offer(
    new_price numeric,
    new_max_quantity numeric,
    new_payment_method text,
    new_requirements text DEFAULT NULL::text
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    target_buyer_id uuid;
    next_version integer;
    new_offer_id uuid;
BEGIN
    IF auth.uid() IS NULL THEN
        RAISE EXCEPTION 'Authentication required.'
            USING ERRCODE = '42501';
    END IF;
    IF NOT public.has_permission('buyer.offer.submit_own') THEN
        RAISE EXCEPTION 'This operation is not permitted for the current role.'
            USING ERRCODE = '42501';
    END IF;
    IF new_price IS NULL OR new_price <= 0 THEN
        RAISE EXCEPTION 'Buying price must be greater than zero.';
    END IF;
    IF new_max_quantity IS NULL OR new_max_quantity <= 0 THEN
        RAISE EXCEPTION 'Maximum accepted quantity must be greater than zero.';
    END IF;
    IF NULLIF(BTRIM(new_payment_method), '') IS NULL THEN
        RAISE EXCEPTION 'Payment method is required.';
    END IF;

    SELECT bp.id
    INTO target_buyer_id
    FROM public.buyer_profiles bp
    JOIN public.profiles p ON p.id = bp.user_id
    WHERE bp.user_id = auth.uid()
      AND p.role = 'buyer'
      AND bp.verification_status = 'Verified'
      AND bp.is_active = TRUE
    FOR UPDATE OF bp;

    IF target_buyer_id IS NULL THEN
        RAISE EXCEPTION
            'Only verified and active buyers can submit offers.';
    END IF;

    UPDATE public.buyer_offers
    SET is_current = FALSE,
        updated_at = NOW()
    WHERE buyer_id = target_buyer_id
      AND is_current = TRUE;

    SELECT COALESCE(MAX(version_number), 0) + 1
    INTO next_version
    FROM public.buyer_offers
    WHERE buyer_id = target_buyer_id;

    INSERT INTO public.buyer_offers (
        buyer_id,
        version_number,
        buying_price_per_kg,
        max_accepted_quantity_kg,
        payment_method,
        requirements,
        verification_status,
        is_current
    )
    VALUES (
        target_buyer_id,
        next_version,
        new_price,
        new_max_quantity,
        BTRIM(new_payment_method),
        NULLIF(BTRIM(new_requirements), ''),
        'Pending Admin Verification',
        TRUE
    )
    RETURNING id INTO new_offer_id;

    RETURN new_offer_id;
END;
$$;

CREATE OR REPLACE FUNCTION public.admin_list_user_access()
RETURNS TABLE(
    user_id uuid,
    email text,
    username text,
    full_name text,
    is_active boolean,
    role_keys text[]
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
    SELECT p.id,
        u.email::text,
        p.username,
        p.full_name,
        p.is_active,
        COALESCE(
            array_agg(ur.role_key ORDER BY ur.role_key)
                FILTER (WHERE ur.role_key IS NOT NULL),
            ARRAY[]::text[]
        )
    FROM public.profiles p
    JOIN auth.users u ON u.id = p.id
    LEFT JOIN public.user_roles ur ON ur.user_id = p.id
    GROUP BY p.id, u.email, p.username, p.full_name, p.is_active
    ORDER BY p.created_at DESC;
END;
$$;

CREATE OR REPLACE FUNCTION public.admin_set_initial_user_role(
    target_user_id uuid,
    target_role_key text
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF auth.uid() IS NULL OR NOT public.has_permission('admin.users.create') THEN
        RAISE EXCEPTION 'Unauthorized: Admin access required.'
            USING ERRCODE = '42501';
    END IF;
    IF target_user_id IS NULL OR target_user_id = auth.uid() THEN
        RAISE EXCEPTION 'An administrator cannot create or escalate their own account.'
            USING ERRCODE = '42501';
    END IF;
    IF target_role_key NOT IN ('farmer', 'buyer', 'admin', 'auditor')
       OR NOT EXISTS (
            SELECT 1 FROM public.roles r WHERE r.role_key = target_role_key
       ) THEN
        RAISE EXCEPTION 'Unsupported account role.'
            USING ERRCODE = '22023';
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM public.profiles p WHERE p.id = target_user_id
    ) THEN
        RAISE EXCEPTION 'The invited account profile was not created.'
            USING ERRCODE = 'P0002';
    END IF;

    IF target_role_key <> 'farmer' THEN
        DELETE FROM public.farmer_profiles WHERE user_id = target_user_id;
    END IF;
    IF target_role_key <> 'buyer' THEN
        DELETE FROM public.buyer_profiles WHERE user_id = target_user_id;
    END IF;

    IF target_role_key IN ('farmer', 'buyer') THEN
        UPDATE public.profiles
        SET role = target_role_key
        WHERE id = target_user_id
          AND role::text IS DISTINCT FROM target_role_key;
    END IF;

    DELETE FROM public.user_roles WHERE user_id = target_user_id;
    INSERT INTO public.user_roles (
        user_id,
        role_key,
        assignment_source,
        assigned_by
    )
    VALUES (target_user_id, target_role_key, 'manual', auth.uid());
END;
$$;

CREATE OR REPLACE FUNCTION public.admin_set_user_active(
    target_user_id uuid,
    new_is_active boolean
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    target_is_admin boolean;
    target_is_active boolean;
    active_admin_count integer;
BEGIN
    IF auth.uid() IS NULL
       OR NOT public.has_permission('admin.users.set_active') THEN
        RAISE EXCEPTION 'Unauthorized: Admin access required.'
            USING ERRCODE = '42501';
    END IF;
    IF target_user_id IS NULL OR new_is_active IS NULL THEN
        RAISE EXCEPTION 'A valid user and account status are required.'
            USING ERRCODE = '22023';
    END IF;

    PERFORM 1 FROM public.roles WHERE role_key = 'admin' FOR UPDATE;

    SELECT p.is_active,
        EXISTS (
            SELECT 1 FROM public.user_roles ur
            WHERE ur.user_id = p.id AND ur.role_key = 'admin'
        )
    INTO target_is_active, target_is_admin
    FROM public.profiles p
    WHERE p.id = target_user_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'User profile not found.'
            USING ERRCODE = 'P0002';
    END IF;

    IF target_is_admin AND target_is_active AND NOT new_is_active THEN
        SELECT count(DISTINCT ur.user_id)
        INTO active_admin_count
        FROM public.user_roles ur
        JOIN public.profiles p ON p.id = ur.user_id
        WHERE ur.role_key = 'admin'
          AND p.is_active IS TRUE
          AND NOT EXISTS (
              SELECT 1
              FROM public.buyer_profiles bp
              WHERE bp.user_id = p.id
                AND bp.is_active IS NOT TRUE
          );
        IF active_admin_count <= 1 THEN
            RAISE EXCEPTION 'The last active Admin cannot be deactivated.'
                USING ERRCODE = '42501';
        END IF;
    END IF;

    UPDATE public.buyer_profiles
    SET is_active = new_is_active,
        updated_at = now()
    WHERE user_id = target_user_id;

    UPDATE public.profiles
    SET is_active = new_is_active
    WHERE id = target_user_id;
END;
$$;

CREATE OR REPLACE FUNCTION public.admin_assign_user_role(
    target_user_id uuid,
    target_role_key text
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    target_is_active boolean;
    target_had_admin boolean;
    active_admin_count integer;
BEGIN
    IF auth.uid() IS NULL OR NOT public.has_permission('admin.roles.assign') THEN
        RAISE EXCEPTION 'Unauthorized: Admin access required.'
            USING ERRCODE = '42501';
    END IF;
    IF target_user_id IS NULL OR target_user_id = auth.uid() THEN
        RAISE EXCEPTION 'Administrators cannot assign roles to their own account.'
            USING ERRCODE = '42501';
    END IF;
    IF target_role_key NOT IN ('farmer', 'buyer', 'admin', 'auditor')
       OR NOT EXISTS (
            SELECT 1 FROM public.roles r WHERE r.role_key = target_role_key
       ) THEN
        RAISE EXCEPTION 'Unsupported account role.'
            USING ERRCODE = '22023';
    END IF;

    PERFORM 1 FROM public.roles WHERE role_key = 'admin' FOR UPDATE;

    SELECT p.is_active,
        EXISTS (
            SELECT 1 FROM public.user_roles ur
            WHERE ur.user_id = p.id AND ur.role_key = 'admin'
        )
    INTO target_is_active, target_had_admin
    FROM public.profiles p
    WHERE p.id = target_user_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'User profile not found.'
            USING ERRCODE = 'P0002';
    END IF;

    IF target_had_admin AND target_is_active AND target_role_key <> 'admin' THEN
        SELECT count(DISTINCT ur.user_id)
        INTO active_admin_count
        FROM public.user_roles ur
        JOIN public.profiles p ON p.id = ur.user_id
        WHERE ur.role_key = 'admin'
          AND p.is_active IS TRUE
          AND NOT EXISTS (
              SELECT 1 FROM public.buyer_profiles bp
              WHERE bp.user_id = p.id AND bp.is_active IS NOT TRUE
          );
        IF active_admin_count <= 1 THEN
            RAISE EXCEPTION 'The last active Admin cannot be demoted.'
                USING ERRCODE = '42501';
        END IF;
    END IF;

    IF target_role_key = 'farmer' THEN
        IF NOT EXISTS (
            SELECT 1 FROM public.farmer_profiles fp
            WHERE fp.user_id = target_user_id
        ) THEN
            RAISE EXCEPTION 'A Farmer profile is required before assigning this role.'
                USING ERRCODE = '23514';
        END IF;
        DELETE FROM public.buyer_profiles WHERE user_id = target_user_id;
    ELSIF target_role_key = 'buyer' THEN
        IF NOT EXISTS (
            SELECT 1 FROM public.buyer_profiles bp
            WHERE bp.user_id = target_user_id
        ) THEN
            RAISE EXCEPTION 'A Buyer profile is required before assigning this role.'
                USING ERRCODE = '23514';
        END IF;
        DELETE FROM public.farmer_profiles WHERE user_id = target_user_id;
    ELSE
        DELETE FROM public.farmer_profiles WHERE user_id = target_user_id;
        DELETE FROM public.buyer_profiles WHERE user_id = target_user_id;
    END IF;

    IF target_role_key IN ('farmer', 'buyer') THEN
        UPDATE public.profiles
        SET role = target_role_key
        WHERE id = target_user_id
          AND role::text IS DISTINCT FROM target_role_key;
    END IF;

    DELETE FROM public.user_roles WHERE user_id = target_user_id;
    INSERT INTO public.user_roles (
        user_id,
        role_key,
        assignment_source,
        assigned_by
    )
    VALUES (target_user_id, target_role_key, 'manual', auth.uid());
END;
$$;

CREATE OR REPLACE FUNCTION public.admin_revoke_user_role(
    target_user_id uuid,
    target_role_key text
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    target_is_active boolean;
    active_admin_count integer;
BEGIN
    IF auth.uid() IS NULL OR NOT public.has_permission('admin.roles.revoke') THEN
        RAISE EXCEPTION 'Unauthorized: Admin access required.'
            USING ERRCODE = '42501';
    END IF;
    IF target_user_id IS NULL OR target_user_id = auth.uid() THEN
        RAISE EXCEPTION 'Administrators cannot revoke roles from their own account.'
            USING ERRCODE = '42501';
    END IF;
    IF target_role_key NOT IN ('farmer', 'buyer', 'admin', 'auditor') THEN
        RAISE EXCEPTION 'Unsupported account role.'
            USING ERRCODE = '22023';
    END IF;

    PERFORM 1 FROM public.roles WHERE role_key = 'admin' FOR UPDATE;

    SELECT p.is_active
    INTO target_is_active
    FROM public.profiles p
    WHERE p.id = target_user_id
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'User profile not found.'
            USING ERRCODE = 'P0002';
    END IF;

    IF target_role_key = 'admin' AND target_is_active THEN
        SELECT count(DISTINCT ur.user_id)
        INTO active_admin_count
        FROM public.user_roles ur
        JOIN public.profiles p ON p.id = ur.user_id
        WHERE ur.role_key = 'admin'
          AND p.is_active IS TRUE
          AND NOT EXISTS (
              SELECT 1 FROM public.buyer_profiles bp
              WHERE bp.user_id = p.id AND bp.is_active IS NOT TRUE
          );
        IF active_admin_count <= 1 THEN
            RAISE EXCEPTION 'The last active Admin role cannot be revoked.'
                USING ERRCODE = '42501';
        END IF;
    END IF;

    DELETE FROM public.user_roles
    WHERE user_id = target_user_id AND role_key = target_role_key;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'The account does not have that role.'
            USING ERRCODE = 'P0002';
    END IF;
END;
$$;

REVOKE ALL ON FUNCTION public.admin_list_buyers() FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.admin_review_buyer(uuid, text, text)
    FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.admin_set_buyer_active(uuid, boolean)
    FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.admin_review_offer(uuid, text, text)
    FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.submit_buyer_offer(numeric, numeric, text, text)
    FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.admin_list_user_access() FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.admin_set_initial_user_role(uuid, text)
    FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.admin_set_user_active(uuid, boolean)
    FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.admin_assign_user_role(uuid, text)
    FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.admin_revoke_user_role(uuid, text)
    FROM PUBLIC, anon;

GRANT EXECUTE ON FUNCTION public.admin_list_buyers() TO authenticated;
GRANT EXECUTE ON FUNCTION public.admin_review_buyer(uuid, text, text) TO authenticated;
GRANT EXECUTE ON FUNCTION public.admin_set_buyer_active(uuid, boolean) TO authenticated;
GRANT EXECUTE ON FUNCTION public.admin_review_offer(uuid, text, text) TO authenticated;
GRANT EXECUTE ON FUNCTION public.submit_buyer_offer(numeric, numeric, text, text) TO authenticated;
GRANT EXECUTE ON FUNCTION public.admin_list_user_access() TO authenticated;
GRANT EXECUTE ON FUNCTION public.admin_set_initial_user_role(uuid, text) TO authenticated;
GRANT EXECUTE ON FUNCTION public.admin_set_user_active(uuid, boolean) TO authenticated;
GRANT EXECUTE ON FUNCTION public.admin_assign_user_role(uuid, text) TO authenticated;
GRANT EXECUTE ON FUNCTION public.admin_revoke_user_role(uuid, text) TO authenticated;

CREATE TABLE IF NOT EXISTS public.audit_events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor_user_id uuid REFERENCES auth.users(id) ON DELETE SET NULL,
    actor_identifier text,
    event_type text NOT NULL CHECK (
        event_type IN (
            'authentication',
            'authorization',
            'role_change',
            'data_change',
            'user_management'
        )
    ),
    action text NOT NULL,
    resource text NOT NULL,
    resource_id text,
    outcome text NOT NULL CHECK (outcome IN ('success', 'failure', 'denied')),
    details jsonb NOT NULL DEFAULT '{}'::jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.audit_events ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.audit_events FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION public.redact_audit_json(value jsonb)
RETURNS jsonb
LANGUAGE plpgsql
IMMUTABLE
STRICT
SET search_path = ''
AS $$
DECLARE
    result jsonb;
BEGIN
    IF jsonb_typeof(value) = 'object' THEN
        SELECT COALESCE(jsonb_object_agg(entry.key, public.redact_audit_json(entry.value)), '{}'::jsonb)
        INTO result
        FROM jsonb_each(value) AS entry
        WHERE lower(entry.key) NOT IN (
            'password',
            'password_hash',
            'password_digest',
            'access_token',
            'refresh_token',
            'id_token',
            'token',
            'credential',
            'credentials',
            'secret',
            'api_key',
            'apikey',
            'authorization',
            'otp',
            'recovery_token',
            'confirmation_token',
            'invitation_token',
            'contact_number',
            'phone_number',
            'phone',
            'address',
            'location',
            'latitude',
            'longitude',
            'email',
            'email_address',
            'rejection_reason',
            'status_note',
            'session_id'
        );
        RETURN result;
    ELSIF jsonb_typeof(value) = 'array' THEN
        SELECT COALESCE(
            jsonb_agg(public.redact_audit_json(item.value)),
            '[]'::jsonb
        )
        INTO result
        FROM jsonb_array_elements(value) AS item(value);
        RETURN result;
    END IF;
    RETURN value;
END;
$$;

CREATE OR REPLACE FUNCTION public.mask_audit_identifier(value text)
RETURNS text
LANGUAGE sql
IMMUTABLE
STRICT
SET search_path = ''
AS $$
    SELECT CASE
        WHEN btrim(value) = '' THEN '[invalid identifier]'
        WHEN strpos(lower(value), '@') > 1 THEN
            substr(lower(btrim(value)), 1, 1)
            || '***@'
            || substr(lower(btrim(value)), strpos(lower(btrim(value)), '@') + 1)
        ELSE '[identifier]'
    END;
$$;

CREATE OR REPLACE FUNCTION public.record_audit_event(
    actor_user_id uuid,
    event_type text,
    event_action text,
    resource text,
    resource_id text,
    outcome text,
    actor_identifier text DEFAULT NULL,
    details jsonb DEFAULT '{}'::jsonb
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    INSERT INTO public.audit_events (
        actor_user_id,
        actor_identifier,
        event_type,
        action,
        resource,
        resource_id,
        outcome,
        details
    )
    VALUES (
        actor_user_id,
        NULLIF(actor_identifier, ''),
        event_type,
        event_action,
        resource,
        resource_id,
        outcome,
        public.redact_audit_json(COALESCE(details, '{}'::jsonb))
    );
END;
$$;

CREATE OR REPLACE FUNCTION public.record_permission_denial(
    actor_user_id uuid,
    permission_key text,
    resource text,
    resource_id text DEFAULT NULL
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF actor_user_id IS NULL OR permission_key IS NULL OR resource IS NULL THEN
        RAISE EXCEPTION 'A verified actor and permission are required.'
            USING ERRCODE = '22023';
    END IF;
    PERFORM public.record_audit_event(
        actor_user_id,
        'authorization',
        'permission_denied',
        resource,
        resource_id,
        'denied',
        NULL,
        jsonb_build_object('permission_key', permission_key)
    );
END;
$$;

CREATE OR REPLACE FUNCTION public.record_login_success()
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF auth.uid() IS NULL THEN
        RAISE EXCEPTION 'Authentication required.'
            USING ERRCODE = '42501';
    END IF;
    PERFORM public.record_audit_event(
        auth.uid(),
        'authentication',
        'login',
        'auth.users',
        auth.uid()::text,
        'success'
    );
END;
$$;

CREATE OR REPLACE FUNCTION public.record_login_failure(target_identifier text)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    normalized_identifier text;
BEGIN
    normalized_identifier := lower(btrim(COALESCE(target_identifier, '')));
    IF normalized_identifier = ''
       OR length(normalized_identifier) > 320
       OR normalized_identifier ~ '[[:cntrl:]]' THEN
        normalized_identifier := '[invalid identifier]';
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

CREATE OR REPLACE FUNCTION public.capture_umani_audit_event()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    previous_row jsonb;
    current_row jsonb;
    row_id text;
BEGIN
    IF auth.uid() IS NULL THEN
        IF TG_OP = 'DELETE' THEN
            RETURN OLD;
        END IF;
        RETURN NEW;
    END IF;

    IF TG_OP IN ('UPDATE', 'DELETE') THEN
        previous_row := public.redact_audit_json(to_jsonb(OLD));
    END IF;
    IF TG_OP IN ('INSERT', 'UPDATE') THEN
        current_row := public.redact_audit_json(to_jsonb(NEW));
    END IF;

    row_id := COALESCE(
        current_row ->> 'id',
        previous_row ->> 'id',
        current_row ->> 'user_id',
        previous_row ->> 'user_id'
    );

    INSERT INTO public.audit_events (
        actor_user_id,
        event_type,
        action,
        resource,
        resource_id,
        outcome,
        details
    )
    VALUES (
        auth.uid(),
        CASE WHEN TG_TABLE_NAME = 'user_roles' THEN 'role_change' ELSE 'data_change' END,
        lower(TG_OP),
        TG_TABLE_SCHEMA || '.' || TG_TABLE_NAME,
        row_id,
        'success',
        jsonb_build_object('old', previous_row, 'new', current_row)
    );

    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

DO $$
DECLARE
    table_name text;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'profiles',
        'farmer_profiles',
        'buyer_profiles',
        'buyer_offers',
        'comparisons',
        'comparison_results',
        'user_roles'
    ]
    LOOP
        EXECUTE format(
            'DROP TRIGGER IF EXISTS umani_audit_event_changes ON public.%I',
            table_name
        );
        EXECUTE format(
            'CREATE TRIGGER umani_audit_event_changes '
            'AFTER INSERT OR UPDATE OR DELETE ON public.%I '
            'FOR EACH ROW EXECUTE FUNCTION public.capture_umani_audit_event()',
            table_name
        );
    END LOOP;
END
$$;

CREATE OR REPLACE FUNCTION public.auditor_read_events()
RETURNS SETOF jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF auth.uid() IS NULL OR NOT public.has_permission('audit.logs.read') THEN
        RAISE EXCEPTION 'Insufficient permission to read audit events.'
            USING ERRCODE = '42501';
    END IF;
    RETURN QUERY SELECT to_jsonb(event_row)
    FROM public.audit_events AS event_row
    ORDER BY event_row.created_at DESC;
END;
$$;

GRANT EXECUTE ON FUNCTION public.admin_list_user_access() TO authenticated;
GRANT EXECUTE ON FUNCTION public.auditor_read_events() TO authenticated;
GRANT EXECUTE ON FUNCTION public.record_login_success() TO authenticated;
GRANT EXECUTE ON FUNCTION public.record_login_failure(text) TO anon, authenticated;
GRANT EXECUTE ON FUNCTION public.record_audit_event(
    uuid, text, text, text, text, text, text, jsonb
) TO service_role;
GRANT EXECUTE ON FUNCTION public.record_permission_denial(
    uuid, text, text, text
) TO service_role;
REVOKE ALL ON FUNCTION public.auditor_read_events() FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.record_login_success() FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.record_login_failure(text) FROM PUBLIC;
REVOKE ALL ON FUNCTION public.record_audit_event(
    uuid, text, text, text, text, text, text, jsonb
) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.record_permission_denial(
    uuid, text, text, text
) FROM PUBLIC, anon, authenticated;

NOTIFY pgrst, 'reload schema';
