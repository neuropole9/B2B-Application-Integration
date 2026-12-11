You are working on the existing **AlphaNumeric B2B Platform v5.0.12**.

Your task is to perform a **production-grade audit, verification and minimal corrective patching pass**.

Do **not** rebuild this application from scratch.

Do **not** replace working architecture simply because you prefer another pattern.

Do **not** remove existing functionality.

Audit first. Patch only verified problems. Preserve existing business logic unless it directly violates the requirements below.

The final result must be maintainable, secure, deployable and backed by tests.

---

# 1. REQUIRED ROLE MODEL

The application must support these managed login levels:

## SUPER_ADMIN

SUPER_ADMIN has global visibility.

SUPER_ADMIN must be able to:

- see every admin;
- see every user;
- see every customer;
- see every project;
- see every building;
- see LIGHTING and AUTOMATION;
- create/invite new admins;
- create/invite users;
- disable/re-enable admins;
- disable/re-enable users;
- manage product catalogue data;
- manage categories;
- manage subcategories;
- manage product families;
- manage variants;
- manage dynamic specifications;
- manage product images;
- view all reports;
- transfer project ownership between administrators.

SUPER_ADMIN is the only role that may bypass administrator ownership boundaries.

---

# 2. ADMIN OWNERSHIP MODEL

Each ADMIN behaves like an isolated owner/tenant inside the same installation.

Example:

Admin 1 creates:

- Building 1
- Building 2
- Customer A
- Project A
- Project B

Admin 2 creates:

- Building 3
- Building 4
- Customer B
- Project C

Admin 3 creates:

- Customer C
- Project D

Required behavior:

Admin 1 must not see or manipulate Admin 2 or Admin 3 data.

Admin 2 must not see or manipulate Admin 1 or Admin 3 data.

Admin 3 must not see or manipulate Admin 1 or Admin 2 data.

SUPER_ADMIN can see all of them.

Backend authorization is mandatory.

Do not implement this merely by hiding frontend navigation.

Direct API calls with IDs belonging to another administrator must fail.

The primary ownership fields are:

- `users.created_by_id`
- `customers.created_by_id`
- `projects.owner_id`
- `project_users`

For ADMIN project access, require:

`project.owner_id == current_user.id`

unless current user is SUPER_ADMIN.

---

# 3. ADMIN APPLICATION ACCESS

The platform contains separate application domains:

- LIGHTING
- AUTOMATION

An ADMIN may be granted one or both.

A LIGHTING-only ADMIN must receive HTTP 403 when attempting to access an AUTOMATION endpoint through a direct API call.

Do not let ADMIN bypass `ensure_workspace()` merely because the role is ADMIN.

Only SUPER_ADMIN gets global application access.

Check:

- `backend/app/deps.py`
- `backend/app/api.py`
- `backend/app/catalog_api.py`
- `backend/app/workspace_api.py`
- `backend/app/release5_api.py`
- reports APIs
- operations APIs
- media APIs

The application selector in the frontend is not a security control.

Backend authorization is mandatory.

---

# 4. CUSTOMER OWNERSHIP

Customers require administrator ownership independently of projects.

Use:

`customers.created_by_id`

Reason:

An administrator may create a customer before creating the first project.

That customer must immediately appear for its creator but not for another administrator.

For an ADMIN, a customer is manageable when:

- `customer.created_by_id == current_user.id`

or, for legacy data,

- the customer already has a project owned by the same administrator.

SUPER_ADMIN may access every customer.

Apply this consistently to:

- customer listing;
- customer search;
- customer detail;
- customer editing;
- contacts;
- project creation from a customer;
- dashboard counts;
- reports;
- project/inquiry creation;
- autocomplete/search APIs.

Never expose another administrator's customer merely because the caller knows its UUID.

---

# 5. PROJECT OWNERSHIP

Every project must have a valid owner.

Use:

`projects.owner_id`

Admin-created projects must use that admin as owner.

