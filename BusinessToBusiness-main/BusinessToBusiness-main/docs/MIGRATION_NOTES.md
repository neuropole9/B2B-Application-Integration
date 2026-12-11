# Migration notes for v5.0.12

The required head is **0014**. The input package already contained 0014; these code patches add no schema change and require no new revision.

VERIFIED: SQLite clean `alembic upgrade head` traversed 0001 through 0014. SQLite `alembic upgrade 0013` followed by `alembic upgrade head` and `alembic current` reached 0014. Regression tests execute the 0012/0013/0014 upgrade logic, including a synthetic 0014 ownership backfill with existing customer/project rows and a repeated upgrade. The retained test expects deterministic MIN(project owner ID) when multiple project owners exist. Customer rows with no owned project retain NULL creator; SUPER_ADMIN must explicitly review/assign them before administrator use. Cross-admin shared legacy customers expose only each admin's accessible projects.

NOT VERIFIED: PostgreSQL clean migration, PostgreSQL upgrade of populated 0013 data, constraints/indexes and concurrency behavior on PostgreSQL; no running PostgreSQL service or credentials were provided. The existing CI migration job is configuration, not evidence of a successful run.

Before production: take and restore-test a backup; identify normalized-email collisions and ambiguous legacy customer ownership; inspect owners rather than guessing business ownership from the deterministic backfill; use a staging PostgreSQL copy and run `cd backend; alembic upgrade head; alembic current`. Check head=0014, row counts, customer creator values, foreign keys, indexes and account/session behavior. Repeat on an empty PostgreSQL database. The Docker start script runs Alembic before bootstrap and Uvicorn. Roll back by restoring a tested backup and previous image; don't blindly downgrade business data.
