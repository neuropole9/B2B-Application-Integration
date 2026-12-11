# Backend and API report - v5.1.0

## Architecture

app/catalogue_service.py is the technical specification resolver: SKU typed overrides -> model typed values -> family defaults. It returns metadata, ordered value and source for display, validation, PDFs and snapshots. Small per-attribute JSON payloads represent typed values and measurements; model common specifications are stored relationally once.

Supported types: text, long_text, integer, number, decimal, boolean, single_select, multi_select, date, measurement. Measurement values contain amount and unit. Values reject non-finite numbers, fractional integers, unknown keys, unsupported options/units and invalid dates. Existing technical keys remain readable for legacy products; new governed writes reject unknown keys.

## New API surface

All paths below are under /api/v1; the CSV inventory lists 22 routes and their methods.

| Path | Behavior |
|---|---|
| /catalogue/attributes | Read/create library attributes |
| /catalogue/attributes/{id} | Update governed metadata |
| /product-families/{id}/attributes | Read/create/update scoped bindings |
| /product-families/{id}/attributes/{definition_id} | Archive binding with published-model protection |
| /product-models | Lightweight paginated/naturally sorted list and create |
| /product-models/{id} | Detail and PATCH shared metadata/values/status |
| /product-models/{id}/generate-variants | Preview; explicit selected commit; manual SKU overrides |
| /product-models/{id}/variants | Scoped SKU list |
| /product-models/{id}/variants/bulk | Price/status/warranty/stock/image updates; soft archive |
| /product-variants/{id}/effective-specifications | Merged technical values and inheritance sources |
| /product-variants/{id}/duplicate | New SKU/combination; no barcode or price unless selected |
| /product-models/{id}/duplicate | Explicit common/structure/media/document/commercial/base-price options |
| /product-models/{id}/history | Actor/timestamp/actions |
| /product-models/{id}/media | Common/variant image and classified document upload |
| /product-media/{id}/replace | New immutable attachment; archive old object |
| /product-families/{id}/import-template | Family-specific CSV/XLSX template |
| /product-families/{id}/imports | Preview and default whole-file transactional import |
| /product-models/{id}/export | Effective values; spreadsheet-injection escaping |

## Compatibility and authorization

Existing product, family, variant, inquiry, room, quotation, order, invoice and price-history routes stay supported. Existing API SKU creation attaches an explicit model. Original advanced editing remains available. Strict schemas reject unexpected keys. Governance changes require SUPER_ADMIN; ADMIN may edit allowed models/SKUs and imports. Workspace ownership checks run even when callers omit a workspace header. Read access respects catalogue/project access and published status.

Generation is limited to 500 candidates. It normalizes values, verifies configured axes, checks selected signatures and SKU limits, locks the parent model, and relies on the database unique signature as the final duplicate barrier. PostgreSQL concurrent execution is unverified locally.

## Media and imports

Production still requires google_drive and refuses local fallback. New folder paths use ProductCatalog, category/family/model internal IDs, Common/Images or variant ID folders, and classified document folders. Renaming display names does not relocate existing objects. Metadata includes provider ID/parent, checksum, original name, MIME, dimensions, upload state and scope.

CSV/XLSX import validates required headers, scope, type, unit, option, SKU, model and combination consistency before committing. Maximum 5 MB input, 500 rows and 30 MB expanded workbook; formulas and XML entity declarations are rejected. Export prefixes spreadsheet formula-leading text. Role-specific prices remain in the original pricing system; clone's explicit pricing option copies base prices, not an entire negotiated price-history schedule.

## Performance

Listing uses a lightweight response and eager relationships, and only loads paged model records for an unfiltered list. Specification filtering preloads model and SKU typed values rather than querying per SKU, then resolves inheritance in memory. Natural sorting reads lightweight identities before paging. Real-volume load tests are still required.
