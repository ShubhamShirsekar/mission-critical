-- Create databases
CREATE DATABASE mc;
CREATE DATABASE mc_test;

-- Create roles
CREATE ROLE mc_owner;
CREATE ROLE mc_app;

-- Grant CONNECT on databases
GRANT CONNECT ON DATABASE mc TO mc_app;
GRANT CONNECT ON DATABASE mc_test TO mc_app;

-- Grant usage on schemas (public schema default)
GRANT USAGE ON SCHEMA public TO mc_app;

-- Grant DML permissions (SELECT, INSERT, UPDATE, DELETE) on all tables for mc_app
-- (Specific tables will have more restrictive grants in later migrations)

-- Grant full permissions to mc_owner for migrations
GRANT ALL PRIVILEGES ON DATABASE mc TO mc_owner;
GRANT ALL PRIVILEGES ON DATABASE mc_test TO mc_owner;

-- Grant ALL PRIVILEGES on all tables and sequences in mc for mc_owner
GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO mc_owner;
GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO mc_owner;

-- Make audit tables insert-only for mc_app (revoke UPDATE, DELETE)
REVOKE UPDATE, DELETE ON record_access_audit FROM mc_app;
REVOKE UPDATE, DELETE ON audit_events FROM mc_app;