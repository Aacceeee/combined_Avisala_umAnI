DO $$
BEGIN
    IF to_regclass('public.buyer_profiles') IS NULL THEN
        RAISE EXCEPTION
            'The buyer_profiles table must exist before applying S7.';
    END IF;
END
$$;

ALTER TABLE public.buyer_profiles
    ADD COLUMN IF NOT EXISTS contact_number_encrypted text,
    ADD COLUMN IF NOT EXISTS contact_number_key_id text,
    ADD COLUMN IF NOT EXISTS contact_number_encryption_status text
        NOT NULL DEFAULT 'plaintext_pending';

ALTER TABLE public.buyer_profiles
    DROP CONSTRAINT IF EXISTS buyer_profiles_contact_number_status_check;

ALTER TABLE public.buyer_profiles
    ADD CONSTRAINT buyer_profiles_contact_number_status_check
    CHECK (
        contact_number_encryption_status IN (
            'plaintext_pending',
            'encrypted',
            'migration_failed'
        )
    );

CREATE INDEX IF NOT EXISTS buyer_profiles_contact_encryption_status_idx
    ON public.buyer_profiles(contact_number_encryption_status);

CREATE OR REPLACE FUNCTION public.get_own_buyer_contact()
RETURNS TABLE (
    contact_number_encrypted text,
    contact_number_key_id text,
    contact_number_encryption_status text
)
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF auth.uid() IS NULL
       OR NOT public.has_permission('buyer.profile:read_own') THEN
        RAISE EXCEPTION 'This operation is not permitted for the current role.'
            USING ERRCODE = '42501';
    END IF;

    RETURN QUERY
    SELECT
        bp.contact_number_encrypted,
        bp.contact_number_key_id,
        bp.contact_number_encryption_status
    FROM public.buyer_profiles bp
    WHERE bp.user_id = auth.uid()
      AND bp.contact_number_encryption_status = 'encrypted';
END;
$$;

