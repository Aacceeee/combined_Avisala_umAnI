DO $$
BEGIN
    IF to_regclass('public.roles') IS NULL
       OR to_regclass('public.permissions') IS NULL
       OR to_regclass('public.user_roles') IS NULL
       OR to_regclass('public.role_permissions') IS NULL
       OR to_regclass('public.audit_events') IS NULL
       OR to_regclass('public.revoked_auth_sessions') IS NULL
       OR to_regprocedure('public.has_role(text)') IS NULL
       OR to_regprocedure('public.has_active_account()') IS NULL
       OR to_regprocedure('public.has_recent_password_authentication(integer)') IS NULL
       OR to_regprocedure('public.record_login_success()') IS NULL
       OR to_regprocedure('public.record_login_failure(text)') IS NULL
       OR to_regprocedure('public.revoke_current_auth_session()') IS NULL THEN
        RAISE EXCEPTION
            'Apply G1, G5, and G3 in order before this migration.';
    END IF;
END
$$;

DO $$
DECLARE
    legacy_permission record;
    separator_position integer;
    canonical_permission text;
BEGIN
    FOR legacy_permission IN
        SELECT permission_key, description
        FROM public.permissions
        WHERE strpos(permission_key, ':') = 0
          AND strpos(permission_key, '.') > 0
    LOOP
        separator_position :=
            length(legacy_permission.permission_key)
            - strpos(reverse(legacy_permission.permission_key), '.');
        canonical_permission :=
            left(legacy_permission.permission_key, separator_position)
            || ':'
            || right(
                legacy_permission.permission_key,
                strpos(reverse(legacy_permission.permission_key), '.') - 1
            );

        INSERT INTO public.permissions (permission_key, description)
        VALUES (canonical_permission, legacy_permission.description)
        ON CONFLICT (permission_key) DO NOTHING;

        INSERT INTO public.role_permissions (role_key, permission_key)
        SELECT role_key, canonical_permission
        FROM public.role_permissions
        WHERE permission_key = legacy_permission.permission_key
        ON CONFLICT DO NOTHING;

        DELETE FROM public.role_permissions
        WHERE permission_key = legacy_permission.permission_key;

        DELETE FROM public.permissions
        WHERE permission_key = legacy_permission.permission_key;
    END LOOP;
END
$$;

INSERT INTO public.permissions (permission_key, description)
VALUES
    (
        'farmer.comparison:update_own',
        'Update a comparison owned by the authenticated farmer.'
    ),
    (
        'buyer.profile:delete_own',
        'Deactivate the authenticated buyer profile without deleting its record.'
    ),
    (
        'buyer.offer:create_own',
        'Create the first offer for the authenticated buyer.'
    ),
    (
        'buyer.offer:update_own',
        'Submit a new version of an offer owned by the authenticated buyer.'
    ),
    (
        'buyer.offer:delete_own',
        'Archive a current offer owned by the authenticated buyer.'
    )
ON CONFLICT (permission_key) DO UPDATE
SET description = EXCLUDED.description;

INSERT INTO public.role_permissions (role_key, permission_key)
VALUES
    ('farmer', 'farmer.comparison:update_own'),
    ('buyer', 'buyer.profile:delete_own'),
    ('buyer', 'buyer.offer:create_own'),
    ('buyer', 'buyer.offer:update_own'),
    ('buyer', 'buyer.offer:delete_own')
ON CONFLICT DO NOTHING;

ALTER TABLE public.buyer_offers
    ADD COLUMN IF NOT EXISTS archived_at timestamptz;

CREATE OR REPLACE FUNCTION public.has_permission(target_permission_key text)
RETURNS boolean
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    canonical_permission text := target_permission_key;
    separator_position integer;
