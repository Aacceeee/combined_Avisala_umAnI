DO $$
DECLARE
    table_name text;
BEGIN
    IF to_regclass('public.profiles') IS NULL
       OR to_regclass('public.farmer_profiles') IS NULL
       OR to_regclass('public.buyer_profiles') IS NULL
       OR to_regclass('public.buyer_offers') IS NULL
       OR to_regclass('public.comparisons') IS NULL
       OR to_regclass('public.comparison_results') IS NULL THEN
        RAISE EXCEPTION
            'The existing umAnI profile, offer, and comparison tables must exist before applying RBAC.';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM information_schema.columns AS cols
        WHERE cols.table_schema = 'public'
          AND cols.table_name = 'profiles'
          AND cols.column_name IN ('id', 'role')
        GROUP BY cols.table_schema, cols.table_name
        HAVING count(DISTINCT cols.column_name) = 2
    ) THEN
        RAISE EXCEPTION
            'public.profiles must contain id and role columns before applying RBAC.';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM information_schema.columns AS cols
        WHERE cols.table_schema = 'public'
          AND cols.table_name = 'buyer_profiles'
          AND cols.column_name IN ('user_id', 'is_active')
        GROUP BY cols.table_schema, cols.table_name
        HAVING count(DISTINCT cols.column_name) = 2
    ) THEN
        RAISE EXCEPTION
            'public.buyer_profiles must contain user_id and is_active columns before applying RBAC.';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM information_schema.columns AS cols
        WHERE cols.table_schema = 'public'
          AND cols.table_name = 'profiles'
          AND cols.column_name = 'is_active'
          AND cols.data_type <> 'boolean'
    ) THEN
        RAISE EXCEPTION
            'public.profiles.is_active must be boolean when present.';
    END IF;

    FOREACH table_name IN ARRAY ARRAY[
        'profiles',
        'farmer_profiles',
        'buyer_profiles',
        'buyer_offers',
        'comparisons',
        'comparison_results'
    ]
    LOOP
        IF NOT EXISTS (
            SELECT 1
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public'
              AND c.relname = table_name
              AND c.relrowsecurity
        ) THEN
            RAISE EXCEPTION
                'RLS must already be enabled and reviewed on public.% before applying RBAC.',
                table_name;
        END IF;
    END LOOP;
END
$$;

ALTER TABLE public.profiles
    ADD COLUMN IF NOT EXISTS is_active boolean NOT NULL DEFAULT true;

