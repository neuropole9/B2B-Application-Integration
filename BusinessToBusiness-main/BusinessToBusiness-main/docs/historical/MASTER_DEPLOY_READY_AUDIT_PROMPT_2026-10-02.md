# AlphaNumeric B2B — Master Deploy-Ready Audit & Patch Prompt

Use this prompt against the **current repository**. Do not rewrite the application from scratch and do not remove working features. Audit first, patch only verified gaps, add regressions for every security/data-isolation fix, and do not call the build deploy-ready unless all executable gates that can run in the target environment pass.

## 1. Target architecture and non-negotiable RBAC

The platform has exactly three managed account tiers for this workflow:

- **SUPER_ADMIN**: global visibility across every admin, customer, project, building, application, product and managed account. Can create/invite admins and users, disable/re-enable admins/users, transfer project ownership, manage catalogue/product hierarchy and inspect every project.
- **ADMIN**: tenant-like ownership boundary. An admin sees and changes only customers/projects/buildings created/owned by that admin, plus users that admin created. The admin may create buildings, floors, rooms, products/catalogue data and project users only inside the admin's authorized applications. An admin must never access another admin's customer/project by guessing IDs or calling APIs directly.
- **USER**: sees only projects/buildings/applications explicitly assigned through `project_users`; building and application restrictions must be applied server-side on every read/write/report endpoint. A disabled user must immediately lose login/session/refresh access.

### Mandatory backend enforcement points

Audit and preserve these ownership primitives:

- `users.created_by_id`: creator relationship for managed ADMIN/USER accounts.
- `customers.created_by_id`: creator relationship so a newly-created customer is still visible to its admin before the first project exists.
- `projects.owner_id`: authoritative administrator owner.
- `project_users`: user-to-project membership with `building_id`, `workspace_scope`, permissions and status.

Check `backend/app/api.py`, `backend/app/deps.py`, `backend/app/workspace_api.py`, `backend/app/release_api.py`, `backend/app/release5_api.py`, `backend/app/operations_api.py`, `backend/app/reports_api.py` and every other router for the following invariants:

1. `SUPER_ADMIN` bypasses ownership/application restrictions only where global access is intended.
2. `ADMIN` does **not** bypass workspace restrictions. `ensure_workspace()` must validate admin grants too; only SUPER_ADMIN is globally exempt.
3. All project access for ADMIN must require `project.owner_id == current_user.id`.
4. All customer read/update/contact/project-create operations for ADMIN must require either `customer.created_by_id == current_user.id` or an owned project for that customer.
5. Project ownership transfer is SUPER_ADMIN-only. The new owner must exist, be ACTIVE, and have role ADMIN or SUPER_ADMIN.
6. Never trust frontend hiding. Every authorization rule must return 403 from direct API calls.
7. No cross-admin information may leak through search, counts, dashboard summaries, reports, exports, activities, nested relationships, IDs, autocomplete or error messages.
8. USER membership must be ACTIVE, project matched, building matched when scoped, application matched, and required permission present for the operation.

## 2. Admin and user invitation/registration lifecycle

Managed accounts must be invite-only in production.

### Creation rules

- SUPER_ADMIN can invite ADMIN or USER.
- ADMIN can invite USER only.
- ADMIN can manage only USER accounts where `created_by_id == admin.id`.
- Email is normalized and unique.
- The invitation is bound permanently to the exact invited email. Registration must not permit replacing/changing it.
- Invite form/data supports name, email, phone, role and application access.
- The recipient follows the emailed activation link and may enter/update name, phone, password and confirm password. Email is read-only.
- Password must be hashed; never log or persist plaintext password.
- Invitation tokens are random, stored only as hashes, single-use, expiring, revocable and rate-limited.

### Email behavior

Audit `backend/app/api.py`, `backend/app/onboarding.py`, `backend/app/config.py`, `.env.example` and Render variables.

Production requires SMTP configuration. Email must contain:

- recipient's fixed login email;
- account role;
- secure activation URL using `PUBLIC_APP_URL`;
- expiration information;
- no plaintext password.

Production API responses must never expose raw activation tokens/links.

### Disable/re-enable behavior

