# AlphaNumeric B2B v5.1.1 — Final deployment readiness

**2026-10-03 Docker correction:** the [Docker migration fix report](Docker-Migration-Fix.md) supersedes this report's earlier NOT VERIFIED status for fresh PostgreSQL migrations and local Docker startup. It records the corrected constraint handling, regression tests and successful container health checks. Other live integration gates remain unchanged.

Date: 2026-10-03. Final source verification performed on a fresh extraction of the merged v5.1.1 ZIP. The attached v5.0.12 prompt is the audit specification; the latest merged v5.1.1 application remains the release baseline. Retain its product-model architecture and premium frontend.

**Result: local release checks pass; production deployment gates remain NOT VERIFIED.** This source package is prepared for deployment, subject to the live gates below. It is not a claim that Render or a production container has already been tested or deployed.

## VERIFIED

| Check | Actual evidence |
|---|---|
| Fresh frontend install | npm ci --offline from the existing npm cache, empty node_modules at extraction; 143 packages installed |
| Supported Node | Node 24.19.0; package engine allows >=24.15.0; Docker build stage declares Node 24 |
| Frontend build | TypeScript and Vite production build passed on fresh extracted source |
| Frontend tests | 94 passed across 11 test files; none removed |
| Existing backend tests | 108 passed; 22 existing warnings; RBAC, account/session isolation, PDF/media/catalogue/commerce covered |
| Additional production startup tests | 13 passed in tests/test_production_startup_guards.py; rejects invalid DB type, weak secret, insecure cookies, missing company/bank data, non-HTTPS URL, local media, console email, missing SMTP host/from and missing Drive IDs/token |
| Local database migrations | Empty SQLite database → head 0015 passed; foreign_key_check clean |
| Legacy upgrade | 0014 fixture → 0015 passed: 12 products migrated, 3 quotation snapshots; SKU IDs, existing fields, media/prices, room and commercial references preserved |
| Revision 0014 | Existing ownership migration tests passed; deterministic backfill and re-entry covered. Customers with no safe inferred owner intentionally stay unassigned for SUPER_ADMIN review |
| API inventory | 182 OpenAPI paths / 229 OpenAPI operations; 231 registered HTTP operations including two hidden health routes |
| Anonymous API access | All 223 authenticated operations executed with no login and returned 401; zero failures |
| Security/RBAC regressions | Cross-admin customer/project/inquiry/commercial isolation, workspace boundaries, ownership transfer, invitation restrictions, immutable email, account/session disable and pending re-enable tests passed |
| Model catalogue workflow | Metadata-driven family/model/SKU creation, generation, inheritance, import, media and room/quotation/PDF snapshot tests passed |
| Browser evidence | Prior same-source v5.1.1 run: 43 rendered page/dialog states, 301 viewport measurements/screenshots over seven sizes; no recorded page-wide horizontal overflow. Detailed visual/interaction limits remain in docs/premium-ui/Audit-Report.md |
| No implementation rollback | Byte comparison: backend/app, migrations and frontend/src unchanged from the delivered premium merge; no new application-code patch needed |
| Package | Final CRC, per-file SHA-256 manifest and runtime-artifact/secret-pattern checks performed; see Package-Verification.json and final ZIP checksum |

The backend tests run under local Python 3.12.14. Docker declares Python 3.13; this runtime difference is an unverified production/container gate. For the Windows test runtime, the runner disables Python's WMI platform probe before invoking pytest; no application files were changed for this environment workaround.

## NOT VERIFIED

| Gate | Reason / action before go-live |
|---|---|
| Real PostgreSQL migrations | No PostgreSQL service or authorized connection available. Run full chain and previous production revision upgrade against a controlled PostgreSQL database, then rehearse backup/restore with representative data |
| Docker image and production container | Docker CLI exists but daemon pipe is absent; docker info could not connect. Start a Docker engine, build the image and verify production startup on Python 3.13 |
| Live SMTP and registration | No controlled mailbox/service credentials supplied. Send invitations to controlled ADMIN and USER recipients; verify inbox, immutable email, activation, disable/session invalidation and re-enable |
| Live Google Drive OAuth/media | No real OAuth test configuration supplied. Test upload/read/folder/metadata/primary/reorder/archive/reconciliation in a controlled folder. Mocked provider tests are not live Drive proof |
| Render configuration/deployment | No Render account or deployed service supplied. Configure every sync:false field using Render-Environment-Checklist.md; deploy, verify HTTPS/security headers, migrations and readiness |
| Complete browser acceptance | Prior local review covers initial/default states and specific interactions, not every wizard step, role/resource combination or live activation/upload/error state |

## FAILED

No final application, frontend, backend, migration or anonymous-authorization check failed. The Docker diagnostic failed because the daemon is unavailable; its build/startup gate is classified NOT VERIFIED, not a passed check.

## Minimal changes for this verification pass

No runtime business/security/UI implementation changed. Added only 13 production startup guard regressions and final release documentation/inventory/evidence. Migration required: **none beyond the existing chain to 0015**. Test added: backend/tests/test_production_startup_guards.py. Original gap: missing executed coverage for production fail-fast configuration branches. Impact: detects accidental weakening of required production settings without attempting an external connection. Result: 13/13 pass.

## Deployment procedure

1. Read Render-Environment-Checklist.md and Migration-Notes.md. Supply secrets in the host settings, never in source/YAML/frontend.
2. Back up the production database and media metadata. Rehearse PostgreSQL upgrade and restore against a test database.
3. Build the supplied Dockerfile; its entrypoint runs alembic upgrade head before bootstrap and uvicorn, and copies the compiled frontend into backend/static.
4. Execute the NOT VERIFIED integration/container gates with controlled fixtures. Validate /health, /health/live and /health/ready over HTTPS.
5. Check SUPER_ADMIN/Admin/User isolation and protected media in the deployed app before enabling real users.

Source ZIP contains source, tests, migrations, .env.example, deployment configs, intended seed images and documentation. It excludes node_modules, build output, SQLite/test databases, runtime media, SMTP output, local .env, caches, compiled Python, Git data and credentials. Visual/test evidence is delivered separately.