Before an ADMIN creates a project for an existing customer, verify that the customer belongs to that administrator.

An ADMIN may not reassign `owner_id`.

Only SUPER_ADMIN can transfer ownership.

When transferring a project, verify the destination account:

- exists;
- status is ACTIVE;
- role is ADMIN or SUPER_ADMIN.

An arbitrary USER must never become project owner.

After ownership transfer:

- previous admin must lose project access;
- new admin must receive project access;
- SUPER_ADMIN continues to see it.

---

# 6. USER PROJECT ACCESS

Users do not obtain access merely because their account exists.

Project access must use `project_users`.

Validate:

- `project_id`
- `user_id`
- membership status
- optional `building_id`
- `workspace_scope`
- permissions

A USER must see only explicitly assigned projects.

If restricted to one building, the user must not access another building through:

- project detail;
- floor APIs;
- room APIs;
- room product APIs;
- reports;
- exports;
- project book;
- inquiries;
- quotation/order/invoice APIs.

If restricted to LIGHTING, the same user must not access AUTOMATION data from that project.

All restrictions must be server-side.

---

# 7. ADMIN AND USER INVITATION SYSTEM

Production account creation must be invitation-based.

SUPER_ADMIN may invite:

- ADMIN
- USER

ADMIN may invite:

- USER only

ADMIN may manage only users where:

`user.created_by_id == admin.id`

Do not allow an admin to invite another admin.

Do not allow Admin A to disable or edit a user created by Admin B.

---

# 8. REGISTRATION EMAIL

When SUPER_ADMIN creates an ADMIN, or ADMIN/SUPER_ADMIN creates a USER:

Collect:

- first/name;
- last name if UI supports it;
- phone number;
- email;
- role;
- application access.

Send a registration invitation to that exact email.

Email must contain:

- AlphaNumeric registration message;
- invited email;
- role;
- secure registration link;
- expiration information.

Do not email plaintext passwords.

Do not store plaintext passwords.

The token must be:

- cryptographically random;
- stored only as a hash;
- single-use;
- expiring;
- revocable.

Production must not return raw activation links or invitation tokens in API responses.

Development may return an activation link only where explicitly intended for debugging.

---

# 9. EMAIL MUST BE IMMUTABLE DURING REGISTRATION

The registration invitation is bound to the email used by the administrator.

Example:

SUPER_ADMIN creates:

`admin@example.com`

The recipient must register as:

`admin@example.com`

They must NOT be able to replace it with:

`different@example.com`

The registration page should display the email read-only.

The recipient may change:

- name;
- phone;
- password;
- confirm password.

They may not change the login email.

Apply the same rule to USER invitations.

---

# 10. ACCOUNT DISABLE / ENABLE

SUPER_ADMIN may disable:

- ADMIN
- USER

ADMIN may disable:

- only USER accounts created by that admin.

When an account is disabled:

- login must fail;
- existing authenticated sessions must stop working;
- refresh tokens/sessions must be invalidated;
- pending invitation tokens must be revoked where appropriate;
- API access must return unauthorized.

For already activated accounts:

DISABLED -> enabled -> ACTIVE.

For accounts disabled before registration was completed:

DISABLED -> enabled -> PENDING.

Then generate/resend a fresh invitation.

Never change an incomplete account directly to ACTIVE while it still contains a random placeholder password hash.

---

# 11. PRODUCT CATALOGUE ARCHITECTURE

Maintain a scalable product hierarchy.

Use:

Application  
→ Category  
→ Subcategory  
→ Product Family  
→ Sellable Variant/SKU  
→ Dynamic Specification Values  
→ Product Media

Example:

LIGHTING  
→ Indoor Lighting  
→ Downlights  
→ Premium Downlight Family  
→ DLP1 12W 3000K  
→ specifications  
→ images

Another variant can be:

DLP1 12W 4000K

Do not duplicate the whole family merely because specifications differ.

