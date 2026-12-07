-- Safe migration for buyer_profiles geocoding columns
-- This migration is idempotent and handles existing schema gracefully

-- 1. Add columns if they don't exist (safe with IF NOT EXISTS)
ALTER TABLE public.buyer_profiles
    ADD COLUMN IF NOT EXISTS latitude DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS longitude DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS geocoding_status TEXT;

-- 2. Backfill geocoding_status for existing rows
-- If latitude/longitude exist but geocoding_status is NULL, infer status
UPDATE public.buyer_profiles
SET geocoding_status = CASE
    WHEN latitude IS NOT NULL AND longitude IS NOT NULL THEN 'success'
    ELSE 'pending'
END
WHERE geocoding_status IS NULL;

-- 3. Set default for new rows and make NOT NULL (after backfill)
ALTER TABLE public.buyer_profiles
    ALTER COLUMN geocoding_status SET DEFAULT 'pending',
    ALTER COLUMN geocoding_status SET NOT NULL;

-- 4. Add check constraint for geocoding_status values (idempotent)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'public.buyer_profiles'::regclass
          AND conname = 'buyer_profiles_geocoding_status_check'
    ) THEN
        ALTER TABLE public.buyer_profiles
            ADD CONSTRAINT buyer_profiles_geocoding_status_check
            CHECK (
                geocoding_status IN (
                    'pending',
                    'success',
                    'failed',
                    'needs_review'
                )
            );
    END IF;
END
$$;

-- 5. Add latitude range check (idempotent)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'public.buyer_profiles'::regclass
          AND conname = 'buyer_profiles_latitude_range_check'
    ) THEN
        ALTER TABLE public.buyer_profiles
            ADD CONSTRAINT buyer_profiles_latitude_range_check
            CHECK (
                latitude IS NULL
                OR (
                    latitude NOT IN (
                        'NaN'::DOUBLE PRECISION,
                        'Infinity'::DOUBLE PRECISION,
                        '-Infinity'::DOUBLE PRECISION
                    )
                    AND latitude BETWEEN -90 AND 90
                )
            );
    END IF;
END
$$;

-- 6. Add longitude range check (idempotent)
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'public.buyer_profiles'::regclass
          AND conname = 'buyer_profiles_longitude_range_check'
    ) THEN
        ALTER TABLE public.buyer_profiles
            ADD CONSTRAINT buyer_profiles_longitude_range_check
            CHECK (
                longitude IS NULL
                OR (
                    longitude NOT IN (
                        'NaN'::DOUBLE PRECISION,
                        'Infinity'::DOUBLE PRECISION,
                        '-Infinity'::DOUBLE PRECISION
                    )
                    AND longitude BETWEEN -180 AND 180
                )
            );
    END IF;
END
$$;

-- 7. Add coordinate pair check (idempotent) - both NULL or both valid
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'public.buyer_profiles'::regclass
          AND conname = 'buyer_profiles_coordinate_pair_check'
    ) THEN
        ALTER TABLE public.buyer_profiles
            ADD CONSTRAINT buyer_profiles_coordinate_pair_check
            CHECK (
                (latitude IS NULL AND longitude IS NULL)
                OR (latitude IS NOT NULL AND longitude IS NOT NULL)
            );
    END IF;
END
$$;

-- 8. Create or replace the address-change trigger function
CREATE OR REPLACE FUNCTION public.invalidate_buyer_coordinates_on_address_change()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = pg_catalog
AS $function$
BEGIN
    IF NEW.address IS DISTINCT FROM OLD.address THEN
        NEW.latitude := NULL;
        NEW.longitude := NULL;
        NEW.geocoding_status := 'pending';
    END IF;

    RETURN NEW;
END;
$function$;

-- 9. Create the trigger (drop first to make idempotent)
DROP TRIGGER IF EXISTS buyer_address_change_invalidate_coordinates
    ON public.buyer_profiles;

CREATE TRIGGER buyer_address_change_invalidate_coordinates
BEFORE UPDATE OF address ON public.buyer_profiles
FOR EACH ROW
EXECUTE FUNCTION public.invalidate_buyer_coordinates_on_address_change();