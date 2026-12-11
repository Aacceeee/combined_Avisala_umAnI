BEGIN;

DROP FUNCTION public.admin_list_buyers();

CREATE FUNCTION public.admin_list_buyers()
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
    status_note text,
    geocoding_status text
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
        bo.status_note,
        bp.geocoding_status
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

COMMIT;
