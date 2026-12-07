ALTER TABLE public.farmer_profiles
    ADD COLUMN IF NOT EXISTS latitude DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS longitude DOUBLE PRECISION,
    ADD COLUMN IF NOT EXISTS geocoding_status TEXT NOT NULL DEFAULT 'pending';

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'public.farmer_profiles'::regclass
          AND conname = 'farmer_profiles_geocoding_status_check'
    ) THEN
        ALTER TABLE public.farmer_profiles
            ADD CONSTRAINT farmer_profiles_geocoding_status_check
            CHECK (
                geocoding_status IN (
                    'pending',
                    'success',
                    'failed',
                    'needs_review'
                )
            );
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'public.farmer_profiles'::regclass
          AND conname = 'farmer_profiles_latitude_range_check'
    ) THEN
        ALTER TABLE public.farmer_profiles
            ADD CONSTRAINT farmer_profiles_latitude_range_check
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

    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'public.farmer_profiles'::regclass
          AND conname = 'farmer_profiles_longitude_range_check'
    ) THEN
        ALTER TABLE public.farmer_profiles
            ADD CONSTRAINT farmer_profiles_longitude_range_check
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

    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conrelid = 'public.farmer_profiles'::regclass
          AND conname = 'farmer_profiles_coordinate_pair_check'
    ) THEN
        ALTER TABLE public.farmer_profiles
            ADD CONSTRAINT farmer_profiles_coordinate_pair_check
            CHECK (
                (latitude IS NULL AND longitude IS NULL)
                OR (latitude IS NOT NULL AND longitude IS NOT NULL)
            );
    END IF;
END
$$;

CREATE OR REPLACE FUNCTION public.invalidate_farmer_coordinates_on_location_change()
RETURNS TRIGGER
LANGUAGE plpgsql
SET search_path = pg_catalog
AS $function$
BEGIN
    IF NEW.location IS DISTINCT FROM OLD.location THEN
        NEW.latitude := NULL;
        NEW.longitude := NULL;
        NEW.geocoding_status := 'pending';
    END IF;

    RETURN NEW;
END;
$function$;

DROP TRIGGER IF EXISTS farmer_location_change_invalidate_coordinates
    ON public.farmer_profiles;

CREATE TRIGGER farmer_location_change_invalidate_coordinates
BEFORE UPDATE OF location ON public.farmer_profiles
FOR EACH ROW
EXECUTE FUNCTION public.invalidate_farmer_coordinates_on_location_change();