- Disabling increments auth version, removes refresh sessions and revokes pending invitations.
- Disabled account cannot login, refresh or continue an old session.
- Activated account re-enabled by an authorized manager returns to ACTIVE.
- Account disabled before completing registration returns to PENDING when re-enabled, then can receive a freshly issued invitation. Do not activate a placeholder-password account.

## 3. Project/building ownership and "Prepared by"

- Every new project must have a valid `owner_id`.
- Admin-created projects use that admin as owner.
- A project created against a customer must pass customer ownership validation first.
- Admin cannot transfer its project to another admin; SUPER_ADMIN can.
- All reports/quotations/project books that display "Prepared by" or equivalent salesperson/admin attribution must derive it from the project/admin owner or the documented responsible actor consistently. Do not use whichever admin happens to be logged in if that would rewrite historical attribution.
- If production has legacy active projects with missing owners, deployment/migration/preflight must identify them; do not silently expose them to all admins.

## 4. Catalogue/product hierarchy — simple maintenance model

Keep the existing scalable hierarchy and make creation easy:

`Application (LIGHTING/AUTOMATION) -> Category -> Subcategory (nested Category) -> Product Family -> Sellable Product Variant -> Dynamic Specification Values -> Product Media`

The family is the shared product concept. A variant is the actual SKU/model. Do not create a separate table for every product type.

### Product creation UX

Audit frontend pages and backend APIs so an admin with the required application can:

1. choose application;
2. choose or create category/subcategory inline;
3. choose or create family inline;
4. create one or multiple variants/SKUs;
5. receive only applicable dynamic specifications based on application/category/family;
6. upload primary/additional images;
7. save commercial data and status;
8. duplicate an existing variant as a starting point where supported;
9. validate duplicate SKU/model and invalid spec keys clearly.

Specifications remain metadata-driven using `ProductSpecDefinition`/value validation. No hard-coded DLP1/CA1-only form logic should be required to support a new family. Maintain types, required flags, units, allowed values, ordering, visibility/search/export flags, min/max and precision.

## 5. Google Drive — production source of product images

Production must use Google Drive only for product media. Local storage may remain only for development/migration compatibility.

Audit `backend/app/media_storage.py`, `backend/app/release5_api.py`, `backend/app/media_access.py`, startup checks and migration/reconciliation scripts.

Required production behavior:

- `MEDIA_STORAGE_PROVIDER=google_drive` or startup fails.
- Require `GOOGLE_DRIVE_CLIENT_ID`, `GOOGLE_DRIVE_CLIENT_SECRET`, `GOOGLE_DRIVE_REFRESH_TOKEN`, `GOOGLE_DRIVE_ROOT_FOLDER_ID`.
- Root folder is configured externally. Inside it use deterministic clean folders: `<application>/<sanitized product name>_<product id>/image-N.ext`.
- Store provider file ID, parent ID, provider, storage key, SHA-256 checksum, original/stored filename, MIME, byte size, dimensions, sort order, primary flag and upload state in DB.
- Validate actual image bytes, not only extension. Allow genuine JPEG/PNG/WebP. Enforce size/count limits.
- Detect duplicate exact image by checksum.
- On DB failure after Drive upload, delete the just-uploaded orphan.
- Reads are authorized through backend media endpoints; do not make Drive files publicly writable or expose credentials.
- Delete/archive and reorder/primary-image operations must remain consistent between DB and Drive.
- Reconciliation script must detect DB-without-Drive and Drive/storage mismatches.

## 6. API audit

Generate OpenAPI and inventory every HTTP operation. For each operation record:

- method/path;
- required role/permission;
- ownership scope;
- project/building/application boundary;
- CSRF requirement for cookie-authenticated mutations;
- expected success/error behavior;
- regression test coverage.

Pay special attention to IDs embedded in paths because an attacker can call them directly. Validate parent-child relationships: building belongs to project; floor to building; room to floor; product/family/category to application; inquiry/quotation/order/invoice to project/building/application.

Return 404 when the resource genuinely does not exist and 403 when it exists but the caller is unauthorized, without returning sensitive payloads first.

## 7. Frontend premium UX and responsive audit

Do not change the business logic merely for styling. Audit every route at desktop, tablet and phone widths.

Priority screens:

- login / activation / password flows;
- dashboard;
- customers/projects/project detail/buildings/floors/rooms;
- user/admin management and invitation dialogs;
- products/catalogue/family/category/specification management;
- add family / add category / add variant forms;
- media upload/reorder/primary image;
- inquiry wizard / room product picker;
- quotations/orders/invoices/reports.

