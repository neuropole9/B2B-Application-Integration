# Catalogue migration report - revision 0015

## Additive schema

New tables: product_models, catalogue_attributes, product_model_values. Product receives product_model_id and variation_signature. Scoped product_spec_definitions bind to catalogue_attributes and gain group/visibility/filter/axis metadata. product_media gains model ownership, document class and source object aliases. quotation_items gains catalogue_snapshot.

Foreign keys and unique/check constraints enforce family/workspace/model/SKU relationships. Existing SKU uniqueness remains. Schema declarations are frozen in the migration rather than imported from the current application models.

## Legacy conversion

For each existing SKU without a model, create a deterministic UUID model and preserve its product ID and original SKU fields. Resolve model-number collisions with the internal ID. Create a deterministic legacy family only when a SKU has no family. No automatic grouping of similarly named legacy SKUs occurs.

Link existing definitions to reusable canonical attributes. Keep incompatible legacy types distinct rather than converting stored values destructively. Existing technical values remain readable through the compatibility resolver. Commercial tables and prices are unchanged.

Backfill quotation technical snapshots from available catalogue values and media references. Existing quoted descriptions/SKUs, quantities, discounts, taxes and amounts are not recalculated. A backfilled snapshot represents migration-time catalogue information; this is not reconstruction of previously discarded history.

## Local migration results

Clean install reached 0015. A revision 0014 fixture with 12 SKUs upgraded successfully. All original fields and IDs were compared for products, media, price history, quotation lines, room assignments/requirements, orders and invoice lines. Three quotation line snapshots were backfilled. PRAGMA foreign_key_check returned no violations.

Clean and legacy-data downgrade/re-upgrade passed. A model with newly authored shared data triggers the deliberate downgrade refusal. Quotation snapshots remain on downgrade. Restore a verified pre-upgrade backup for a lossless rollback; do not use downgrade to discard authored models or shared attachments.

PostgreSQL schema compilation passed. Actual PostgreSQL migration execution, concurrency and a real customer-data rehearsal remain BLOCKED. The existing users/partners relationship creates an existing cyclic-table ordering warning during the standalone DDL compilation; that output is diagnostic, not a deployment SQL script.

## Runbook

Back up database and media mapping, restore into staging, record SKU and commercial table counts, run `alembic upgrade head`, compare IDs/references, validate both workspaces, generate old/new PDFs, and test Drive reads. Release only after the real PostgreSQL rehearsal passes. Production startup already runs the Alembic command in backend/scripts/start.sh.
