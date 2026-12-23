"""GSD-01: Database roles and Row-Level Security policies.

Revision ID: 0005_rls_and_roles
Revises: 0004_application_tracker
Create Date: 2026-12-06
"""
from alembic import op
import sqlalchemy as sa


revision = "0005_rls_and_roles"
down_revision = "0004_application_tracker"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # --- Create database roles (least-privilege separation) ---
    # IF NOT EXISTS guards keep the migration idempotent on shared databases.
    op.execute(
        "DO $$ BEGIN "
        "IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'rls_admin') THEN "
        "CREATE ROLE rls_admin NOLOGIN BYPASSRLS; "
        "END IF; END $$;"
    )
    op.execute(
        "DO $$ BEGIN "
        "IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'app_runtime') THEN "
        "CREATE ROLE app_runtime NOLOGIN NOBYPASSRLS; "
        "END IF; END $$;"
    )
    op.execute(
        "DO $$ BEGIN "
        "IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'discovery_worker') THEN "
        "CREATE ROLE discovery_worker NOLOGIN NOBYPASSRLS; "
        "END IF; END $$;"
    )
    op.execute(
        "DO $$ BEGIN "
        "IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'verification_worker') THEN "
        "CREATE ROLE verification_worker NOLOGIN NOBYPASSRLS; "
        "END IF; END $$;"
    )

    # --- Grant schema-level access ---
    op.execute("GRANT USAGE ON SCHEMA public TO app_runtime, discovery_worker, verification_worker, rls_admin")

    # --- Grant table-level permissions ---

    # app_runtime: SELECT/INSERT/UPDATE/DELETE on user-owned rows only (RLS enforced)
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON user_profiles TO app_runtime")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON user_api_credentials TO app_runtime")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON discovery_jobs TO app_runtime")
    # app_runtime may INSERT opportunities, but UPDATE is restricted to non-verification columns.
    op.execute("GRANT SELECT, INSERT ON opportunities TO app_runtime")
    op.execute(
        "GRANT UPDATE (title, company_name, description, opportunity_type, required_skills, "
        "experience_level, location, remote_preference, salary_min, salary_max, salary_currency, "
        "application_url, source_url, source_domain, application_deadline, employment_type, "
        "is_public, updated_at) ON opportunities TO app_runtime"
    )
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON opportunity_sources TO app_runtime")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON user_applications TO app_runtime")

    # discovery_worker: SELECT/INSERT/UPDATE on own discovery jobs and related data
    op.execute("GRANT SELECT, INSERT, UPDATE ON discovery_jobs TO discovery_worker")
    op.execute("GRANT SELECT, INSERT ON opportunities TO discovery_worker")
    op.execute("GRANT SELECT, INSERT ON opportunity_sources TO discovery_worker")
    op.execute("GRANT SELECT ON user_profiles TO discovery_worker")
    op.execute("GRANT SELECT ON user_api_credentials TO discovery_worker")

    # verification_worker: READ opportunities (non-verification cols), UPDATE verification fields only
    op.execute("GRANT SELECT ON opportunities TO verification_worker")
    op.execute("GRANT SELECT ON opportunity_sources TO verification_worker")
    op.execute("GRANT SELECT ON user_profiles TO verification_worker")
    # verification_worker can UPDATE verification status/evidence/timestamps only
    op.execute(
        "GRANT UPDATE (verification_status, last_verified_at, verification_evidence, verification_failure_reason) ON opportunities TO verification_worker"
    )

    # Sequence privileges for serial/autoincrement columns (e.g. opportunity_sources.id)
    op.execute(
        "GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public "
        "TO app_runtime, discovery_worker, verification_worker"
    )

    # rls_admin: Full access for migration/admin tasks
    op.execute("GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO rls_admin")
    op.execute("GRANT ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public TO rls_admin")

    # --- Enable Row-Level Security on all 6 application tables ---
    op.execute("ALTER TABLE user_profiles ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE user_api_credentials ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE discovery_jobs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE opportunities ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE opportunity_sources ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE user_applications ENABLE ROW LEVEL SECURITY")

    # --- RLS policies: user_profiles ---
    op.execute(
        "CREATE POLICY user_profiles_own ON user_profiles "
        "FOR ALL TO app_runtime "
        "USING (user_id = current_setting('app.user_id', true))"
    )
    op.execute(
        "CREATE POLICY user_profiles_worker_read ON user_profiles "
        "FOR SELECT TO discovery_worker, verification_worker "
        "USING (user_id = current_setting('app.user_id', true))"
    )

    # --- RLS policies: user_api_credentials ---
    op.execute(
        "CREATE POLICY user_creds_own ON user_api_credentials "
        "FOR ALL TO app_runtime "
        "USING (user_id = current_setting('app.user_id', true))"
    )
    op.execute(
        "CREATE POLICY user_creds_worker_read ON user_api_credentials "
        "FOR SELECT TO discovery_worker "
        "USING (user_id = current_setting('app.user_id', true))"
    )

    # --- RLS policies: discovery_jobs ---
    op.execute(
        "CREATE POLICY jobs_own ON discovery_jobs "
        "FOR ALL TO app_runtime "
        "USING (user_id = current_setting('app.user_id', true))"
    )
    op.execute(
        "CREATE POLICY jobs_worker_own ON discovery_jobs "
        "FOR ALL TO discovery_worker "
        "USING (user_id = current_setting('app.user_id', true))"
    )

    # --- RLS policies: opportunities ---
    # Public opportunities readable by all (anon + authenticated)
    op.execute(
        "CREATE POLICY opportunities_public_read ON opportunities "
        "FOR SELECT TO PUBLIC "
        "USING (is_public = TRUE)"
    )
    # Private opportunities readable only by owner via OpportunitySource relationship
    op.execute(
        "CREATE POLICY opportunities_own_private_read ON opportunities "
        "FOR SELECT TO app_runtime, discovery_worker, verification_worker "
        "USING ("
        "  EXISTS ("
        "    SELECT 1 FROM opportunity_sources os "
        "    WHERE os.opportunity_id = opportunities.id "
        "    AND os.user_id = current_setting('app.user_id', true)"
        "  )"
        ")"
    )
    # New opportunities can be inserted by an authenticated runtime/worker context.
    op.execute(
        "CREATE POLICY opportunities_own_insert ON opportunities "
        "FOR INSERT TO app_runtime, discovery_worker "
        "WITH CHECK ("
        "  current_setting('app.user_id', true) IS NOT NULL "
        "  AND current_setting('app.user_id', true) <> ''"
        ")"
    )
    # Private opportunities updatable only by owner (non-verification columns)
    op.execute(
        "CREATE POLICY opportunities_own_update ON opportunities "
        "FOR UPDATE TO app_runtime "
        "USING ("
        "  EXISTS ("
        "    SELECT 1 FROM opportunity_sources os "
        "    WHERE os.opportunity_id = opportunities.id "
        "    AND os.user_id = current_setting('app.user_id', true)"
        "  )"
        ")"
        " WITH CHECK ("
        "  EXISTS ("
        "    SELECT 1 FROM opportunity_sources os "
        "    WHERE os.opportunity_id = opportunities.id "
        "    AND os.user_id = current_setting('app.user_id', true)"
        "  )"
        ")"
    )
    # verification_worker may update verification fields; column grants restrict what changes.
    op.execute(
        "CREATE POLICY opportunities_verification_update ON opportunities "
        "FOR UPDATE TO verification_worker "
        "USING (true) WITH CHECK (true)"
    )

    # --- RLS policies: opportunity_sources ---
    op.execute(
        "CREATE POLICY sources_own ON opportunity_sources "
        "FOR ALL TO app_runtime "
        "USING (user_id = current_setting('app.user_id', true))"
    )
    op.execute(
        "CREATE POLICY sources_worker_own ON opportunity_sources "
        "FOR ALL TO discovery_worker, verification_worker "
        "USING (user_id = current_setting('app.user_id', true))"
    )

    # --- RLS policies: user_applications ---
    op.execute(
        "CREATE POLICY applications_own ON user_applications "
        "FOR ALL TO app_runtime "
        "USING (user_id = current_setting('app.user_id', true))"
    )


