# Docker / PostgreSQL migration correction — 2026-10-03

This correction supersedes the earlier release's unverified Docker/PostgreSQL startup gate. Application version remains 5.1.1; use the Docker-Migration-Fixed ZIP instead of the earlier Final ZIP.

## Cause and changes

The initial migration creates the current ORM metadata for fresh databases. PostgreSQL therefore already has the named application check constraints when migration 0008 runs. Its unconditional constraint creation aborted startup with `DuplicateObject: ck_inquiries_application`.

Migration 0008 now reflects existing checks, foreign keys and unique constraints. It adds missing constraints for legacy schemas and preserves equivalent existing constraints, including those with different ORM-generated names. This avoids duplicate foreign keys and unique constraints as well as the fatal duplicate checks.

The Alembic environment also escapes percent signs when passing database URLs into ConfigParser. This preserves URL-encoded passwords and connection options.

## Validation

- Corrected Docker image built successfully using the supplied Dockerfile (Node 24 / Python 3.13).
- Real PostgreSQL 18 fresh installation completed revisions 0001 through 0015.
- Normal container startup created one SUPER_ADMIN requiring a password change.
- Frontend `/` and backend `/health` and `/health/ready` returned HTTP 200; readiness confirmed the database connection.
- Restart against the same database completed without migration errors.
- Three real PostgreSQL regression tests passed: fresh migration to head; replay of 0008 without duplicate constraints; upgrade from simulated revision 0007 with missing constraints restored and a catalogue fixture preserved. Each case uses and removes a separate temporary schema. The fixture tests do not represent a complete historical production database.
- SQLite fresh installation and existing revision 0014 upgrade passed; 12 products, 3 quotation snapshots, and original SKU/media/price/room/commercial references were preserved.

Live Google Drive, SMTP and production hosting remain outside this verification. The frontend was not modified by this patch.

## Apply to the existing installation

Extract the patch ZIP into the parent of the existing `alphanumeric-B2B-main` folder and merge its contents. The patch contains migration files, a regression test and this note; it contains no `.env`, database or uploaded media.

Keep the existing folder name and `.env`. From the existing project folder:

```powershell
docker compose up --build -d
docker compose logs -f app
```

Once the logs say `Application startup complete`, open http://localhost:8080.

Do not remove database volumes or stamp Alembic past the failing migration. Rebuilding with the corrected migration allows Alembic to complete the missing work.

## Repeat PostgreSQL regression checks

Install pytest in a test environment and set `MIGRATION_TEST_DATABASE_URL` to a disposable PostgreSQL database whose role can create schemas. From `backend` run:

```powershell
python -m pytest tests/test_postgresql_migrations.py -q
```

Without that variable, these three tests skip rather than claim PostgreSQL verification. All temporary schemas are dropped after each test. Use synthetic test credentials because diagnostic errors can include environment configuration.
