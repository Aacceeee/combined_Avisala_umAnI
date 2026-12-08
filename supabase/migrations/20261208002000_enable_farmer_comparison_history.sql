GRANT USAGE ON SCHEMA public TO authenticated;
GRANT SELECT, INSERT ON TABLE public.comparisons TO authenticated;
GRANT SELECT, INSERT ON TABLE public.comparison_results TO authenticated;

ALTER TABLE public.comparisons ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.comparisons
    ALTER COLUMN created_at SET DEFAULT now();
ALTER TABLE public.comparisons
    ADD COLUMN IF NOT EXISTS top_buyer_id text,
    ADD COLUMN IF NOT EXISTS top_buyer_name text,
    ADD COLUMN IF NOT EXISTS distance_km double precision,
    ADD COLUMN IF NOT EXISTS origin_latitude double precision,
    ADD COLUMN IF NOT EXISTS origin_longitude double precision,
    ADD COLUMN IF NOT EXISTS buyer_results jsonb;
ALTER TABLE public.comparison_results ENABLE ROW LEVEL SECURITY;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'comparisons'
          AND policyname = 'comparisons_farmer_select_own'
    ) THEN
        CREATE POLICY comparisons_farmer_select_own
            ON public.comparisons
            AS PERMISSIVE
            FOR SELECT
            TO authenticated
            USING (farmer_id::text = (SELECT auth.uid()::text));
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'comparisons'
          AND policyname = 'comparisons_farmer_insert_own'
    ) THEN
        CREATE POLICY comparisons_farmer_insert_own
            ON public.comparisons
            AS PERMISSIVE
            FOR INSERT
            TO authenticated
            WITH CHECK (farmer_id::text = (SELECT auth.uid()::text));
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'comparisons'
          AND policyname = 'comparisons_farmer_scope_select'
    ) THEN
        CREATE POLICY comparisons_farmer_scope_select
            ON public.comparisons
            AS RESTRICTIVE
            FOR SELECT
            TO authenticated
            USING (farmer_id::text = (SELECT auth.uid()::text));
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'comparisons'
          AND policyname = 'comparisons_farmer_scope_insert'
    ) THEN
        CREATE POLICY comparisons_farmer_scope_insert
            ON public.comparisons
            AS RESTRICTIVE
            FOR INSERT
            TO authenticated
            WITH CHECK (farmer_id::text = (SELECT auth.uid()::text));
    END IF;
END
$$;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'comparison_results'
          AND policyname = 'comparison_results_farmer_select_own'
    ) THEN
        CREATE POLICY comparison_results_farmer_select_own
            ON public.comparison_results
            AS PERMISSIVE
            FOR SELECT
            TO authenticated
            USING (
                EXISTS (
                    SELECT 1
                    FROM public.comparisons
                    WHERE comparisons.id = comparison_results.comparison_id
                      AND comparisons.farmer_id::text =
                          (SELECT auth.uid()::text)
                )
            );
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'comparison_results'
          AND policyname = 'comparison_results_farmer_insert_own'
    ) THEN
        CREATE POLICY comparison_results_farmer_insert_own
            ON public.comparison_results
            AS PERMISSIVE
            FOR INSERT
            TO authenticated
            WITH CHECK (
                EXISTS (
                    SELECT 1
                    FROM public.comparisons
                    WHERE comparisons.id = comparison_results.comparison_id
                      AND comparisons.farmer_id::text =
                          (SELECT auth.uid()::text)
                )
            );
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'comparison_results'
          AND policyname = 'comparison_results_farmer_scope_select'
    ) THEN
        CREATE POLICY comparison_results_farmer_scope_select
            ON public.comparison_results
            AS RESTRICTIVE
            FOR SELECT
            TO authenticated
            USING (
                EXISTS (
                    SELECT 1
                    FROM public.comparisons
                    WHERE comparisons.id = comparison_results.comparison_id
                      AND comparisons.farmer_id::text =
                          (SELECT auth.uid()::text)
                )
            );
    END IF;

    IF NOT EXISTS (
        SELECT 1
        FROM pg_policies
        WHERE schemaname = 'public'
          AND tablename = 'comparison_results'
          AND policyname = 'comparison_results_farmer_scope_insert'
    ) THEN
        CREATE POLICY comparison_results_farmer_scope_insert
            ON public.comparison_results
            AS RESTRICTIVE
            FOR INSERT
            TO authenticated
            WITH CHECK (
                EXISTS (
                    SELECT 1
                    FROM public.comparisons
                    WHERE comparisons.id = comparison_results.comparison_id
                      AND comparisons.farmer_id::text =
                          (SELECT auth.uid()::text)
                )
            );
    END IF;
END
$$;

NOTIFY pgrst, 'reload schema';
