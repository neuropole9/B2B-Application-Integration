# Catalogue architecture audit - v5.1.0

The supplied product catalogue upgrade attachment is the user's requested specification. Other deployment reports and prompt documents are reference material; their claims were not treated as proof that deployment had passed.

## Existing implementation and preservation decisions

The prior v5.0.12 review supplied the corrected baseline. The application already used FastAPI/SQLAlchemy, React/TypeScript, ProductFamily -> Product SKU, typed ProductSpecDefinition/ProductSpecValue, effective dated prices, media providers, room products, inquiries and PDF services. The application was extended in place.

Product IDs, SKU relationships, financial calculations and price history remain intact. Families still define template scope. The prior Product row remains the SKU to preserve room, quotation, order and invoice foreign keys. A ProductModel row now sits between a family and its SKUs. The existing scoped specification definition is reused as a family binding to the new attribute library, rather than introducing a competing specification system.

## Findings addressed

| Finding | Resolution |
|---|---|
| Model and sellable SKU information mixed | Explicit ProductModel, common value table and variant overrides |
| Repeated common specifications | Save shared values once; import hoists identical non-axis values |
| Unknown specification PATCH failures | Family validation with structured 422 location/message/code; strict payloads |
| Equivalent attribute naming drift | Canonical aliases plus unique reusable attribute codes |
| Uncontrolled template editing | SUPER_ADMIN governance enforced in backend, independent of wildcard permission |
| Combinatorial SKU work | Preview-first Cartesian generator and explicit selected signatures |
| Duplicate combinations | Normalized signature and database unique(model, signature) |
| Catalogue name changes alter older technical documents | Quotation catalogue snapshots and snapshot-aware PDF resolver |
| Common media copied to each SKU | Inherited objects and logical aliases; original provider bytes retained |
| SKU datasheet hides shared image | Inheritance resolves independently by media class |
| Old family bookmarks show a flat SKU collection | Family route shows grouped model cards; advanced SKU query stays compatible |
| Dynamic form remount/focus risk | Stable attribute components and IDs; realistic typing test and browser check |
| Spreadsheet unsafe/unexplained errors | File/row limits, formula/XML checks, transactional validation and row errors |

## Scope and risks

Schema constraints cover model/family/workspace ownership and variant/model/family ownership. API checks cover users, workspace, configured family attributes, options, units, mass assignment and media scope. Existing commercial fields stay outside the technical attribute resolver. Old imports/API writes still attach legacy SKUs to explicit models.

Tests establish local behavior, not proof of a production migration or live Drive permissions. PostgreSQL DDL compilation does not substitute for running migrations on PostgreSQL. Reports from the earlier release are archived under docs/historical and are not the v5.1.0 acceptance result.

See Backend-API-Report.md, Frontend-Report.md, Migration-Report.md and Test-Report.md for implementation and validation details.
