DO $$
BEGIN
    IF to_regclass('public.buyer_profiles') IS NULL THEN
        RAISE EXCEPTION
            'The buyer_profiles table must exist before fixing public signup.';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'buyer_profiles'
          AND column_name = 'contact_number'
    ) THEN
        RAISE EXCEPTION
            'The buyer_profiles.contact_number column must exist before fixing public signup.';
    END IF;

    IF to_regclass('public.farmer_profiles') IS NULL THEN
        RAISE EXCEPTION
            'The farmer_profiles table must exist before fixing public signup.';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'farmer_profiles'
          AND column_name = 'phone_number'
    ) THEN
        RAISE EXCEPTION
            'The farmer_profiles.phone_number column must exist before fixing public signup.';
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM information_schema.columns
        WHERE table_schema = 'public'
          AND table_name = 'farmer_profiles'
          AND column_name = 'location'
    ) THEN
        RAISE EXCEPTION
            'The farmer_profiles.location column must exist before fixing public signup.';
    END IF;

    IF to_regprocedure('public.handle_new_user()') IS NULL THEN
        RAISE EXCEPTION
            'The public.handle_new_user() function must exist before fixing public signup.';
    END IF;
END
$$;

ALTER TABLE public.buyer_profiles
    ALTER COLUMN contact_number DROP NOT NULL;

ALTER TABLE public.farmer_profiles
    ALTER COLUMN phone_number DROP NOT NULL,
    ALTER COLUMN location DROP NOT NULL;

CREATE OR REPLACE FUNCTION public.handle_new_user()
RETURNS trigger
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = ''
AS $function$
DECLARE
    selected_role TEXT;
    entered_username TEXT;
    entered_full_name TEXT;
BEGIN
    selected_role := NEW.raw_user_meta_data ->> 'role';
    entered_username := NULLIF(
        BTRIM(NEW.raw_user_meta_data ->> 'username'), ''
    );
    entered_full_name := NULLIF(
        BTRIM(NEW.raw_user_meta_data ->> 'full_name'), ''
    );

    IF selected_role NOT IN ('farmer', 'buyer') THEN
        RAISE EXCEPTION 'Invalid registration role.';
    END IF;

    IF entered_username IS NULL OR entered_full_name IS NULL THEN
        RAISE EXCEPTION 'Username and full name are required.';
    END IF;

    INSERT INTO public.profiles (
        id,
        username,
        full_name,
        role
    )
    VALUES (
        NEW.id,
        entered_username,
        entered_full_name,
        selected_role
    );

    IF selected_role = 'farmer' THEN
        INSERT INTO public.farmer_profiles (
            user_id,
            phone_number,
            location
        )
        VALUES (
            NEW.id,
            NULLIF(BTRIM(NEW.raw_user_meta_data ->> 'phone_number'), ''),
            NULLIF(BTRIM(NEW.raw_user_meta_data ->> 'location'), '')
        );
    ELSIF selected_role = 'buyer' THEN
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

DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users;
CREATE TRIGGER on_auth_user_created
AFTER INSERT ON auth.users
FOR EACH ROW
EXECUTE FUNCTION public.handle_new_user();
