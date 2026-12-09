DO $$ BEGIN
 IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='superset_reader') THEN
  CREATE ROLE superset_reader LOGIN;
 END IF;
END $$;

GRANT CONNECT ON DATABASE ecommerce TO superset_reader;

GRANT USAGE ON SCHEMA mart TO superset_reader;

GRANT SELECT ON ALL TABLES IN SCHEMA mart
TO superset_reader;

ALTER DEFAULT PRIVILEGES IN SCHEMA mart
GRANT SELECT ON TABLES TO superset_reader;



