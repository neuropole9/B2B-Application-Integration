# Frontend report - v5.1.0

The primary Products route now shows model cards with model number/name, inherited image, family, SKU count, variation summary and permitted price range. Family selection shows grouped models. Existing advanced family/SKU editing is retained at products/advanced and family URLs with model/advanced query parameters.

The + Add Product wizard has five steps: classification, grouped common specifications, variation axes, explicit SKU selection/manual identifiers/prices, and media/review. Category/subcategory selection filters families; changing family confirms discard and clears stale values. Preview saves a DRAFT model before attachments. Publish validates required effective attributes. Single products use one default SKU; multiple variants use configured axes.

Model detail contains Overview, Specifications, Variants, Images, Documents, Commercial and History. Shared values are edited once. The SKU matrix shows differences, supports selection, inline SKU/base-price changes, bulk price/status/warranty/stock/image assignment, soft archive and duplicate SKU. Advanced per-SKU controls remain available for additional fields. Model clone exposes shared values, structure, images, documents, commercial settings and explicit base-price choices.

Images distinguish model inheritance, SKU overrides and family inheritance. Upload, primary selection, earlier ordering, logical assignment, replacement and archive are available. Documents are classified as Datasheet, Drawing, IES, Certificate, Installation, Warranty or Other. New immutable replacement IDs preserve old snapshots/clone bytes.

SUPER_ADMIN has attribute-library creation and family binding controls including defaults, options, required/axis flags, sort and visibility. ADMIN can download family CSV/XLSX templates, preview errors and commit a valid import. Backend authorization remains authoritative.

The room product picker keeps the inquiry application locked and adds family/model filters before choosing an exact SKU. Existing quantities and multi-room assignment controls remain.

Browser evidence shows realistic specification typing retained focus, 8 combinations became 7 explicitly selected SKUs, a manual SKU persisted, and publish reached ACTIVE. Matrix/table overflow was contained at 360/390/768/1024/1440; full-page screenshots are included in verification evidence. A selected DLP1 acceptance fixture has eight variants and common media. Local automated frontend tests passed 93/93 and the TypeScript/Vite build passed.

New settings screens and matrix controls have automated component/API support and build verification; not every setting permutation was clicked in the browser. Family choices traverse the paginated API rather than silently truncating at 100 families. Production-scale UX benchmarking remains unverified.
