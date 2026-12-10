-- =============================================================================
-- Iringa TP: house registration fields + Supabase RLS
--
-- The app keeps its existing SQLAlchemy schema. In this project the "profiles"
-- and "houses" concepts map to the EXISTING tables:
--     profiles -> users
--     houses   -> customers
-- so this migration only ADDS columns to `customers`; it does not create
-- duplicate tables.
--
-- The FastAPI startup migration (backend/app/db/migrate.py) also adds these
-- columns and backfills house numbers. This SQL file is the equivalent for a
-- Supabase project where you prefer to apply schema changes in the SQL editor
-- or through the Supabase CLI. Every statement is idempotent, and the whole
-- thing is a no-op if the tables do not exist yet (start the API once first).
--
-- Run it once in: Supabase Dashboard -> SQL Editor -> New query -> Run.
-- =============================================================================

BEGIN;

-- ---------------------------------------------------------------------------
-- 1-4. New columns, legacy backfill, unique/required house number, FK.
--      Guarded so running this before the app has created its tables is safe.
-- ---------------------------------------------------------------------------
DO $$
BEGIN
    IF to_regclass('public.customers') IS NULL THEN
        RAISE NOTICE 'customers table does not exist yet; start the API once, then re-run this migration.';
        RETURN;
    END IF;

    -- 1. New columns on customers (houses).
    ALTER TABLE public.customers
        ADD COLUMN IF NOT EXISTS house_number    VARCHAR(50),
        ADD COLUMN IF NOT EXISTS caretaker_name  VARCHAR(120),
        ADD COLUMN IF NOT EXISTS caretaker_phone VARCHAR(20),
        ADD COLUMN IF NOT EXISTS registered_by   INTEGER;

    -- 2. Grandfather existing rows: every old house gets a stable placeholder so
    --    the NOT NULL + UNIQUE rules below can be enforced without deleting data.
    UPDATE public.customers
       SET house_number = 'LEGACY-' || id
     WHERE house_number IS NULL OR btrim(house_number) = '';

    -- 3. Required + unique house number (matches the SQLAlchemy model).
    ALTER TABLE public.customers
        ALTER COLUMN house_number SET NOT NULL;

    CREATE UNIQUE INDEX IF NOT EXISTS ix_customers_house_number
        ON public.customers (house_number);

    -- 4. registered_by -> users.id. Nullable: rows registered before this feature
    --    (and the legacy backfill above) keep NULL. ON DELETE SET NULL so removing
    --    an admin account never deletes the households they registered.
    IF to_regclass('public.users') IS NOT NULL
       AND NOT EXISTS (
           SELECT 1 FROM pg_constraint WHERE conname = 'fk_customers_registered_by_users'
       ) THEN
        ALTER TABLE public.customers
            ADD CONSTRAINT fk_customers_registered_by_users
            FOREIGN KEY (registered_by) REFERENCES public.users (id)
            ON DELETE SET NULL;
    END IF;
END $$;

-- ---------------------------------------------------------------------------
-- 5. Row Level Security (defense in depth).
--
--    IMPORTANT: the FastAPI backend talks to Postgres with the project's
--    database/service credentials, which BYPASS RLS. The real authorization
--    (only admins/agents may register a house) is enforced in the API
--    (POST /admin/customers and POST /agent/customers return 403 for residents).
--    These policies only matter if the anon/authenticated Supabase keys are
--    ever used directly from a client.
-- ---------------------------------------------------------------------------
DO $$
BEGIN
    IF to_regclass('public.customers') IS NULL THEN
        RETURN;
    END IF;

    ALTER TABLE public.customers ENABLE ROW LEVEL SECURITY;

    -- Houses may be inserted by an authenticated user (the API/agent flow).
    -- Residents still cannot self-register because the API endpoint is closed.
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
         WHERE schemaname = 'public'
           AND tablename = 'customers'
           AND policyname = 'houses_insert_authenticated'
    ) THEN
        CREATE POLICY houses_insert_authenticated
            ON public.customers
            FOR INSERT
            TO authenticated
            WITH CHECK (true);
    END IF;

    -- Authenticated users may read houses. Narrow this to your own rows later
    -- if you expose the table directly to clients.
    IF NOT EXISTS (
        SELECT 1 FROM pg_policies
         WHERE schemaname = 'public'
           AND tablename = 'customers'
           AND policyname = 'houses_select_authenticated'
    ) THEN
        CREATE POLICY houses_select_authenticated
            ON public.customers
            FOR SELECT
            TO authenticated
            USING (true);
    END IF;
END $$;

COMMIT;

-- =============================================================================
-- OPTIONAL: the same treatment for profiles (the existing `users` table).
-- Uncomment only if you plan to query `users` directly with the anon key.
-- The API itself does not need these policies (it bypasses RLS).
-- =============================================================================
-- ALTER TABLE public.users ENABLE ROW LEVEL SECURITY;
--
-- DO $$
-- BEGIN
--     IF NOT EXISTS (
--         SELECT 1 FROM pg_policies
--          WHERE schemaname = 'public'
--            AND tablename = 'users'
--            AND policyname = 'profiles_select_authenticated'
--     ) THEN
--         CREATE POLICY profiles_select_authenticated
--             ON public.users
--             FOR SELECT
--             TO authenticated
--             USING (true);
--     END IF;
--     -- Only the service role / API may insert or update users (registration is
--     -- restricted to admins and agents). Deliberately no INSERT policy for
--     -- authenticated clients.
-- END $$;