---

# 12. PRODUCT FAMILY

A Product Family represents a shared product concept.

It may contain:

- shared name;
- description;
- category;
- application;
- common documentation;
- family-level information.

Variants represent actual sellable models/SKUs.

Each variant may contain:

- SKU;
- model number;
- wattage;
- voltage;
- CCT;
- CRI;
- beam angle;
- dimensions;
- cutout;
- color;
- driver;
- IP rating;
- pricing;
- stock;
- dynamic specifications;
- image gallery.

---

# 13. DYNAMIC SPECIFICATIONS

Do not hard-code a separate database schema for every product family.

Continue using metadata-driven specification definitions.

Specifications should support:

- text;
- long text where implemented;
- integer/number;
- decimal;
- boolean;
- select;
- multi-select where implemented;
- date where implemented;
- measurement/unit types where implemented.

Metadata should support:

- label;
- key;
- category scope;
- family scope;
- application;
- required;
- allowed units;
- default;
- allowed options;
- minimum;
- maximum;
- precision;
- ordering;
- search visibility;
- catalogue visibility;
- quotation visibility;
- project-book visibility;
- room-picker visibility;
- export visibility.

Adding the next product family must not require changing Python models or React components simply to support a different list of technical specifications.

---

# 14. SIMPLE PRODUCT CREATION UX

The product-management experience must be much easier than raw database CRUD.

Recommended workflow:

### Step 1 — Application

Choose:

- LIGHTING
- AUTOMATION

### Step 2 — Category

Choose an existing category or create one inline.

### Step 3 — Subcategory

Choose/create a subcategory when required.

### Step 4 — Family

Choose an existing family or create one inline.

### Step 5 — Variant

Enter:

- name;
- model;
- SKU;
- commercial details;
- variant characteristics.

### Step 6 — Specifications

Dynamically show specifications belonging to the chosen application/category/family.

### Step 7 — Images

Upload primary and secondary product images.

### Step 8 — Review

Show a preview and save.

Do not require the user to leave the product form repeatedly just to add a missing category or family.

Use clear inline creation dialogs/drawers where appropriate.

---

# 15. PRODUCT/FAMILY UI

The current product pages, family pages and add-family screens must receive a visual/UX audit.

They should not look like raw development/admin forms.

Use:

- consistent page header;
- clear information hierarchy;
- reasonable content width;
- sections/cards;
- consistent field height;
- meaningful labels/help;
- responsive two-column layouts on desktop;
- single-column phone layout;
- visible Save/Cancel actions;
- clear empty states;
- clear validation;
- loading state;
- error state;
- archived/active state;
- image preview.

Do not introduce unnecessary rounded UI everywhere if the application's visual language uses sharper premium panels.

Preserve the existing AlphaNumeric visual identity.

---

# 16. GOOGLE DRIVE PRODUCT IMAGE STORAGE

Production product media must use Google Drive.

Production startup must fail if:

`MEDIA_STORAGE_PROVIDER != google_drive`

or the required Drive configuration is missing.

Require:

- `GOOGLE_DRIVE_CLIENT_ID`
- `GOOGLE_DRIVE_CLIENT_SECRET`
- `GOOGLE_DRIVE_REFRESH_TOKEN`
- `GOOGLE_DRIVE_ROOT_FOLDER_ID`

Keep local media provider only for:

- development;
- tests;
- migration compatibility.

Do not silently fall back to local product storage in production.

---

# 17. DRIVE FOLDER STRUCTURE

Use a predictable structure beneath the configured root folder.

For example:

`AlphaNumeric Quotation/`

then:

`lighting/`

or:

`automation/`

then:

`<sanitized-product-name>_<product-id>/`

then:

`image-1.jpg`  
`image-2.webp`  
etc.

Do not depend solely on human-readable product names because names can change.

Include the immutable product ID in the folder.

---

# 18. IMAGE METADATA

Database records for uploaded product media should preserve:

