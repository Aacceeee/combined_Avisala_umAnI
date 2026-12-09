-- CORE LOGIN/LOGOUT RESTORATION ONLY: G1 -> G5 -> G3.

-- Verify project ref qkxndanevpgpednluixv in Supabase Dashboard before running.

-- S4/S5 portal CRUD is intentionally excluded because its local migration file is currently empty.

-- Run this entire script as one transaction; do not run fragments.

BEGIN;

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


DO $$
BEGIN
    IF to_regclass('public.user_roles') IS NULL
       OR to_regprocedure('public.current_user_access_status()') IS NULL
       OR to_regprocedure('public.has_active_account()') IS NULL
       OR to_regclass('public.audit_events') IS NULL
       OR to_regprocedure('public.record_login_success()') IS NULL
       OR to_regprocedure('public.record_login_failure(text)') IS NULL THEN
        RAISE EXCEPTION
            'Apply the complete G1-G4 and G5-G7 migrations before this migration.';
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS public.revoked_auth_sessions (
    user_id uuid NOT NULL REFERENCES auth.users(id) ON DELETE CASCADE,
    session_id text NOT NULL CHECK (length(session_id) BETWEEN 1 AND 128),
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz NOT NULL DEFAULT statement_timestamp(),
    PRIMARY KEY (user_id, session_id)
);

CREATE INDEX IF NOT EXISTS revoked_auth_sessions_expiry_idx
    ON public.revoked_auth_sessions (expires_at);

ALTER TABLE public.revoked_auth_sessions ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.revoked_auth_sessions
    FROM PUBLIC, anon, authenticated, service_role;

CREATE OR REPLACE FUNCTION public.revoke_current_auth_session()
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    current_user_id uuid := auth.uid();
    claims jsonb := auth.jwt();
    current_session_id text;
    expiration_text text;
    expiration_epoch numeric;
BEGIN
    IF current_user_id IS NULL THEN
        RAISE EXCEPTION 'An authenticated session is required.'
            USING ERRCODE = '28000';
    END IF;

    current_session_id := NULLIF(claims ->> 'session_id', '');
    expiration_text := claims ->> 'exp';
    IF current_session_id IS NULL
       OR length(current_session_id) > 128
       OR expiration_text IS NULL
       OR expiration_text !~ '^[0-9]+([.][0-9]+)?$' THEN
        RAISE EXCEPTION 'The current authentication session is invalid.'
            USING ERRCODE = '28000';
    END IF;

    expiration_epoch := expiration_text::numeric;
    IF expiration_epoch <= extract(epoch FROM statement_timestamp()) THEN
        RAISE EXCEPTION 'The current authentication session has expired.'
            USING ERRCODE = '28000';
    END IF;

    DELETE FROM public.revoked_auth_sessions
    WHERE expires_at <= statement_timestamp();

    INSERT INTO public.revoked_auth_sessions (
        user_id,
        session_id,
        expires_at
    )
    VALUES (
        current_user_id,
        current_session_id,
        to_timestamp(expiration_epoch::double precision)
    )
    ON CONFLICT (user_id, session_id) DO NOTHING;

    RETURN TRUE;
END;
$$;

GRANT EXECUTE ON FUNCTION public.revoke_current_auth_session() TO authenticated;
REVOKE ALL ON FUNCTION public.revoke_current_auth_session() FROM PUBLIC, anon;

CREATE OR REPLACE FUNCTION public.has_active_account()
RETURNS boolean
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
    SELECT auth.uid() IS NOT NULL
       AND NULLIF(auth.jwt() ->> 'session_id', '') IS NOT NULL
       AND NOT EXISTS (
            SELECT 1
            FROM public.revoked_auth_sessions revoked
            WHERE revoked.user_id = auth.uid()
              AND revoked.session_id = auth.jwt() ->> 'session_id'
              AND revoked.expires_at > statement_timestamp()
       )
       AND COALESCE(
            (
                SELECT access.is_active
                FROM public.current_user_access_status() AS access
                LIMIT 1
            ),
            FALSE
       );
$$;

GRANT EXECUTE ON FUNCTION public.has_active_account() TO authenticated;
REVOKE ALL ON FUNCTION public.has_active_account() FROM PUBLIC, anon;

NOTIFY pgrst, 'reload schema';


COMMIT;