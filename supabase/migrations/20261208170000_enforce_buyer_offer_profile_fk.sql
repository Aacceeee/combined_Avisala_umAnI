DO $$
DECLARE
    buyer_id_attnum smallint;
    buyer_profile_id_attnum smallint;
    existing_foreign_key record;
BEGIN
    IF to_regclass('public.buyer_profiles') IS NULL
       OR to_regclass('public.buyer_offers') IS NULL THEN
        RAISE EXCEPTION
            'buyer_profiles and buyer_offers must exist before applying this migration';
    END IF;

    SELECT attnum
    INTO buyer_id_attnum
    FROM pg_attribute
    WHERE attrelid = 'public.buyer_offers'::regclass
      AND attname = 'buyer_id'
      AND NOT attisdropped;

    SELECT attnum
    INTO buyer_profile_id_attnum
    FROM pg_attribute
    WHERE attrelid = 'public.buyer_profiles'::regclass
      AND attname = 'id'
      AND NOT attisdropped;

    IF buyer_id_attnum IS NULL OR buyer_profile_id_attnum IS NULL THEN
        RAISE EXCEPTION
            'buyer_offers.buyer_id and buyer_profiles.id must exist before applying this migration';
    END IF;

    SELECT conname, convalidated
    INTO existing_foreign_key
    FROM pg_constraint
    WHERE conrelid = 'public.buyer_offers'::regclass
      AND contype = 'f'
      AND confrelid = 'public.buyer_profiles'::regclass
      AND conkey = ARRAY[buyer_id_attnum]::smallint[]
      AND confkey = ARRAY[buyer_profile_id_attnum]::smallint[]
    LIMIT 1;

    IF FOUND THEN
        IF NOT existing_foreign_key.convalidated THEN
            EXECUTE format(
                'ALTER TABLE public.buyer_offers VALIDATE CONSTRAINT %I',
                existing_foreign_key.conname
            );
        END IF;
    ELSE
        ALTER TABLE public.buyer_offers
            ADD CONSTRAINT buyer_offers_buyer_profile_id_fkey
            FOREIGN KEY (buyer_id)
            REFERENCES public.buyer_profiles(id)
            NOT VALID;

        ALTER TABLE public.buyer_offers
            VALIDATE CONSTRAINT buyer_offers_buyer_profile_id_fkey;
    END IF;
END
$$;