def downgrade() -> None:
    # Drop RLS policies
    op.execute("DROP POLICY IF EXISTS applications_own ON user_applications")
    op.execute("DROP POLICY IF EXISTS sources_worker_own ON opportunity_sources")
    op.execute("DROP POLICY IF EXISTS sources_own ON opportunity_sources")
    op.execute("DROP POLICY IF EXISTS opportunities_verification_update ON opportunities")
    op.execute("DROP POLICY IF EXISTS opportunities_own_update ON opportunities")
    op.execute("DROP POLICY IF EXISTS opportunities_own_insert ON opportunities")
    op.execute("DROP POLICY IF EXISTS opportunities_own_private_read ON opportunities")
    op.execute("DROP POLICY IF EXISTS opportunities_public_read ON opportunities")
    op.execute("DROP POLICY IF EXISTS jobs_worker_own ON discovery_jobs")
    op.execute("DROP POLICY IF EXISTS jobs_own ON discovery_jobs")
    op.execute("DROP POLICY IF EXISTS user_creds_worker_read ON user_api_credentials")
    op.execute("DROP POLICY IF EXISTS user_creds_own ON user_api_credentials")
    op.execute("DROP POLICY IF EXISTS user_profiles_worker_read ON user_profiles")
    op.execute("DROP POLICY IF EXISTS user_profiles_own ON user_profiles")

    # Disable RLS
    op.execute("ALTER TABLE user_applications DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE opportunity_sources DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE opportunities DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE discovery_jobs DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE user_api_credentials DISABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE user_profiles DISABLE ROW LEVEL SECURITY")

    # Revoke permissions
    op.execute("REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public FROM rls_admin")
    op.execute("REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public FROM verification_worker")
    op.execute("REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public FROM discovery_worker")
    op.execute("REVOKE ALL PRIVILEGES ON ALL SEQUENCES IN SCHEMA public FROM app_runtime")
    op.execute("REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM rls_admin")
    op.execute("REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM verification_worker")
    op.execute("REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM discovery_worker")
    op.execute("REVOKE ALL PRIVILEGES ON ALL TABLES IN SCHEMA public FROM app_runtime")

    # Drop roles
    op.execute("DROP ROLE IF EXISTS verification_worker")
    op.execute("DROP ROLE IF EXISTS discovery_worker")
    op.execute("DROP ROLE IF EXISTS app_runtime")
    op.execute("DROP ROLE IF EXISTS rls_admin")