CREATE TABLE IF NOT EXISTS public.roles (
    role_key text PRIMARY KEY,
    display_name text NOT NULL UNIQUE,
    description text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.permissions (
    permission_key text PRIMARY KEY,
    description text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS public.user_roles (
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    role_key text NOT NULL REFERENCES public.roles(role_key) ON DELETE RESTRICT,
    assignment_source text NOT NULL DEFAULT 'profile'
        CHECK (assignment_source IN ('profile', 'manual')),
    assigned_by uuid REFERENCES auth.users(id) ON DELETE SET NULL,
    assigned_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, role_key)
);

CREATE TABLE IF NOT EXISTS public.role_permissions (
    role_key text NOT NULL REFERENCES public.roles(role_key) ON DELETE CASCADE,
    permission_key text NOT NULL
        REFERENCES public.permissions(permission_key) ON DELETE CASCADE,
    PRIMARY KEY (role_key, permission_key)
);

ALTER TABLE public.roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.permissions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.user_roles ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.role_permissions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.roles, public.permissions,
    public.user_roles, public.role_permissions
FROM PUBLIC, anon, authenticated;

INSERT INTO public.roles (role_key, display_name, description)
VALUES
    ('farmer', 'Farmer', 'Manages an own farmer profile and creates or views own comparisons.'),
    ('buyer', 'Buyer', 'Manages an own buyer profile and own purchasing offers.'),
    ('admin', 'Admin', 'Manages buyer records, buyer activation, and offer verification.'),
    ('auditor', 'Auditor', 'Views authorized farmer, buyer, offer, comparison, and audit records only.')
ON CONFLICT (role_key) DO UPDATE
SET display_name = EXCLUDED.display_name,
    description = EXCLUDED.description;

INSERT INTO public.permissions (permission_key, description)
VALUES
    ('farmer.profile.create_own', 'Create the authenticated farmer profile during registration.'),
    ('farmer.profile.read_own', 'Read the authenticated farmer profile.'),
    ('farmer.profile.update_own', 'Update the authenticated farmer profile and location.'),
    ('farmer.comparison.create_own', 'Create a comparison owned by the authenticated farmer.'),
    ('farmer.comparison.read_own', 'Read comparisons owned by the authenticated farmer.'),
    ('marketplace.buyer.read', 'Read eligible verified buyer records for comparison.'),
    ('marketplace.offer.read', 'Read eligible verified buyer offers for comparison.'),
    ('buyer.profile.create_own', 'Create the authenticated buyer profile during registration.'),
    ('buyer.profile.read_own', 'Read the authenticated buyer profile.'),
    ('buyer.profile.update_own', 'Update the authenticated buyer profile.'),
    ('buyer.offer.read_own', 'Read offers owned by the authenticated buyer.'),
    ('buyer.offer.submit_own', 'Submit an offer owned by the authenticated buyer.'),
    ('buyer.offer.update_own', 'Update an offer owned by the authenticated buyer.'),
    ('admin.buyer_records.read', 'Read buyer records for administration.'),
    ('admin.buyer_records.update', 'Update buyer business details.'),
    ('admin.buyer_accounts.activate', 'Activate or deactivate a buyer account.'),
    ('admin.buyer_verification.review', 'Approve or reject buyer verification.'),
    ('admin.buyer_offers.read', 'Read submitted buyer offers for administration.'),
    ('admin.buyer_offers.review', 'Verify, request confirmation, or reject buyer offers.'),
    ('audit.farmer_records.read', 'Read authorized farmer records for audit.'),
    ('audit.buyer_records.read', 'Read authorized buyer records for audit.'),
    ('audit.buyer_offers.read', 'Read buyer offers and their statuses for audit.'),
    ('audit.comparisons.read', 'Read comparison records and their results for audit.'),
    ('audit.logs.read', 'Read immutable application audit logs.')
ON CONFLICT (permission_key) DO UPDATE
SET description = EXCLUDED.description;

INSERT INTO public.role_permissions (role_key, permission_key)
VALUES
    ('farmer', 'farmer.profile.create_own'),
    ('farmer', 'farmer.profile.read_own'),
    ('farmer', 'farmer.profile.update_own'),
    ('farmer', 'farmer.comparison.create_own'),
    ('farmer', 'farmer.comparison.read_own'),
    ('farmer', 'marketplace.buyer.read'),
    ('farmer', 'marketplace.offer.read'),
    ('buyer', 'buyer.profile.create_own'),
    ('buyer', 'buyer.profile.read_own'),
    ('buyer', 'buyer.profile.update_own'),
    ('buyer', 'buyer.offer.read_own'),
    ('buyer', 'buyer.offer.submit_own'),
    ('buyer', 'buyer.offer.update_own'),
    ('admin', 'admin.buyer_records.read'),
    ('admin', 'admin.buyer_records.update'),
    ('admin', 'admin.buyer_accounts.activate'),
    ('admin', 'admin.buyer_verification.review'),
    ('admin', 'admin.buyer_offers.read'),
    ('admin', 'admin.buyer_offers.review'),
    ('auditor', 'audit.farmer_records.read'),
    ('auditor', 'audit.buyer_records.read'),
    ('auditor', 'audit.buyer_offers.read'),
    ('auditor', 'audit.comparisons.read'),
    ('auditor', 'audit.logs.read')
ON CONFLICT DO NOTHING;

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

DROP TRIGGER IF EXISTS profiles_sync_rbac_role ON public.profiles;
CREATE TRIGGER profiles_sync_rbac_role
AFTER INSERT OR UPDATE OR DELETE ON public.profiles
FOR EACH ROW
EXECUTE FUNCTION public.sync_profile_role_to_user_roles();

DO $$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM public.profiles p
        LEFT JOIN auth.users account ON account.id = p.id
        WHERE account.id IS NULL
    ) THEN
        RAISE EXCEPTION
            'Every existing profile must reference an auth.users account before RBAC backfill.';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM public.profiles p
        WHERE p.role IS NULL
           OR NOT EXISTS (
                SELECT 1
                FROM public.roles r
                WHERE r.role_key = lower(p.role::text)
           )
    ) THEN
        RAISE EXCEPTION
            'Every existing profile role must match a seeded RBAC role before backfill.';
    END IF;