Requirements:

- premium, consistent spacing, typography, hierarchy and form widths;
- no horizontal overflow on normal phone widths;
- tables convert to scroll/card patterns instead of clipping controls;
- dialogs fit viewport and scroll internally;
- primary actions obvious and consistent;
- product/family pages must not look like raw admin forms; use clear sections and progressive disclosure;
- loading, empty, validation, disabled and API-error states are visible;
- destructive/permission-changing actions require intentional confirmation;
- do not rely on color alone for status;
- images use stable aspect ratios/fallbacks and authorized backend URLs.

## 8. Database migrations

Alembic is authoritative in production.

- Run all revisions from empty DB to head.
- Upgrade an existing database from previous head.
- Revision 0014 adds `customers.created_by_id`, index, FK on supported production DB, and deterministic backfill from existing project owner.
- Migration must be safe for PostgreSQL; SQLite migration tests may skip unsupported ALTER-FK operations while still testing schema/backfill logic.
- Never use `Base.metadata.create_all()` as production migration replacement.

## 9. Production startup / security

Audit startup guards and environment examples:

- production `SECRET_KEY` must not be default/weak;
- PostgreSQL URL expected for production;
- secure cookies enabled behind HTTPS;
- allowed/public URLs are correct;
- SMTP mandatory in production;
- Drive mandatory in production;
- company/bank fields required by documents are configured;
- CORS not broadly enabled in production;
- CSRF on all cookie-authenticated mutations;
- JWT/refresh rotation and auth-version invalidation retained;
- Argon2/password hashing retained;
- security headers retained (CSP, HSTS, frame denial, nosniff, referrer/permissions policy);
- no secrets committed to repo, logs or frontend bundle.

## 10. Deployment targets

### Render

Audit root `render.yaml` and root `Dockerfile`:

- frontend builds in Node 24 stage;
- backend runs Python 3.13;
- startup runs Alembic before serving;
- `/health` succeeds only after app can start;
- PostgreSQL linked through `DATABASE_URL`;
- required Drive/SMTP/company/public URL variables are `sync:false` secrets/config;
- persistent local disk is not treated as the authoritative production product-image store.

### Frontend runtime

`frontend/package.json` must declare a supported Node engine. Current toolchain should be built with Node 24 in Docker/Render. If validating locally, use the exact supported Node patch family rather than an older Node 22 runtime.

## 11. Mandatory release tests

Do not report success until these pass in the environment where they can be executed:

1. `python -m pytest -q` — all backend tests.
2. Alembic empty DB -> head.
3. Alembic previous production revision -> head.
4. Generate OpenAPI without import errors.
5. `npm ci` using supported Node runtime.
6. `npm run build`.
7. `npm test`.
8. Docker image build.
9. Container startup with production-like PostgreSQL.
10. SMTP smoke test to a controlled mailbox.
11. Google Drive upload/read/delete/reconcile smoke test using the real deployment credentials.
12. Responsive browser smoke test at phone/tablet/desktop widths.

Add targeted regressions for:

- Admin A cannot view/edit Admin B customer/project/building.
- Standalone customer remains visible to creator before any project.
- Admin with LIGHTING only gets 403 for AUTOMATION direct API.
- Only SUPER_ADMIN can transfer project ownership.
- ADMIN cannot create ADMIN.
- ADMIN cannot disable another admin's user.
- invitation email cannot be changed during activation.
- disabled account loses active/refresh sessions.
- pending disabled account re-enable returns PENDING and can resend invitation.
- user building/application membership limits reports and mutations.
- product image upload requires authorized application and persists Drive metadata.

## 12. Release output

Produce:

- patched source only (no `.git`, `node_modules`, caches, local DBs, credentials, generated email files or test media);
- updated Alembic revision(s);
- test results;
- OpenAPI route inventory;
- deployment readiness report listing **verified**, **not verifiable without external credentials**, and **failed** gates separately;
- exact Render environment-variable checklist;
- SHA-256 manifest for the shipped files;
- final ZIP.

Never claim SMTP, Google Drive, Render deployment, Docker build or frontend build has passed unless it was actually executed with the required runtime/credentials. A local unit-test pass is not equivalent to those external deployment gates.