CREATE OR REPLACE FUNCTION public.update_own_buyer_contact(
    new_contact_number_encrypted text,
    new_contact_number_key_id text
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    profile_id uuid;
BEGIN
    IF auth.uid() IS NULL
       OR NOT public.has_permission('buyer.profile:update_own') THEN
        RAISE EXCEPTION 'This operation is not permitted for the current role.'
            USING ERRCODE = '42501';
    END IF;
    IF NULLIF(BTRIM(new_contact_number_encrypted), '') IS NULL
       OR NULLIF(BTRIM(new_contact_number_key_id), '') IS NULL THEN
        RAISE EXCEPTION 'Encrypted contact number fields are required.'
            USING ERRCODE = '22023';
    END IF;
    IF left(new_contact_number_encrypted, 7) <> 'fernet:' THEN
        RAISE EXCEPTION 'The contact number must be supplied as a Fernet token.'
            USING ERRCODE = '22023';
    END IF;

    UPDATE public.buyer_profiles
    SET contact_number_encrypted = new_contact_number_encrypted,
        contact_number_key_id = new_contact_number_key_id,
        contact_number_encryption_status = 'encrypted',
        updated_at = statement_timestamp()
    WHERE user_id = auth.uid()
    RETURNING id INTO profile_id;

    RETURN profile_id IS NOT NULL;
END;
$$;

CREATE OR REPLACE FUNCTION public.get_authorized_buyer_contact(
    target_buyer_profile_id uuid
)
RETURNS TABLE (
    contact_number_encrypted text,
    contact_number_key_id text,
    contact_number_encryption_status text
)
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    profile_owner uuid;
BEGIN
    IF auth.uid() IS NULL THEN
        RAISE EXCEPTION 'Authentication required.'
            USING ERRCODE = '42501';
    END IF;
    IF target_buyer_profile_id IS NULL THEN
        RAISE EXCEPTION 'A buyer profile ID is required.'
            USING ERRCODE = '22023';
    END IF;

    SELECT bp.user_id
    INTO profile_owner
    FROM public.buyer_profiles bp
    WHERE bp.id = target_buyer_profile_id;

    IF NOT (
        profile_owner = auth.uid()
        OR public.has_permission('admin.buyer_records:read')
        OR public.has_permission('marketplace.buyer:read')
    ) THEN
        RAISE EXCEPTION 'This operation is not permitted for the current role.'
            USING ERRCODE = '42501';
    END IF;

    RETURN QUERY
    SELECT
        bp.contact_number_encrypted,
        bp.contact_number_key_id,
        bp.contact_number_encryption_status
    FROM public.buyer_profiles bp
    WHERE bp.id = target_buyer_profile_id
      AND bp.contact_number_encryption_status = 'encrypted';
END;
$$;

CREATE OR REPLACE FUNCTION public.update_authorized_buyer_contact(
    target_buyer_profile_id uuid,
    new_contact_number_encrypted text,
    new_contact_number_key_id text
)
RETURNS boolean
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    profile_id uuid;
BEGIN
    IF auth.uid() IS NULL
       OR NOT public.has_permission('admin.buyer_records:update') THEN
        RAISE EXCEPTION 'This operation is not permitted for the current role.'
            USING ERRCODE = '42501';
    END IF;
    IF target_buyer_profile_id IS NULL
       OR NULLIF(BTRIM(new_contact_number_encrypted), '') IS NULL
       OR NULLIF(BTRIM(new_contact_number_key_id), '') IS NULL THEN
        RAISE EXCEPTION 'Encrypted buyer contact fields are required.'
            USING ERRCODE = '22023';
    END IF;
    IF left(new_contact_number_encrypted, 7) <> 'fernet:' THEN
        RAISE EXCEPTION 'The contact number must be supplied as a Fernet token.'
            USING ERRCODE = '22023';
    END IF;

    UPDATE public.buyer_profiles
    SET contact_number_encrypted = new_contact_number_encrypted,
        contact_number_key_id = new_contact_number_key_id,
        contact_number_encryption_status = 'encrypted',
        updated_at = statement_timestamp()
    WHERE id = target_buyer_profile_id
    RETURNING id INTO profile_id;

    RETURN profile_id IS NOT NULL;
END;
$$;

UPDATE public.comparisons
SET buyer_results = (
    SELECT jsonb_agg(item.value - 'phone_number')
    FROM jsonb_array_elements(
        CASE
            WHEN jsonb_typeof(buyer_results) = 'array' THEN buyer_results
            ELSE '[]'::jsonb
        END
    ) AS item(value)
)
WHERE jsonb_typeof(buyer_results) = 'array';

REVOKE UPDATE (
    contact_number
) ON TABLE public.buyer_profiles FROM PUBLIC, anon, authenticated;

REVOKE SELECT (
    contact_number
) ON TABLE public.buyer_profiles FROM PUBLIC, anon, authenticated;

REVOKE SELECT (
    contact_number_encrypted,
    contact_number_key_id,
    contact_number_encryption_status
) ON TABLE public.buyer_profiles FROM PUBLIC, anon, authenticated;

REVOKE ALL ON FUNCTION public.get_own_buyer_contact()
FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.get_own_buyer_contact()
TO authenticated;

REVOKE ALL ON FUNCTION public.update_own_buyer_contact(text, text)
FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.update_own_buyer_contact(text, text)
TO authenticated;

REVOKE ALL ON FUNCTION public.get_authorized_buyer_contact(uuid)
FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.get_authorized_buyer_contact(uuid)
TO authenticated;

REVOKE ALL ON FUNCTION public.update_authorized_buyer_contact(
    uuid, text, text
) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.update_authorized_buyer_contact(
    uuid, text, text
) TO authenticated;

CREATE OR REPLACE FUNCTION public.admin_list_buyers()
RETURNS TABLE (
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
    submitted_at timestamptz,
    status_note text
)
LANGUAGE plpgsql
STABLE
SECURITY DEFINER
SET search_path = ''
AS $$
BEGIN
    IF auth.uid() IS NULL
       OR NOT public.has_permission('admin.buyer_records:read')
       OR NOT public.has_permission('admin.buyer_offers:read') THEN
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
        '[REDACTED]'::text,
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
    FROM public.buyer_profiles bp
    JOIN auth.users u ON u.id = bp.user_id
    LEFT JOIN public.buyer_offers bo
        ON bo.buyer_id = bp.id
       AND bo.is_current IS TRUE
    ORDER BY bp.created_at DESC;
END;
$$;

REVOKE ALL ON FUNCTION public.admin_list_buyers() FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.admin_list_buyers() TO authenticated;

NOTIFY pgrst, 'reload schema';