END
$$;

INSERT INTO public.user_roles (user_id, role_key, assignment_source)
SELECT p.id, lower(p.role::text), 'profile'
FROM public.profiles p
JOIN public.roles r ON r.role_key = lower(p.role::text)
ON CONFLICT (user_id, role_key) DO NOTHING;

CREATE OR REPLACE FUNCTION public.current_user_access_status()
RETURNS TABLE (role_key text, is_active boolean)
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp
AS $$
    WITH selected_role AS (
        SELECT ur.role_key, p.is_active AS profile_is_active
        FROM public.user_roles ur
        JOIN public.profiles p ON p.id = ur.user_id
        WHERE ur.user_id = auth.uid()
        ORDER BY
            CASE ur.assignment_source WHEN 'manual' THEN 0 ELSE 1 END,
            ur.role_key
        LIMIT 1
    )
    SELECT
        selected_role.role_key,
        selected_role.profile_is_active IS TRUE
        AND CASE
            WHEN EXISTS (
                SELECT 1
                FROM public.buyer_profiles bp
                WHERE bp.user_id = auth.uid()
            ) THEN EXISTS (
                SELECT 1
                FROM public.buyer_profiles bp
                WHERE bp.user_id = auth.uid()
                  AND bp.is_active IS TRUE
            )
            ELSE TRUE
        END
    FROM selected_role;
$$;

CREATE OR REPLACE FUNCTION public.has_role(target_role_key text)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.user_roles ur
        WHERE ur.user_id = auth.uid()
          AND ur.role_key = target_role_key
    );
$$;

CREATE OR REPLACE FUNCTION public.has_permission(target_permission_key text)
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM public.user_roles ur
        JOIN public.role_permissions rp ON rp.role_key = ur.role_key
        WHERE ur.user_id = auth.uid()
          AND rp.permission_key = target_permission_key
    );
$$;

CREATE OR REPLACE FUNCTION public.has_active_account()
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp
AS $$
    SELECT COALESCE(
        (SELECT access.is_active
         FROM public.current_user_access_status() AS access
         LIMIT 1),
        FALSE
    );
$$;

CREATE OR REPLACE FUNCTION public.enforce_rbac_mutation()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp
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
        WHEN 'farmer_profiles' THEN
            IF TG_OP = 'INSERT' THEN
                allowed := after_row ->> 'user_id' = auth.uid()::text
                    AND public.has_permission('farmer.profile.create_own');
            ELSIF TG_OP = 'UPDATE' THEN
                allowed := before_row ->> 'user_id' = auth.uid()::text
                    AND after_row ->> 'user_id' = auth.uid()::text
                    AND public.has_permission('farmer.profile.update_own');
            END IF;
        WHEN 'buyer_profiles' THEN
            IF TG_OP = 'INSERT' THEN
                allowed := after_row ->> 'user_id' = auth.uid()::text
                    AND public.has_permission('buyer.profile.create_own');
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
            allowed := TG_OP = 'INSERT'
                AND after_row ->> 'farmer_id' = auth.uid()::text
                AND public.has_permission('farmer.comparison.create_own');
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

