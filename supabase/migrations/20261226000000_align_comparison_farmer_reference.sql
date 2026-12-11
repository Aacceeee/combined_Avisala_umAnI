DO $$
DECLARE
    farmer_user_id_attnum smallint;
BEGIN
    IF to_regclass('public.comparisons') IS NULL
       OR to_regclass('public.farmer_profiles') IS NULL THEN
        RAISE EXCEPTION
            'Comparison and farmer profile tables must exist before repairing the comparison foreign key.';
    END IF;

    SELECT attnum
    INTO farmer_user_id_attnum
    FROM pg_attribute
    WHERE attrelid = 'public.farmer_profiles'::regclass
      AND attname = 'user_id'
      AND NOT attisdropped;

    IF farmer_user_id_attnum IS NULL THEN
        RAISE EXCEPTION
            'The farmer_profiles.user_id column is required.';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'public.farmer_profiles'::regclass
          AND contype IN ('p', 'u')
          AND array_length(conkey, 1) = 1
          AND conkey[1] = farmer_user_id_attnum
    ) THEN
        RAISE EXCEPTION
            'farmer_profiles.user_id must be unique before it can be referenced by comparisons.';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM public.comparisons AS comparison
        LEFT JOIN public.farmer_profiles AS farmer
            ON farmer.user_id = comparison.farmer_id
        WHERE farmer.user_id IS NULL
    ) THEN
        RAISE EXCEPTION
            'Existing comparison rows do not reference farmer_profiles.user_id; resolve those rows before changing the foreign key.';
    END IF;
END
$$;

ALTER TABLE public.comparisons
    DROP CONSTRAINT IF EXISTS comparisons_farmer_id_fkey;

ALTER TABLE public.comparisons
    ADD CONSTRAINT comparisons_farmer_id_fkey
    FOREIGN KEY (farmer_id)
    REFERENCES public.farmer_profiles(user_id)
    ON DELETE CASCADE;