BEGIN
    IF target_permission_key IS NULL OR auth.uid() IS NULL THEN
        RETURN FALSE;
    END IF;

    IF strpos(canonical_permission, ':') = 0
       AND strpos(canonical_permission, '.') > 0 THEN
        separator_position :=
            length(canonical_permission)
            - strpos(reverse(canonical_permission), '.');
        canonical_permission :=
            left(canonical_permission, separator_position)
            || ':'
            || right(
                canonical_permission,
                strpos(reverse(canonical_permission), '.') - 1
            );
    END IF;

    RETURN public.has_active_account()
       AND EXISTS (
            SELECT 1
            FROM public.user_roles ur
            JOIN public.role_permissions rp ON rp.role_key = ur.role_key
            JOIN public.permissions p ON p.permission_key = rp.permission_key
            WHERE ur.user_id = auth.uid()
              AND p.permission_key = canonical_permission
       )
       AND (
            canonical_permission NOT IN (
                'admin.buyer_verification:review',
                'admin.buyer_accounts:activate',
                'admin.buyer_offers:review',
                'admin.buyer_records:update',
                'admin.users:create',
                'admin.users:set_active',
                'admin.users:reset_password',
                'admin.roles:assign',
                'admin.roles:revoke'
            )
            OR public.has_recent_password_authentication()
       );
END;
$$;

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
    owner_user_id uuid;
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
                        AND public.has_permission('admin.users:set_active')
                    )
                    OR (
                        before_row ->> 'role'
                            IS DISTINCT FROM after_row ->> 'role'
                        AND before_row ->> 'id' <> auth.uid()::text
                        AND after_row ->> 'role' IN ('farmer', 'buyer')
                        AND (
                            public.has_permission('admin.users:create')
                            OR public.has_permission('admin.roles:assign')
                        )
                    )
                );
        WHEN 'farmer_profiles' THEN
            IF TG_OP = 'INSERT' THEN
                allowed := after_row ->> 'user_id' = auth.uid()::text
                    AND public.has_permission('farmer.profile:create_own');
            ELSIF TG_OP = 'UPDATE' THEN
                allowed := before_row ->> 'user_id' = auth.uid()::text
                    AND after_row ->> 'user_id' = auth.uid()::text
                    AND public.has_permission('farmer.profile:update_own');
            ELSIF TG_OP = 'DELETE' THEN
                allowed := before_row ->> 'user_id' <> auth.uid()::text
                    AND (
                        public.has_permission('admin.users:create')
                        OR public.has_permission('admin.roles:assign')
                    );
            END IF;
        WHEN 'buyer_profiles' THEN
            IF TG_OP = 'INSERT' THEN
                allowed := after_row ->> 'user_id' = auth.uid()::text
                    AND public.has_permission('buyer.profile:create_own');
            ELSIF TG_OP = 'UPDATE' THEN
                IF before_row ->> 'user_id' IS DISTINCT FROM after_row ->> 'user_id' THEN
                    allowed := FALSE;
                ELSIF before_row ->> 'is_active'
                    IS DISTINCT FROM after_row ->> 'is_active' THEN
                    allowed := (
                        after_row ->> 'is_active' = 'false'
                        AND before_row ->> 'user_id' = auth.uid()::text
                        AND public.has_permission('buyer.profile:delete_own')
                    ) OR public.has_permission('admin.buyer_accounts:activate');
                ELSIF before_row ->> 'verification_status'
                    IS DISTINCT FROM after_row ->> 'verification_status' THEN
                    allowed := public.has_permission('admin.buyer_verification:review');
                ELSIF before_row ->> 'user_id' = auth.uid()::text
                    AND after_row ->> 'user_id' = auth.uid()::text
                    AND before_row ->> 'is_active' = 'true' THEN
                    allowed := public.has_permission('buyer.profile:update_own');
                ELSE
                    allowed := public.has_permission('admin.buyer_records:update');
                END IF;
            END IF;
        WHEN 'buyer_offers' THEN
            SELECT bp.user_id
            INTO owner_user_id
            FROM public.buyer_profiles bp
            WHERE bp.id::text = CASE
                WHEN TG_OP = 'INSERT' THEN after_row ->> 'buyer_id'
                ELSE before_row ->> 'buyer_id'
            END;

            IF TG_OP = 'INSERT' THEN
                allowed := owner_user_id = auth.uid()
                    AND (
                        public.has_permission('buyer.offer:create_own')
                        OR public.has_permission('buyer.offer:update_own')
                        OR public.has_permission('buyer.offer:submit_own')
                    );
            ELSIF TG_OP = 'UPDATE' THEN
                IF before_row ->> 'buyer_id'
                        IS DISTINCT FROM after_row ->> 'buyer_id'
                    OR before_row ->> 'version_number'
                        IS DISTINCT FROM after_row ->> 'version_number' THEN
                    allowed := FALSE;
                ELSIF before_row ->> 'archived_at'
                    IS DISTINCT FROM after_row ->> 'archived_at' THEN
                    allowed := before_row ->> 'archived_at' IS NULL
                        AND after_row ->> 'archived_at' IS NOT NULL
                        AND after_row ->> 'is_current' = 'false'
                        AND owner_user_id = auth.uid()
                        AND public.has_permission('buyer.offer:delete_own');
                ELSIF before_row ->> 'verification_status'
                        IS DISTINCT FROM after_row ->> 'verification_status'
                    OR before_row ->> 'status_note'
                        IS DISTINCT FROM after_row ->> 'status_note' THEN
                    allowed := owner_user_id IS DISTINCT FROM auth.uid()
                        AND public.has_permission('admin.buyer_offers:review');
                ELSIF before_row ->> 'is_current'
                    IS DISTINCT FROM after_row ->> 'is_current' THEN
                    allowed := owner_user_id = auth.uid()
                        AND after_row ->> 'is_current' = 'false'
                        AND (
                            public.has_permission('buyer.offer:update_own')
                            OR public.has_permission('buyer.offer:submit_own')
                        );
                ELSE
                    allowed := owner_user_id = auth.uid()
                        AND public.has_permission('buyer.offer:update_own')
                        AND before_row ->> 'verification_status'
                            = 'Pending Admin Verification';
                END IF;
            END IF;
        WHEN 'comparisons' THEN
            IF TG_OP = 'INSERT' THEN
                allowed := after_row ->> 'farmer_id' = auth.uid()::text
                    AND public.has_permission('farmer.comparison:create_own');
            ELSIF TG_OP = 'UPDATE' THEN
                allowed := before_row ->> 'farmer_id' = auth.uid()::text
                    AND after_row ->> 'farmer_id' = auth.uid()::text
                    AND public.has_permission('farmer.comparison:update_own');
            ELSIF TG_OP = 'DELETE' THEN
                allowed := before_row ->> 'farmer_id' = auth.uid()::text
                    AND public.has_permission('farmer.comparison:delete_own');
            END IF;
        WHEN 'comparison_results' THEN
            IF TG_OP = 'INSERT' THEN
                allowed := public.has_permission('farmer.comparison:create_own')
                    AND EXISTS (
                        SELECT 1
                        FROM public.comparisons c
                        WHERE c.id::text = after_row ->> 'comparison_id'
                          AND c.farmer_id = auth.uid()
                    );
            ELSIF TG_OP = 'DELETE' THEN
                allowed := pg_trigger_depth() > 1;
            END IF;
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