GRANT EXECUTE ON FUNCTION public.current_user_access_status() TO authenticated;
GRANT EXECUTE ON FUNCTION public.has_role(text) TO authenticated;
GRANT EXECUTE ON FUNCTION public.has_permission(text) TO authenticated;
GRANT EXECUTE ON FUNCTION public.has_active_account() TO authenticated;
REVOKE ALL ON FUNCTION public.enforce_rbac_mutation() FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.current_user_access_status() FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.has_role(text) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.has_permission(text) FROM PUBLIC, anon;
REVOKE ALL ON FUNCTION public.has_active_account() FROM PUBLIC, anon;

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
        'comparison_results'
    ]
    LOOP
        EXECUTE format(
            'DROP POLICY IF EXISTS rbac_require_active_account ON public.%I',
            table_name
        );
        EXECUTE format(
            'CREATE POLICY rbac_require_active_account ON public.%I '
            'AS RESTRICTIVE FOR ALL TO authenticated '
            'USING (public.has_active_account()) '
            'WITH CHECK (public.has_active_account())',
            table_name
        );

        EXECUTE format(
            'DROP POLICY IF EXISTS rbac_auditor_no_insert ON public.%I',
            table_name
        );
        EXECUTE format(
            'CREATE POLICY rbac_auditor_no_insert ON public.%I '
            'AS RESTRICTIVE FOR INSERT TO authenticated '
            'WITH CHECK (NOT public.has_role(''auditor''))',
            table_name
        );

        EXECUTE format(
            'DROP POLICY IF EXISTS rbac_auditor_no_update ON public.%I',
            table_name
        );
        EXECUTE format(
            'CREATE POLICY rbac_auditor_no_update ON public.%I '
            'AS RESTRICTIVE FOR UPDATE TO authenticated '
            'USING (NOT public.has_role(''auditor'')) '
            'WITH CHECK (NOT public.has_role(''auditor''))',
            table_name
        );

        EXECUTE format(
            'DROP POLICY IF EXISTS rbac_auditor_no_delete ON public.%I',
            table_name
        );
        EXECUTE format(
            'CREATE POLICY rbac_auditor_no_delete ON public.%I '
            'AS RESTRICTIVE FOR DELETE TO authenticated '
            'USING (NOT public.has_role(''auditor''))',
            table_name
        );

        EXECUTE format(
            'DROP TRIGGER IF EXISTS rbac_active_account_mutation ON public.%I',
            table_name
        );
        EXECUTE format(
            'CREATE TRIGGER rbac_active_account_mutation '
            'BEFORE INSERT OR UPDATE OR DELETE ON public.%I '
            'FOR EACH ROW EXECUTE FUNCTION public.enforce_rbac_mutation()',
            table_name
        );
    END LOOP;
END
$$;