- storage provider;
- Drive file ID;
- Drive parent ID;
- storage key;
- original filename;
- stored filename;
- MIME type;
- file size;
- SHA-256;
- width;
- height;
- sort order;
- primary image flag;
- upload status;
- upload attempts;
- uploader;
- archived state.

Do not store only a Drive URL.

---

# 19. IMAGE SECURITY

Validate the actual uploaded bytes.

Allow genuine:

- JPEG
- PNG
- WebP

Do not trust only the filename extension or browser MIME header.

Apply:

- maximum file size;
- maximum image count per variant;
- duplicate checksum detection;
- safe filename sanitization.

If Drive upload succeeds but DB transaction fails:

delete the new Drive file to avoid orphan media.

If upload fails:

return a controlled error, not a fake successful image.

---

# 20. MEDIA ACCESS

Product images should be requested through an authorized backend media endpoint.

The application must authorize the caller based on:

- application;
- product visibility;
- project/catalogue permission where relevant.

Do not expose Google OAuth secrets to the frontend.

Do not make the entire Drive root publicly writable.

Do not use globally public Drive links as the authorization model.

---

# 21. GOOGLE DRIVE RECONCILIATION

Keep/use a reconciliation tool that can identify:

- database media record but missing Drive file;
- corrupt provider metadata;
- wrong provider;
- orphan states;
- migration mismatches.

Keep migration tooling for older local media if required.

---

# 22. PRODUCT IMAGE 401 ERRORS

Audit all media URLs and authentication flow for issues such as:

`401 Unauthorized /api/v1/product-media/<id>/file`

Check:

- cookies;
- `credentials: include`;
- session expiry;
- frontend image request mechanism;
- authorization;
- active workspace;
- product application scope;
- secure-file/media endpoint usage;
- reverse proxy behavior.

Do not fix a 401 by making protected files public.

Fix the authentication/access path correctly.

---

# 23. REPORT "PREPARED BY"

For project documents such as:

- quotation;
- project book;
- proposal;
- related reports;

the "Prepared by" value must represent the correct project administrator/responsible owner.

Do not simply use whichever administrator is currently logged in if that changes the historical owner attribution.

Prefer project ownership/responsible actor consistently.

Audit PDF/report code.

---

# 24. EVERY API MUST BE AUDITED

Generate OpenAPI.

Current audited application exposes approximately:

- 164 paths
- 207 HTTP operations

Recalculate after any changes.

Create an API inventory containing:

- HTTP method;
- endpoint;
- purpose;
- required role;
- required permission;
- project ownership;
- building scope;
- workspace scope;
- CSRF requirement;
- expected status codes;
- regression test.

Check all path-ID APIs against IDOR.

Examples:

`/projects/{id}`  
`/customers/{id}`  
`/buildings/{id}`  
`/rooms/{id}`  
`/inquiries/{id}`  
`/quotations/{id}`  
`/orders/{id}`  
`/invoices/{id}`  
`/product-variants/{id}`  
`/product-media/{id}`

Knowing an ID must never be enough to bypass RBAC.

---

# 25. PARENT/CHILD VALIDATION

Validate relationships on every mutation.

Examples:

- building belongs to project;
- floor belongs to building;
- room belongs to floor;
- project user belongs to intended project;
- product belongs to intended application;
- family belongs to category/application;
- specification belongs to family/category/application;
- inquiry belongs to project/building;
- quotation belongs to project/inquiry;
- order belongs to quotation/project;
- invoice belongs to order/project.

Reject invalid cross-parent IDs.

---

# 26. CUSTOMER/PROJECT SEARCH LEAKAGE

Audit search/autocomplete endpoints carefully.

Admin A must not discover Admin B's:

- customer company;
- project;
- email;
- GST;
- building;
- users;

through autocomplete or search even when the final detail endpoint is protected.

Filtering must happen in the SQL query or equivalent authoritative data layer before results are returned.

