# Deployment Readiness Report — 2026-10-02

## Verified in this audit environment

- Uploaded archive extracted and source tree inspected.
- Backend Python modules compile successfully.
- Full backend test suite: **76 passed**.
- PDF test collection import defect corrected (`from app import reports_TableFormat`).
- OpenAPI generation succeeds: **164 paths / 207 HTTP operations**.
- Admin application authorization hardened: only SUPER_ADMIN is globally exempt from `ensure_workspace`.
- Customer ownership added (`customers.created_by_id`) with Alembic revision `0014` and backfill regression.
- Admin customer listing/detail/update/project-create/contact boundaries hardened.
- Project ownership transfer restricted to SUPER_ADMIN and active administrator targets.
- Pending account disable/re-enable lifecycle hardened so incomplete accounts return to PENDING and can be re-invited.
- Production startup already enforces Google Drive provider + credentials and SMTP configuration.
- Product image pipeline validates image bytes, count/size, checksums, Drive metadata, retry and rollback cleanup.
- Root Dockerfile uses Node 24 frontend stage and Python 3.13 runtime.
- Frontend package now declares the supported Node engine requirement.

## Not fully verifiable in this environment

- `npm ci` could not complete because package retrieval/install timed out in the execution environment. A pre-existing partial `node_modules` tree was therefore not accepted as evidence.
- `npm run build` against that partial dependency tree failed with missing type packages; this is not considered a source-code validation result. Re-run from a clean checkout under Node 24 with successful `npm ci`.
- Docker CLI is not installed here, so image build / `docker compose config` / production container smoke tests were not executed.
- Full Alembic **empty SQLite database -> head (0014)** migration chain executed successfully. PostgreSQL-specific execution still requires the deployment database.
- Real Google Drive OAuth upload/read/delete was not executed because deployment credentials are not present.
- Real SMTP delivery was not executed because deployment SMTP credentials are not present.
- Render deployment was not executed.
- Browser/device responsive visual testing was not available in this shell environment.

## Production gates before go-live

Use Node 24 and run `npm ci && npm run build && npm test`. Build the root Docker image, attach PostgreSQL, execute Alembic to `head`, then perform controlled SMTP and Google Drive smoke tests. Configure all `sync:false` variables in `render.yaml`, especially `PUBLIC_APP_URL`, Drive OAuth values, SMTP values, bootstrap super-admin credentials, and company/bank document fields.

## Security/data isolation changes in this package

1. `backend/app/deps.py`: ADMIN no longer bypasses application/workspace grants.
2. `backend/app/models.py`: `Customer.created_by_id` added.
3. `backend/migrations/versions/0014_customer_ownership_hardening.py`: schema + deterministic backfill.
4. `backend/app/api.py`: customer creator assignment, reusable customer ownership predicate, customer query/detail hardening, embedded-customer ownership checks, pending-account re-enable behavior.
5. `backend/app/workspace_api.py`: customer update ownership check; project owner transfer restricted.
6. `backend/app/release_api.py`: customer ownership checks for project/contact operations and project application validation.
7. `backend/tests/test_deployment_rbac.py`: new cross-admin/workspace/owner-transfer/reinvite regressions.
8. `backend/tests/test_customer_ownership_migration.py`: 0014 migration/backfill regression.
9. `frontend/package.json`: Node engine requirement declared.
