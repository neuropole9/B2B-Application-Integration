# AlphaNumeric B2B v5.1.0 - deployment readiness

Reviewed 3 October 2026. The catalogue upgrade is implemented and locally verified. The source package is ready for a configured staging deployment. Live production acceptance is BLOCKED pending PostgreSQL, Google Drive, SMTP, Docker/Render, and a rehearsal against the real database backup. No production service was deployed or modified.

## Verification

| Check | Result | Evidence |
|---|---|---|
| Backend regression suite | PASS: 108 tests | catalogue-final-backend.log |
| Catalogue suite after final changes | PASS: 17 tests | catalogue-final-feature-tests.log |
| Frontend regression suite | PASS: 93 tests, 11 files | catalogue-final-frontend.log |
| TypeScript and Vite production build | PASS | catalogue-final-build.log |
| Python dependency consistency | PASS: pip check | local runtime |
| SQLite clean Alembic install | PASS: revision 0015 | catalogue-migration-results.json |
| Existing revision 0014 upgrade | PASS: 12 original SKUs preserved | catalogue-migration-results.json |
| Commercial/media/room references | PASS: original fixture fields unchanged | migration comparison |
| Quotation catalogue snapshots | PASS: 3 existing fixture lines backfilled | migration comparison |
| Clean and populated legacy downgrade/re-upgrade | PASS | catalogue-schema-results.json |
| Lossy rollback refusal | PASS | catalogue-rollback.log |
| PostgreSQL schema compilation | PASS, execution unverified | catalogue-postgresql-schema.sql |
| New API authentication and health | PASS: anonymous catalogue requests return 401 | API inventory checks |
| Browser acceptance | PASS: 8 previews, 7 selected, manual SKU preserved, ACTIVE | UI evidence |
| Responsive matrix | PASS: 360/390/768/1024/1440; contained table scrolling | UI evidence |
| PDF generation | PASS: new quotation 2 pages, project book 8, legacy quotation 3 | PDF evidence |
| Live PostgreSQL migrations/concurrent generation | BLOCKED | No PostgreSQL service |
| Docker image execution / Render deployment | BLOCKED | No Docker daemon/cloud deployment session |
| Real Google Drive OAuth, quota and permissions | BLOCKED | No live credentials |
| SMTP delivery / HTTPS cookies | BLOCKED | No live service configuration |
| Large production catalogue load test | UNVERIFIED | Fixture-scale validation only |

## Included behavior

The existing Product remains the sellable SKU. ProductModel adds shared information between family templates and SKUs. Reusable attributes, typed model values, SKU overrides, required publish validation, explicit Cartesian generation, SKU templates, cloning, bulk edits, CSV/XLSX import/export, inherited media, technical snapshots, audit history and a five-step product wizard are included. Existing inquiry, room, quotation, order, invoice, pricing and PDF workflows remain supported.

## Deployment procedure

1. Extract the ZIP and read README.md plus docs/catalogue-upgrade/Migration-Report.md. Review the per-file manifest and SHA256 checksum.
2. Back up the PostgreSQL database and media mapping; verify a restore. Rehearse the upgrade on a copy with the real product count, media, rooms and commercial records. Do not point development SQLite or test fixtures at production.
3. Set the values in .env.example / render.yaml: PostgreSQL URL, strong SECRET_KEY, secure cookies, HTTPS public URL, company and banking information, SMTP configuration, and Google Drive OAuth/root folder. All example passwords are placeholders.
4. Use the existing Dockerfile and scripts/start.sh. Startup runs Alembic before the web server; the current head is 0015. Do not substitute metadata.create_all for a production migration.
5. Check /health, administrator login, LIGHTING/AUTOMATION isolation, SUPER_ADMIN governance, one model with eight SKUs, required-field rejection, room assignment, quotation totals and PDF snapshots.
6. Upload/read/replace an image and datasheet through the real Drive provider. Verify stable folder IDs, provider IDs, checksums, quota warnings and failure reporting. Confirm there is no local storage fallback in production.
7. Check SMTP invitation delivery and secure authentication through the actual HTTPS hostname. Then approve production rollout based on those results.

## Material limits

The migration deliberately creates one model per legacy SKU when safe grouping cannot be proved. It never infers that similar names are the same model. Existing quotations receive a snapshot of the available catalogue at upgrade time; earlier catalogue history cannot be reconstructed from this ZIP. New quotation snapshots freeze technical values without changing financial calculations.

Natural sorting reads lightweight model identities before paging. Specification filtering preloads relational values, then evaluates inheritance across family candidates in memory. Benchmark that path against the real catalogue before relying on large-scale throughput. Generation and imports are bounded to 500 combinations/rows per request.

Media replacement creates a new immutable storage object before archiving the prior attachment, so existing snapshots and clones retain the old bytes. Storage and database writes are not a distributed transaction; an interruption during replacement can leave both attachments until reviewed. Preview credentials and databases are excluded from the source ZIP.
