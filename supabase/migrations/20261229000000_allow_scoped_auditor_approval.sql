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
            IF TG_OP = 'INSERT' THEN
                allowed := COALESCE(
                    after_row ->> 'role' = 'farmer'
                    AND after_row ->> 'id' = NULLIF(
                        current_setting('umani.auditor_approval_user_id', true),
                        ''
                    )
                    AND after_row ->> 'id' <> auth.uid()::text
                    AND public.has_permission('admin.roles:assign')
                    AND EXISTS (
                        SELECT 1
                        FROM public.auditor_access_requests request
                        JOIN auth.users account ON account.id = request.user_id
                        WHERE request.user_id::text = after_row ->> 'id'
                          AND request.status = 'pending'
                          AND account.email_confirmed_at IS NOT NULL
                    ),
                    FALSE
                );
            ELSE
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
            END IF;
        WHEN 'farmer_profiles' THEN
            IF TG_OP = 'INSERT' THEN
                allowed := (
                    after_row ->> 'user_id' = auth.uid()::text
                    AND public.has_permission('farmer.profile:create_own')
                ) OR COALESCE(
                    after_row ->> 'user_id' = NULLIF(
                        current_setting('umani.auditor_approval_user_id', true),
                        ''
                    )
                    AND after_row ->> 'user_id' <> auth.uid()::text
                    AND public.has_permission('admin.roles:assign')
                    AND EXISTS (
                        SELECT 1
                        FROM public.auditor_access_requests request
                        JOIN auth.users account ON account.id = request.user_id
                        WHERE request.user_id::text = after_row ->> 'user_id'
                          AND request.status = 'pending'
                          AND account.email_confirmed_at IS NOT NULL
                    ),
                    FALSE
                );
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

CREATE OR REPLACE FUNCTION public.sync_profile_role_to_user_roles()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp
AS $$
DECLARE
    normalized_role text;
BEGIN
    IF TG_OP = 'DELETE' THEN
        DELETE FROM public.user_roles
        WHERE user_id = OLD.id
          AND assignment_source = 'profile';
        RETURN OLD;
    END IF;

    IF NULLIF(
        current_setting('umani.auditor_approval_user_id', true),
        ''
    ) = NEW.id::text THEN
        RETURN NEW;
    END IF;

    IF TG_OP = 'UPDATE'
       AND NEW.role::text IS NOT DISTINCT FROM OLD.role::text THEN
        RETURN NEW;
    END IF;

    DELETE FROM public.user_roles
    WHERE user_id = NEW.id
      AND assignment_source = 'profile';

    normalized_role := lower(NEW.role::text);
    IF EXISTS (
        SELECT 1
        FROM public.roles
        WHERE role_key = normalized_role
    ) THEN
        INSERT INTO public.user_roles (user_id, role_key, assignment_source)
        VALUES (NEW.id, normalized_role, 'profile')
        ON CONFLICT (user_id, role_key) DO UPDATE
        SET assignment_source = 'profile',
            assigned_at = now();
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION public.admin_approve_auditor_request(
    target_user_id uuid
)
RETURNS void
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    request_record public.auditor_access_requests%ROWTYPE;
    verified_at timestamptz;
BEGIN
    IF auth.uid() IS NULL OR NOT public.has_permission('admin.roles.assign') THEN
        RAISE EXCEPTION 'Unauthorized: Admin access required.'
            USING ERRCODE = '42501';
    END IF;
    IF target_user_id IS NULL OR target_user_id = auth.uid() THEN
        RAISE EXCEPTION 'An administrator cannot approve their own request.'
            USING ERRCODE = '42501';
    END IF;

    SELECT *
    INTO request_record
    FROM public.auditor_access_requests
    WHERE user_id = target_user_id
      AND status = 'pending'
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'The pending Auditor request was not found.'
            USING ERRCODE = 'P0002';
    END IF;

    SELECT email_confirmed_at
    INTO verified_at
    FROM auth.users
    WHERE id = target_user_id
    FOR UPDATE;
    IF NOT FOUND OR verified_at IS NULL THEN
        RAISE EXCEPTION 'The account email must be confirmed before approval.'
            USING ERRCODE = '23514';
    END IF;
    IF EXISTS (
        SELECT 1 FROM public.profiles WHERE id = target_user_id
    ) THEN
        RAISE EXCEPTION 'This account already has an application profile.'
            USING ERRCODE = '23514';
    END IF;

    PERFORM pg_catalog.set_config(
        'umani.auditor_approval_user_id',
        target_user_id::text,
        true
    );
    INSERT INTO public.profiles (id, username, full_name, role)
    VALUES (
        target_user_id,
        request_record.username,
        request_record.full_name,
        'farmer'
    );
    INSERT INTO public.farmer_profiles (user_id, phone_number, location)
    VALUES (target_user_id, NULL, NULL);
    PERFORM pg_catalog.set_config(
        'umani.auditor_approval_user_id',
        '',
        true
    );

    PERFORM public.admin_assign_user_role(target_user_id, 'auditor');

    UPDATE public.auditor_access_requests
    SET status = 'approved',
        reviewed_at = now(),
        reviewed_by = auth.uid()
    WHERE user_id = target_user_id;
END;
$$;