---

# 27. DASHBOARD COUNTS

Admin dashboards must show only owned data.

SUPER_ADMIN dashboard may aggregate global data.

USER dashboard must contain only assignments accessible through active memberships.

Do not compute global counts and hide individual rows afterward.

---

# 28. RESPONSIVENESS

Audit every frontend route at approximately:

- 360px phone;
- 390px phone;
- 768px tablet;
- 1024px tablet/small desktop;
- 1440px desktop.

Required:

- no unintended horizontal page overflow;
- usable forms;
- usable tables;
- dialogs stay inside viewport;
- navigation works;
- login works;
- activation works;
- product forms work;
- project pages work;
- room picker works;
- reports/download controls work.

Large desktop tables may use controlled horizontal scrolling when necessary.

---

# 29. PHONE VIEW

Specific attention must be given to phone layout.

Fix:

- clipped buttons;
- overflowing tables;
- tiny controls;
- sidebars that don't collapse;
- modal overflow;
- forms with two columns forced onto small screens;
- long product names;
- image galleries;
- project/building navigation;
- quotation tables.

Do not damage desktop layout while fixing mobile.

---

# 30. DATABASE MIGRATION

Alembic is authoritative.

The current release includes revision:

`0014_customer_ownership_hardening.py`

It adds:

`customers.created_by_id`

It must create:

- column;
- index;
- PostgreSQL foreign key;
- deterministic legacy backfill.

Verify:

empty database → `alembic upgrade head`

and:

previous production revision → `alembic upgrade head`

Do not depend on `Base.metadata.create_all()` in production.

---

# 31. LEGACY CUSTOMER BACKFILL

For existing customers, infer creator only from a deterministic existing project owner.

Do not arbitrarily assign legacy customers to whichever admin signs in first.

If customer ownership cannot be safely determined, preserve it as unassigned for SUPER_ADMIN review rather than leaking it to every ADMIN.

---

# 32. PRODUCTION SECURITY

Verify:

- strong `SECRET_KEY`;
- PostgreSQL production database;
- secure cookies;
- HTTPS;
- CSRF protection;
- access-token expiry;
- refresh-token handling;
- refresh-session invalidation;
- auth version;
- Argon2/password hashing;
- invitation token hashing;
- login throttling;
- security headers;
- HSTS;
- CSP;
- X-Content-Type-Options;
- X-Frame-Options;
- Referrer-Policy;
- Permissions-Policy.

Do not commit credentials.

Do not print credentials in logs.

Do not expose Drive OAuth secrets or SMTP passwords to the frontend bundle.

---

# 33. PRODUCTION STARTUP VALIDATION

Production must fail fast if required configuration is missing.

Check at minimum:

- SECRET_KEY;
- DATABASE_URL;
- PUBLIC_APP_URL;
- company document information;
- bank information where required;
- Drive provider;
- Drive credentials;
- SMTP configuration.

Failing early is preferable to deploying an application that silently cannot send invitations or load product images.

---

# 34. SMTP

Production requires real SMTP.

Verify:

- `EMAIL_BACKEND=smtp`
- `SMTP_HOST`
- `SMTP_PORT`
- `SMTP_USE_TLS`
- `SMTP_USERNAME`
- `SMTP_PASSWORD`
- `SMTP_FROM`

Run a real controlled test email before go-live.

Do not claim email is verified merely because the Python email function executes with SMTP disabled.

---

# 35. RENDER

Audit root:

`render.yaml`

and:

`Dockerfile`

Expected architecture:

Frontend build stage:

- Node 24
- `npm ci`
- TypeScript build
- Vite build

Runtime:

- Python 3.13
- backend requirements
- compiled frontend copied into backend/static
- Alembic run before application startup
- health endpoint exposed.

Database:

- Render PostgreSQL via `DATABASE_URL`.

Configure all `sync:false` values in Render manually.

---

# 36. REQUIRED RENDER VARIABLES