DROP POLICY IF EXISTS rbac_comparison_update_own_restrictive
    ON public.comparisons;
CREATE POLICY rbac_comparison_update_own_restrictive
    ON public.comparisons
    AS RESTRICTIVE
    FOR UPDATE
    TO authenticated
    USING (
        farmer_id = auth.uid()
        AND public.has_permission('farmer.comparison:update_own')
    )
    WITH CHECK (
        farmer_id = auth.uid()
        AND public.has_permission('farmer.comparison:update_own')
    );

DROP POLICY IF EXISTS rbac_comparison_update_own_permissive
    ON public.comparisons;
CREATE POLICY rbac_comparison_update_own_permissive
    ON public.comparisons
    AS PERMISSIVE
    FOR UPDATE
    TO authenticated
    USING (
        farmer_id = auth.uid()
        AND public.has_permission('farmer.comparison:update_own')
    )
    WITH CHECK (
        farmer_id = auth.uid()
        AND public.has_permission('farmer.comparison:update_own')
    );

CREATE OR REPLACE FUNCTION public.update_farmer_comparison(
    target_comparison_id uuid,
    new_quantity_kg numeric,
    new_location text
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    updated_id uuid;
BEGIN
    IF auth.uid() IS NULL
       OR NOT public.has_permission('farmer.comparison:update_own') THEN
        RAISE EXCEPTION 'This operation is not permitted for the current role.'
            USING ERRCODE = '42501';
    END IF;
    IF target_comparison_id IS NULL
       OR new_quantity_kg IS NULL
       OR new_quantity_kg <= 0
       OR length(COALESCE(new_location, '')) > 500 THEN
        RAISE EXCEPTION 'The comparison details are invalid.'
            USING ERRCODE = '22023';
    END IF;

    UPDATE public.comparisons
    SET quantity_kg = new_quantity_kg,
        location = NULLIF(BTRIM(new_location), '')
    WHERE id = target_comparison_id
      AND farmer_id = auth.uid()
    RETURNING id INTO updated_id;

    IF updated_id IS NULL THEN
        RAISE EXCEPTION 'The owned comparison was not found.'
            USING ERRCODE = 'P0002';
    END IF;
    RETURN updated_id;
END;
$$;

CREATE OR REPLACE FUNCTION public.delete_farmer_comparison(
    target_comparison_id uuid
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF auth.uid() IS NULL
       OR NOT public.has_permission('farmer.comparison:delete_own') THEN
        RAISE EXCEPTION 'This operation is not permitted for the current role.'
            USING ERRCODE = '42501';
    END IF;
    IF target_comparison_id IS NULL THEN
        RAISE EXCEPTION 'A comparison ID is required.'
            USING ERRCODE = '22023';
    END IF;

    DELETE FROM public.comparisons
    WHERE id = target_comparison_id
      AND farmer_id = auth.uid();
    IF NOT FOUND THEN
        RAISE EXCEPTION 'The owned comparison was not found.'
            USING ERRCODE = 'P0002';
    END IF;
END;
$$;

CREATE OR REPLACE FUNCTION public.deactivate_own_buyer_profile()
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    deactivated_profile_id uuid;
BEGIN
    IF auth.uid() IS NULL
       OR NOT public.has_permission('buyer.profile:delete_own') THEN
        RAISE EXCEPTION 'This operation is not permitted for the current role.'
            USING ERRCODE = '42501';
    END IF;

    UPDATE public.buyer_profiles
    SET is_active = FALSE
    WHERE user_id = auth.uid()
      AND is_active IS TRUE
    RETURNING id INTO deactivated_profile_id;

    IF deactivated_profile_id IS NULL THEN
        RAISE EXCEPTION 'The active buyer profile was not found.'
            USING ERRCODE = 'P0002';
    END IF;
    RETURN deactivated_profile_id;
END;
$$;

CREATE OR REPLACE FUNCTION public.archive_buyer_offer(
    target_offer_id uuid
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    archived_offer_id uuid;
BEGIN
    IF auth.uid() IS NULL
       OR NOT public.has_permission('buyer.offer:delete_own') THEN
        RAISE EXCEPTION 'This operation is not permitted for the current role.'
            USING ERRCODE = '42501';
    END IF;
    IF target_offer_id IS NULL THEN
        RAISE EXCEPTION 'An offer ID is required.'
            USING ERRCODE = '22023';
    END IF;

    UPDATE public.buyer_offers offer
    SET archived_at = statement_timestamp(),
        is_current = FALSE
    FROM public.buyer_profiles profile
    WHERE offer.id = target_offer_id
      AND offer.buyer_id = profile.id
      AND profile.user_id = auth.uid()
      AND offer.is_current IS TRUE
      AND offer.archived_at IS NULL
    RETURNING offer.id INTO archived_offer_id;

    IF archived_offer_id IS NULL THEN
        RAISE EXCEPTION 'The owned current offer was not found.'
            USING ERRCODE = 'P0002';
    END IF;
    RETURN archived_offer_id;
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
    current_offer_id uuid;
    next_version integer;
    new_offer_id uuid;
BEGIN
    IF auth.uid() IS NULL THEN
        RAISE EXCEPTION 'Authentication required.'
            USING ERRCODE = '42501';
    END IF;
    IF new_price IS NULL OR new_price <= 0
       OR new_max_quantity IS NULL OR new_max_quantity <= 0
       OR NULLIF(BTRIM(new_payment_method), '') IS NULL
       OR length(COALESCE(new_requirements, '')) > 500 THEN
        RAISE EXCEPTION 'The offer details are invalid.'
            USING ERRCODE = '22023';
    END IF;

    SELECT bp.id
    INTO target_buyer_id
    FROM public.buyer_profiles bp
    JOIN public.profiles p ON p.id = bp.user_id
    WHERE bp.user_id = auth.uid()
      AND p.role = 'buyer'
      AND bp.verification_status = 'Verified'
      AND bp.is_active IS TRUE
    FOR UPDATE OF bp;

    IF target_buyer_id IS NULL THEN
        RAISE EXCEPTION 'Only verified and active buyers can submit offers.'
            USING ERRCODE = '42501';
    END IF;

    SELECT id
    INTO current_offer_id
    FROM public.buyer_offers
    WHERE buyer_id = target_buyer_id
      AND is_current IS TRUE
      AND archived_at IS NULL
    FOR UPDATE;

    IF current_offer_id IS NULL THEN
        IF NOT public.has_permission('buyer.offer:create_own') THEN
            RAISE EXCEPTION 'This operation is not permitted for the current role.'
                USING ERRCODE = '42501';
        END IF;
    ELSIF NOT public.has_permission('buyer.offer:update_own') THEN
        RAISE EXCEPTION 'This operation is not permitted for the current role.'
            USING ERRCODE = '42501';
    END IF;

    UPDATE public.buyer_offers
    SET is_current = FALSE,
        updated_at = statement_timestamp()
    WHERE buyer_id = target_buyer_id
      AND is_current IS TRUE
      AND archived_at IS NULL;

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
        is_current,
        archived_at
    )
    VALUES (
        target_buyer_id,
        next_version,
        new_price,
        new_max_quantity,
        BTRIM(new_payment_method),
        NULLIF(BTRIM(new_requirements), ''),
        'Pending Admin Verification',
        TRUE,
        NULL
    )
    RETURNING id INTO new_offer_id;

    RETURN new_offer_id;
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
       OR NOT public.has_permission('admin.buyer_offers:review') THEN
        RAISE EXCEPTION 'Unauthorized: Admin access required.'
            USING ERRCODE = '42501';
    END IF;
    IF new_status NOT IN ('Verified', 'Needs Confirmation') THEN
        RAISE EXCEPTION 'Invalid offer verification status.'
            USING ERRCODE = '22023';
    END IF;

    UPDATE public.buyer_offers offer
    SET verification_status = new_status,
        status_note = NULLIF(BTRIM(note), ''),
        reviewed_at = statement_timestamp(),
        reviewed_by = auth.uid(),
        updated_at = statement_timestamp()
    WHERE offer.id = target_offer_id
      AND offer.archived_at IS NULL
      AND NOT EXISTS (
          SELECT 1
          FROM public.buyer_profiles profile
          WHERE profile.id = offer.buyer_id
            AND profile.user_id = auth.uid()
      );

    IF NOT FOUND THEN
        RAISE EXCEPTION
            'The offer was not found or cannot be reviewed by its owner.'
            USING ERRCODE = '42501';
    END IF;
END;
$$;

DROP POLICY IF EXISTS rbac_marketplace_offer_read_archived
    ON public.buyer_offers;
CREATE POLICY rbac_marketplace_offer_read_archived
    ON public.buyer_offers
    AS RESTRICTIVE
    FOR SELECT
    TO authenticated
    USING (
        archived_at IS NULL
        OR public.has_permission('buyer.offer:read_own')
    );

REVOKE ALL ON FUNCTION public.update_farmer_comparison(uuid, numeric, text)
    FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.delete_farmer_comparison(uuid)
    FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.deactivate_own_buyer_profile()
    FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.archive_buyer_offer(uuid)
    FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.submit_buyer_offer(numeric, numeric, text, text)
    FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.admin_review_offer(uuid, text, text)
    FROM PUBLIC, anon;

GRANT EXECUTE ON FUNCTION public.update_farmer_comparison(uuid, numeric, text)
    TO authenticated;
GRANT EXECUTE ON FUNCTION public.delete_farmer_comparison(uuid)
    TO authenticated;
GRANT EXECUTE ON FUNCTION public.deactivate_own_buyer_profile()
    TO authenticated;
GRANT EXECUTE ON FUNCTION public.archive_buyer_offer(uuid)
    TO authenticated;
GRANT EXECUTE ON FUNCTION public.submit_buyer_offer(numeric, numeric, text, text)
    TO authenticated;
GRANT EXECUTE ON FUNCTION public.admin_review_offer(uuid, text, text)
    TO authenticated;

NOTIFY pgrst, 'reload schema';