DROP POLICY IF EXISTS rbac_farmer_profile_read ON public.farmer_profiles;
CREATE POLICY rbac_farmer_profile_read
    ON public.farmer_profiles
    AS RESTRICTIVE
    FOR SELECT
    TO authenticated
    USING (
        public.has_permission('farmer.profile.read_own')
        AND user_id = auth.uid()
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

DROP POLICY IF EXISTS rbac_comparison_read_permission ON public.comparisons;
CREATE POLICY rbac_comparison_read_permission
    ON public.comparisons
    AS RESTRICTIVE
    FOR SELECT
    TO authenticated
    USING (
        farmer_id::text = auth.uid()::text
        AND public.has_permission('farmer.comparison.read_own')
    );

DROP POLICY IF EXISTS rbac_comparison_result_read_permission
    ON public.comparison_results;
CREATE POLICY rbac_comparison_result_read_permission
    ON public.comparison_results
    AS RESTRICTIVE
    FOR SELECT
    TO authenticated
    USING (
        public.has_permission('farmer.comparison.read_own')
        AND EXISTS (
            SELECT 1
            FROM public.comparisons c
            WHERE c.id = comparison_results.comparison_id
              AND c.farmer_id::text = auth.uid()::text
        )
    );

CREATE TABLE IF NOT EXISTS public.audit_logs (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    actor_user_id uuid REFERENCES auth.users(id) ON DELETE SET NULL,
    action text NOT NULL CHECK (action IN ('INSERT', 'UPDATE', 'DELETE')),
    table_name text NOT NULL,
    record_id text,
    old_values jsonb,
    new_values jsonb,
    created_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.audit_logs ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.audit_logs FROM PUBLIC, anon, authenticated;
GRANT SELECT ON TABLE public.audit_logs TO authenticated;

DROP POLICY IF EXISTS audit_logs_auditor_read ON public.audit_logs;
CREATE POLICY audit_logs_auditor_read
    ON public.audit_logs
    AS PERMISSIVE
    FOR SELECT
    TO authenticated
    USING (public.has_permission('audit.logs.read'));

CREATE OR REPLACE FUNCTION public.redact_legacy_audit_json(value jsonb)
RETURNS jsonb
LANGUAGE plpgsql
IMMUTABLE
STRICT
SET search_path = pg_catalog, public, pg_temp
AS $$
DECLARE
    result jsonb;
BEGIN
    IF jsonb_typeof(value) = 'object' THEN
        SELECT COALESCE(
            jsonb_object_agg(
                entry.key,
                CASE
                    WHEN lower(entry.key) IN (
                        'password', 'password_hash', 'password_digest',
                        'access_token', 'refresh_token', 'id_token', 'token',
                        'credential', 'credentials', 'secret', 'api_key',
                        'apikey', 'authorization', 'otp', 'recovery_token',
                        'confirmation_token', 'invitation_token',
                        'contact_number', 'phone_number', 'phone',
                        'address', 'location', 'latitude', 'longitude',
                        'email', 'email_address', 'rejection_reason',
                        'status_note', 'session_id'
                    ) THEN '[REDACTED]'
                    ELSE public.redact_legacy_audit_json(entry.value)
                END
            ),
            '{}'::jsonb
        )
        INTO result
        FROM jsonb_each(value) AS entry;
        RETURN result;
    ELSIF jsonb_typeof(value) = 'array' THEN
        SELECT COALESCE(
            jsonb_agg(public.redact_legacy_audit_json(item.value)),
            '[]'::jsonb
        )
        INTO result
        FROM jsonb_array_elements(value) AS item(value);
        RETURN result;
    END IF;
    RETURN value;
END;
$$;

CREATE OR REPLACE FUNCTION public.capture_umani_audit_log()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp
AS $$
DECLARE
    previous_row jsonb;
    current_row jsonb;
    row_id text;
BEGIN
    IF TG_OP IN ('UPDATE', 'DELETE') THEN
        previous_row := public.redact_legacy_audit_json(
            to_jsonb(OLD)
                - ARRAY['password', 'password_hash', 'access_token', 'refresh_token']
        );
    END IF;
    IF TG_OP IN ('INSERT', 'UPDATE') THEN
        current_row := public.redact_legacy_audit_json(
            to_jsonb(NEW)
                - ARRAY['password', 'password_hash', 'access_token', 'refresh_token']
        );
    END IF;

    row_id := COALESCE(
        current_row ->> 'id',
        previous_row ->> 'id',
        current_row ->> 'user_id',
        previous_row ->> 'user_id'
    );

    INSERT INTO public.audit_logs (
        actor_user_id,
        action,
        table_name,
        record_id,
        old_values,
        new_values
    )
    VALUES (
        auth.uid(),
        TG_OP,
        TG_TABLE_NAME,
        row_id,
        previous_row,
        current_row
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
        'farmer_profiles',
        'buyer_profiles',
        'buyer_offers',
        'comparisons',
        'comparison_results'
    ]
    LOOP
        EXECUTE format(
            'DROP TRIGGER IF EXISTS umani_audit_log_changes ON public.%I',
            table_name
        );
        EXECUTE format(
            'CREATE TRIGGER umani_audit_log_changes '
            'AFTER INSERT OR UPDATE OR DELETE ON public.%I '
            'FOR EACH ROW EXECUTE FUNCTION public.capture_umani_audit_log()',
            table_name
        );
    END LOOP;
END
$$;

CREATE OR REPLACE FUNCTION public.auditor_read_records(dataset_name text)
RETURNS SETOF jsonb
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = pg_catalog, public, pg_temp
AS $$
DECLARE
    required_permission text;
BEGIN
    required_permission := CASE dataset_name
        WHEN 'farmer_records' THEN 'audit.farmer_records.read'
        WHEN 'buyer_records' THEN 'audit.buyer_records.read'
        WHEN 'buyer_offers' THEN 'audit.buyer_offers.read'
        WHEN 'comparisons' THEN 'audit.comparisons.read'
        WHEN 'comparison_results' THEN 'audit.comparisons.read'
        WHEN 'audit_logs' THEN 'audit.logs.read'
        ELSE NULL
    END;

    IF required_permission IS NULL THEN
        RAISE EXCEPTION 'Unsupported auditor dataset.'
            USING ERRCODE = '22023';
    END IF;
    IF NOT public.has_active_account()
       OR NOT public.has_permission(required_permission) THEN
        RAISE EXCEPTION 'Insufficient permission to read this dataset.'
            USING ERRCODE = '42501';
    END IF;

    CASE dataset_name
        WHEN 'farmer_records' THEN
            RETURN QUERY
            SELECT jsonb_build_object(
                'user_id', fp.user_id,
                'created_at', fp.created_at
            )
            FROM public.farmer_profiles fp;
        WHEN 'buyer_records' THEN
            RETURN QUERY
            SELECT jsonb_build_object(
                'id', bp.id,
                'user_id', bp.user_id,
                'business_name', bp.business_name,
                'business_type', bp.business_type,
                'verification_status', bp.verification_status,
                'is_active', bp.is_active,
                'geocoding_status', bp.geocoding_status
            )
            FROM public.buyer_profiles bp;
        WHEN 'buyer_offers' THEN
            RETURN QUERY
            SELECT jsonb_build_object(
                'id', bo.id,
                'buyer_id', bo.buyer_id,
                'verification_status', bo.verification_status,
                'is_current', bo.is_current,
                'submitted_at', bo.submitted_at,
                'updated_at', bo.updated_at
            )
            FROM public.buyer_offers bo;
        WHEN 'comparisons' THEN
            RETURN QUERY
            SELECT jsonb_build_object(
                'id', c.id,
                'farmer_id', c.farmer_id,
                'crop', c.crop,
                'quantity_kg', c.quantity_kg,
                'created_at', c.created_at,
                'top_buyer_id', c.top_buyer_id,
                'top_buyer_name', c.top_buyer_name
            )
            FROM public.comparisons c;
        WHEN 'comparison_results' THEN
            RETURN QUERY
            SELECT jsonb_build_object(
                'comparison_id', cr.comparison_id,
                'buyer_id', cr.buyer_id,
                'offer_id', cr.offer_id,
                'rank', cr.rank,
                'score', cr.score
            )
            FROM public.comparison_results cr;
        WHEN 'audit_logs' THEN
            RETURN QUERY
            SELECT jsonb_set(
                jsonb_set(
                    to_jsonb(al),
                    '{old_values}',
                    COALESCE(
                        public.redact_legacy_audit_json(al.old_values),
                        'null'::jsonb
                    ),
                    TRUE
                ),
                '{new_values}',
                COALESCE(
                    public.redact_legacy_audit_json(al.new_values),
                    'null'::jsonb
                ),
                TRUE
            )
            FROM public.audit_logs al;
    END CASE;
END;
$$;

GRANT EXECUTE ON FUNCTION public.auditor_read_records(text) TO authenticated;
REVOKE ALL ON FUNCTION public.auditor_read_records(text) FROM PUBLIC, anon;

NOTIFY pgrst, 'reload schema';
