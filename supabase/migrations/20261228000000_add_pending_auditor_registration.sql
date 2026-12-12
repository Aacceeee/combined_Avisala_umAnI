CREATE TABLE IF NOT EXISTS public.auditor_access_requests (
    user_id uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email text NOT NULL,
    username text NOT NULL,
    full_name text NOT NULL,
    status text NOT NULL DEFAULT 'pending'
        CHECK (status IN ('pending', 'approved')),
    created_at timestamptz NOT NULL DEFAULT now(),
    reviewed_at timestamptz,
    reviewed_by uuid REFERENCES auth.users(id) ON DELETE SET NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS auditor_access_requests_username_lower_key
    ON public.auditor_access_requests (lower(username));

ALTER TABLE public.auditor_access_requests ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON TABLE public.auditor_access_requests FROM PUBLIC, anon, authenticated;

CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
    selected_role text;
    entered_username text;
    entered_full_name text;
BEGIN
    selected_role := NEW.raw_user_meta_data ->> 'role';
    entered_username := NULLIF(
        BTRIM(NEW.raw_user_meta_data ->> 'username'), ''
    );
    entered_full_name := NULLIF(
        BTRIM(NEW.raw_user_meta_data ->> 'full_name'), ''
    );

    IF selected_role IS NULL OR selected_role NOT IN (
        'farmer',
        'buyer',
        'auditor_request'
    ) THEN
        RAISE EXCEPTION 'Invalid registration role.';
    END IF;
    IF entered_username IS NULL OR entered_full_name IS NULL THEN
        RAISE EXCEPTION 'Username and full name are required.';
    END IF;

    IF selected_role = 'auditor_request' THEN
        IF EXISTS (
            SELECT 1
            FROM public.profiles profile
            WHERE lower(profile.username) = lower(entered_username)
        ) THEN
            RAISE EXCEPTION 'Username is already in use.'
                USING ERRCODE = '23505';
        END IF;
        INSERT INTO public.auditor_access_requests (
            user_id,
            email,
            username,
            full_name
        )
        VALUES (
            NEW.id,
            NEW.email,
            entered_username,
            entered_full_name
        );
        RETURN NEW;
    END IF;

    INSERT INTO public.profiles (id, username, full_name, role)
    VALUES (NEW.id, entered_username, entered_full_name, selected_role);

    IF selected_role = 'farmer' THEN
        INSERT INTO public.farmer_profiles (user_id, phone_number, location)
        VALUES (
            NEW.id,
            NULLIF(BTRIM(NEW.raw_user_meta_data ->> 'phone_number'), ''),
            NULLIF(BTRIM(NEW.raw_user_meta_data ->> 'location'), '')
        );
    ELSE
        INSERT INTO public.buyer_profiles (
            user_id,
            business_name,
            business_type,
            address,
            contact_number
        )
        VALUES (
            NEW.id,
            NULLIF(BTRIM(NEW.raw_user_meta_data ->> 'business_name'), ''),
            NULLIF(BTRIM(NEW.raw_user_meta_data ->> 'business_type'), ''),
            NULLIF(BTRIM(NEW.raw_user_meta_data ->> 'address'), ''),
            NULL
        );
    END IF;

    RETURN NEW;
END;
$function$;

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
    FROM selected_role
    UNION ALL
    SELECT 'auditor_pending'::text, false
    WHERE NOT EXISTS (SELECT 1 FROM selected_role)
      AND EXISTS (
          SELECT 1
          FROM public.auditor_access_requests request
          WHERE request.user_id = auth.uid()
            AND request.status = 'pending'
      );
$$;

CREATE OR REPLACE FUNCTION public.admin_list_user_access()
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
    SELECT p.id,
        u.email::text,
        p.username,
        p.full_name,
        p.is_active,
        COALESCE(
            array_agg(ur.role_key ORDER BY ur.role_key)
                FILTER (WHERE ur.role_key IS NOT NULL),
            ARRAY[]::text[]
        ),
        CASE
            WHEN EXISTS (
                SELECT 1
                FROM public.user_roles buyer_role
                WHERE buyer_role.user_id = p.id
                  AND buyer_role.role_key = 'buyer'
            ) THEN (
                SELECT buyer.verification_status::text
                FROM public.buyer_profiles buyer
                WHERE buyer.user_id = p.id
                LIMIT 1
            )
            ELSE NULL::text
        END
    FROM public.profiles p
    JOIN auth.users u ON u.id = p.id
    LEFT JOIN public.user_roles ur ON ur.user_id = p.id
    GROUP BY p.id, u.email, p.username, p.full_name, p.is_active
    ORDER BY p.created_at DESC;

    RETURN QUERY
    SELECT request.user_id,
        request.email,
        request.username,
        request.full_name,
        false,
        ARRAY['auditor_pending']::text[],
        NULL::text
    FROM public.auditor_access_requests request
    WHERE request.status = 'pending'
    ORDER BY request.created_at DESC;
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

    -- Create the schema-compatible baseline profile, then atomically replace its role.
    INSERT INTO public.profiles (id, username, full_name, role)
    VALUES (
        target_user_id,
        request_record.username,
        request_record.full_name,
        'farmer'
    );
    INSERT INTO public.farmer_profiles (user_id, phone_number, location)
    VALUES (target_user_id, NULL, NULL);

    PERFORM public.admin_assign_user_role(target_user_id, 'auditor');

    UPDATE public.auditor_access_requests
    SET status = 'approved',
        reviewed_at = now(),
        reviewed_by = auth.uid()
    WHERE user_id = target_user_id;
END;
$$;

REVOKE ALL ON FUNCTION public.admin_approve_auditor_request(uuid)
    FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.admin_approve_auditor_request(uuid)
    TO authenticated;
