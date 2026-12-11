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
    can_read_as_admin boolean;
    can_read_marketplace boolean;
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

    IF profile_owner IS NULL THEN
        RAISE EXCEPTION 'The buyer profile was not found.'
            USING ERRCODE = '42501';
    END IF;

    can_read_as_admin := COALESCE(
        public.has_permission('admin.buyer_records:read'),
        FALSE
    );
    can_read_marketplace := COALESCE(
        public.has_permission('marketplace.buyer:read'),
        FALSE
    );

    IF profile_owner <> auth.uid() AND NOT can_read_as_admin THEN
        IF NOT can_read_marketplace OR NOT EXISTS (
            SELECT 1
            FROM public.buyer_profiles bp
            JOIN public.profiles p ON p.id = bp.user_id
            JOIN public.buyer_offers offer ON offer.buyer_id = bp.id
            WHERE bp.id = target_buyer_profile_id
              AND p.role = 'buyer'
              AND bp.verification_status = 'Verified'
              AND bp.is_active IS TRUE
              AND offer.verification_status = 'Verified'
              AND offer.is_current IS TRUE
              AND offer.archived_at IS NULL
        ) THEN
            RAISE EXCEPTION 'This operation is not permitted for the current role.'
                USING ERRCODE = '42501';
        END IF;
    END IF;

    IF profile_owner = auth.uid()
       AND NOT COALESCE(
           public.has_permission('buyer.profile:read_own'),
           FALSE
       )
       AND NOT can_read_as_admin
       AND NOT can_read_marketplace THEN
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

REVOKE ALL ON FUNCTION public.get_authorized_buyer_contact(uuid)
    FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.get_authorized_buyer_contact(uuid)
    TO authenticated;

CREATE OR REPLACE FUNCTION public.submit_buyer_offer_with_contact(
    new_price numeric,
    new_max_quantity numeric,
    new_payment_method text,
    new_requirements text,
    new_contact_number_encrypted text,
    new_contact_number_key_id text
)
RETURNS uuid
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $$
DECLARE
    target_buyer_profile_id uuid;
    current_offer_id uuid;
    new_offer_id uuid;
BEGIN
    IF auth.uid() IS NULL THEN
        RAISE EXCEPTION 'Authentication required.'
            USING ERRCODE = '42501';
    END IF;
    IF NOT COALESCE(
        public.has_permission('buyer.profile:update_own'),
        FALSE
    ) THEN
        RAISE EXCEPTION 'This operation is not permitted for the current role.'
            USING ERRCODE = '42501';
    END IF;
    IF NULLIF(BTRIM(new_contact_number_encrypted), '') IS NULL
       OR left(new_contact_number_encrypted, 7) <> 'fernet:'
       OR NULLIF(BTRIM(new_contact_number_key_id), '') IS NULL
       OR new_contact_number_key_id !~ '^[A-Za-z0-9_-]{1,64}$' THEN
        RAISE EXCEPTION 'The encrypted contact number is invalid.'
            USING ERRCODE = '22023';
    END IF;

    SELECT bp.id
    INTO target_buyer_profile_id
    FROM public.buyer_profiles bp
    JOIN public.profiles p ON p.id = bp.user_id
    WHERE bp.user_id = auth.uid()
      AND p.role = 'buyer'
      AND bp.verification_status = 'Verified'
      AND bp.is_active IS TRUE
    FOR UPDATE OF bp;

    IF target_buyer_profile_id IS NULL THEN
        RAISE EXCEPTION 'Only verified and active buyers can submit offers.'
            USING ERRCODE = '42501';
    END IF;

    SELECT offer.id
    INTO current_offer_id
    FROM public.buyer_offers offer
    WHERE offer.buyer_id = target_buyer_profile_id
      AND offer.is_current IS TRUE
      AND offer.archived_at IS NULL
    FOR UPDATE;

    IF current_offer_id IS NULL THEN
        IF NOT COALESCE(
            public.has_permission('buyer.offer:create_own'),
            FALSE
        ) THEN
            RAISE EXCEPTION 'This operation is not permitted for the current role.'
                USING ERRCODE = '42501';
        END IF;
    ELSIF NOT COALESCE(
        public.has_permission('buyer.offer:update_own'),
        FALSE
    ) THEN
        RAISE EXCEPTION 'This operation is not permitted for the current role.'
            USING ERRCODE = '42501';
    END IF;

    new_offer_id := public.submit_buyer_offer(
        new_price,
        new_max_quantity,
        new_payment_method,
        new_requirements
    );

    UPDATE public.buyer_profiles
    SET contact_number_encrypted = new_contact_number_encrypted,
        contact_number_key_id = new_contact_number_key_id,
        contact_number_encryption_status = 'encrypted',
        updated_at = statement_timestamp()
    WHERE id = target_buyer_profile_id
      AND user_id = auth.uid();

    IF NOT FOUND THEN
        RAISE EXCEPTION 'The buyer contact number was not saved.'
            USING ERRCODE = 'P0002';
    END IF;

    RETURN new_offer_id;
END;
$$;

REVOKE ALL ON FUNCTION public.submit_buyer_offer_with_contact(
    numeric, numeric, text, text, text, text
) FROM PUBLIC, anon;
GRANT EXECUTE ON FUNCTION public.submit_buyer_offer_with_contact(
    numeric, numeric, text, text, text, text
) TO authenticated;

NOTIFY pgrst, 'reload schema';