At minimum audit/configure:

`ENVIRONMENT=production`

`DATABASE_URL`

`SECRET_KEY`

`COOKIE_SECURE=true`

`BOOTSTRAP_ADMIN_EMAIL`

`BOOTSTRAP_ADMIN_PASSWORD`

`PUBLIC_APP_URL`

`COMPANY_NAME`

`COMPANY_GSTIN`

`COMPANY_PAN`

`COMPANY_ADDRESS`

`COMPANY_PHONE`

`COMPANY_EMAIL`

`BANK_NAME`

`BANK_ACCOUNT_NAME`

`BANK_ACCOUNT_NUMBER`

`BANK_IFSC`

`MEDIA_STORAGE_PROVIDER=google_drive`

`GOOGLE_DRIVE_CLIENT_ID`

`GOOGLE_DRIVE_CLIENT_SECRET`

`GOOGLE_DRIVE_REFRESH_TOKEN`

`GOOGLE_DRIVE_ROOT_FOLDER_ID`

`SMTP_HOST`

`SMTP_PORT`

`SMTP_USE_TLS`

`SMTP_USERNAME`

`SMTP_PASSWORD`

`SMTP_FROM`

Never place production secret values directly inside source-controlled `render.yaml`.

---

# 37. FRONTEND NODE VERSION

The frontend toolchain must be built using a supported Node runtime.

The repository should declare the required Node engine.

Render/Docker should use Node 24.

Do not conclude that a TypeScript failure caused by an incomplete `node_modules` directory is an application-source bug.

Always test from a clean install:

`rm -rf node_modules`

`npm ci`

`npm run build`

`npm test`

using the supported runtime.

---

# 38. FRONTEND BUILD GATE

Production release must pass:

`npm ci`

`npm run build`

`npm test`

Do not ship with TypeScript compile errors.

Do not ship using a partially populated `node_modules`.

Do not include `node_modules` in the final ZIP.

---

# 39. BACKEND TEST GATE

Run:

`python -m pytest -q`

All tests must pass.

The audited v5.0.12 baseline currently has:

**76 passing backend tests.**

Do not reduce this count by deleting failing tests.

Fix failures or document legitimately replaced coverage.

---

# 40. REQUIRED RBAC REGRESSIONS

Maintain tests proving:

### Admin isolation

Admin A cannot GET Admin B project.

Admin A cannot PATCH Admin B project.

Admin A cannot mutate Admin B inquiry.

Admin A cannot modify Admin B quotation.

Admin A cannot create an invoice/order action for Admin B.

### Customer isolation

Admin-created standalone customer is visible to creator.

Other admin receives 403.

Other admin cannot create a project using it.

### Application isolation

LIGHTING-only ADMIN receives 403 on direct AUTOMATION request.

### Ownership transfer

ADMIN receives 403 when attempting project transfer.

SUPER_ADMIN can transfer to active ADMIN.

Old owner loses access.

New owner gains access.

### Invitations

ADMIN cannot create ADMIN.

SUPER_ADMIN can create ADMIN.

ADMIN can create USER.

Other admin cannot disable that user.

### Immutable email

Activation cannot replace invitation email.

### Disable

Disabled account cannot login or refresh.

### Pending re-enable

Pending account:

invite → disable → enable

must become PENDING, then invitation resend succeeds.

---

# 41. MIGRATION TESTS

Test revision 0014 separately.

Verify:

- created_by_id column;
- backfill;
- no owner leaves null;
- migration re-entry/idempotence where the test harness intentionally exercises it.

Run full chain from empty database.

Production PostgreSQL must still receive its real migration test before deployment.

---

# 42. GOOGLE DRIVE TESTS

With real test credentials, verify:

1. create/upload one product image;
2. correct application folder;
3. correct product folder;
4. correct Drive file ID saved;
5. backend authenticated read succeeds;
6. unauthorized read fails;
7. set primary image;
8. reorder;
9. archive/delete as designed;
10. reconciliation detects missing Drive file.

