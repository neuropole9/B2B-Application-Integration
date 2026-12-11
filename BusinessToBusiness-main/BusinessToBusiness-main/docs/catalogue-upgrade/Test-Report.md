# Verification report - v5.1.0

108 backend tests passed; this includes 17 catalogue tests added to the existing 91. The catalogue suite was rerun after the final inheritance/filter changes: 17 passed. The suite covers shared values stored once, eight Cartesian combinations, selection/idempotence, units/options, unknown-key 422, role/workspace rules, alias duplicate prevention, clone identifiers/prices, required publication, single SKU, transactional imports, model/SKU/default precedence, typed search/filter, media inheritance/aliases/replacement, audit history and inquiry -> room -> quotation -> PDF.

The integration quotation total is INR 2,006.00 for 2 x INR 850 plus 18% tax. Editing shared catalogue voltage after quotation creation leaves the quotation PDF on the captured voltage. Original financial calculations remain covered by the legacy pricing/commercial/PDF tests.

93 frontend tests passed in 11 files, including four new catalogue tests for stable typing, family loading, explicit preview/manual selection and error state retention. TypeScript type checking and Vite production build passed. Python source compilation and pip dependency consistency checks passed.

Migrations passed clean SQLite installation and upgrade of a 12-SKU legacy fixture, unchanged original fields/foreign references, three quotation snapshots and foreign_key_check. Clean and legacy downgrade/re-upgrade passed; lossy downgrade was rejected. PostgreSQL DDL compiled; no PostgreSQL service was available for actual execution.

Browser tests ran against an isolated local database with synthetic credentials. At 1440 px, model cards displayed DLP1 and legacy models. The wizard previewed eight combinations; one was deselected, one identifier was manually changed, and seven SKUs were published. Mobile/tablet/desktop matrix widths stayed within the document, with contained horizontal scrolling for the wide SKU table.

Authenticated PDF endpoints produced a two-page DLP1 quotation, eight-page project book and three-page legacy quotation. Text extraction confirmed required effective specifications; all 13 pages were rendered with Poppler and visually reviewed, including full-size technical/quotation pages. Blank synthetic company/bank settings and a deliberately plain fixture image are evidence fixtures, not production configuration.

Known backend warnings are existing Starlette deprecation and Pydantic decimal-default serialization warnings; tests passed. The standalone schema compilation also reports the existing users/partners cyclic relationship. These are retained in evidence rather than suppressed.

BLOCKED/UNVERIFIED: live PostgreSQL migration/concurrency, real-data restore rehearsal, Google Drive OAuth/folder/quota/permission behavior, SMTP delivery, Docker container execution, Render HTTPS deployment and large-volume load testing. Source ZIP CRC/manifest/checksum verification is performed separately at packaging time.
