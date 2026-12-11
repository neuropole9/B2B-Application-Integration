# Final migration notes — v5.1.1

Alembic head is 0015. v5.1.1 adds no schema changes beyond the retained catalogue release.

Executed locally: empty SQLite upgrade to 0015 and an existing 0014 seeded fixture upgrade to 0015. Foreign-key checks pass; 12 existing products, media/price/room/financial links and 3 quotation snapshots survive. Revision 0014 deterministic customer ownership and re-entry tests pass. Standalone legacy customers without an inferable owner stay unassigned for Super Admin review; do not backfill them using the first administrator to log in.

PostgreSQL is NOT VERIFIED. Before production: back up; run `alembic current`, `alembic heads`, and `alembic upgrade head` in a controlled PostgreSQL copy; check customer ownership column/index/FK and all catalogue links; rehearse restore from backup. Do not use SQLite results as PostgreSQL certification. Do not use metadata.create_all as production migration. See ../catalogue-upgrade/Migration-Report.md for the retained detailed migration and rollback guard runbook.