Do not run destructive tests against irreplaceable production images.

Use a controlled test product/folder.

---

# 43. EMAIL TESTS

With a controlled test mailbox:

1. SUPER_ADMIN invites ADMIN.
2. Email arrives.
3. Activation link opens.
4. Email is read-only.
5. User sets name/phone/password.
6. Login succeeds.
7. SUPER_ADMIN disables account.
8. Login/session fails.
9. Re-enable.
10. Login succeeds again.

Repeat for project USER invited by ADMIN.

---

# 44. PRODUCT MANAGEMENT TEST

Create a completely new product without touching code.

Example:

Application: LIGHTING

Category: Outdoor

Subcategory: Bollard

Family: Garden Bollard X

Variant 1:

- model GBX-10
- 10W
- 3000K

Variant 2:

- model GBX-10-4K
- 10W
- 4000K

Add dynamic fields.

Upload images.

Use product in a room.

Generate relevant project document.

If adding this new family requires Python/React source changes only to support its new specification labels, the product model is still too hard-coded.

---

# 45. PDF/REPORT REGRESSION

Do not break the existing v5.0.11/v5.0.12 PDF work.

Preserve:

- aligned page frame;
- compact room/product presentation;
- seven-column BOQ;
- compact technical specification cards;
- correct primary image;
- no legacy Main Board Details block unless explicitly required;
- no duplicate products;
- clear room/product grouping;
- correct Prepared by;
- pricing permission controls.

Keep PDF tests passing.

---

# 46. FINAL CLEANUP

Before creating ZIP remove:

- `.git`
- `.pytest_cache`
- `__pycache__`
- `.pyc`
- `.pyo`
- `node_modules`
- test SQLite databases
- test media
- SMTP output files
- temporary PDFs unless intentionally part of docs
- production secrets
- local `.env`

Keep:

- `.env.example`
- documentation
- migration files
- tests
- Docker/Render configuration
- source images intentionally required by seed/import.

---

# 47. RELEASE ARTIFACTS

Generate:

1. final source ZIP;
2. SHA-256 for ZIP;
3. per-file `PACKAGE_MANIFEST.sha256`;
4. API route inventory;
5. deployment readiness report;
6. migration notes;
7. test results;
8. exact Render environment checklist.

---

# 48. REPORTING RULE

Separate all results into three categories.

## VERIFIED

Actually executed and passed.

## NOT VERIFIED

Cannot be tested without:

- credentials;
- network;
- Docker;
- PostgreSQL;
- Render;
- browser.

## FAILED

Actually executed and failed.

Never move an item from NOT VERIFIED into VERIFIED merely because the code appears correct.

---

# 49. MINIMAL PATCH RULE

Do not perform broad refactoring for appearance.

Do not rename established APIs unnecessarily.

Do not change schemas without migrations.

Do not break existing data.

Do not rewrite stable PDF, inventory, quotation or inquiry systems unless required.

For every code modification state:

- original problem;
- security/business impact;
- file changed;
- change made;
- migration required;
- test added;
- test result.

---

# 50. FINAL ACCEPTANCE CRITERIA

The application is ready for production only when all of the following are true:

- backend tests pass;
- migration chain passes;
- PostgreSQL migration passes;
- frontend clean install passes;
- frontend TypeScript/Vite build passes;
- frontend tests pass;
- Docker image builds;
- production container starts;
- health endpoint passes;
- SUPER_ADMIN/Admin/User RBAC tests pass;
- cross-admin tests pass;
- invitation flow works with real SMTP;
- Google Drive upload/read works with real OAuth;
- disabled sessions are revoked;
- mobile/tablet/desktop critical routes are visually tested;
- Render variables are configured;
- Render deployment succeeds;
- no secrets are included in the final ZIP.

Do not mark the release completely production-verified before those gates are actually executed.