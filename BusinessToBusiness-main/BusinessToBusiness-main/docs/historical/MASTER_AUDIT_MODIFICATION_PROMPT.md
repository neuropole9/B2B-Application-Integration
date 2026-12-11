# AlphaNumeric B2B — Master Audit, RBAC, Onboarding, Google Drive & Deployment Prompt

You are a senior full-stack architect, application-security engineer, QA engineer, UI/UX reviewer, database migration engineer, and deployment engineer. Work directly on the supplied **AlphaNumeric B2B** repository. Do not redesign working modules unnecessarily. Audit first, patch second, test third, and package only after validation.

## Primary outcome
Deliver a production/deploy-ready AlphaNumeric B2B application with strict server-side RBAC, project/building isolation, secure email-based onboarding, Google Drive-only production product media, maintainable catalogue administration, premium responsive UI, verified APIs, safe migrations, and documented deployment configuration.

Do not treat hidden buttons as authorization. Every restriction below must be enforced by backend queries and mutation endpoints so direct API calls cannot bypass the rules.

## 1. Roles and trust boundaries
Implement and verify these canonical roles:

### SUPER_ADMIN
- Global tenant-level administrator.
- Can see every customer, project, building, floor, room, inquiry, quotation, order, invoice, product/catalogue item and applicable audit data.
- Can create/invite ADMIN accounts and USER accounts.
- Can enable/disable ADMIN and USER accounts.
- Can manage catalogue hierarchy/products/media and global configuration.
- Can access all Lighting and Automation workspaces.

### ADMIN
- Project owner/operator, not a global administrator.
- A project created by an ADMIN must persist `project.owner_id = current_admin.id`.
- ADMIN may see/edit only projects whose `owner_id` equals the ADMIN user ID.
- Example: Admin1 creates Building1/Building2 and only Admin1 plus SUPER_ADMIN can administer them. Admin2 must not discover/read/mutate those resources, and vice versa.
- ADMIN can create buildings/floors/rooms/items inside only owned projects.
- ADMIN can create/invite USER accounts; users created by Admin1 must have `created_by_id = Admin1.id`.
- ADMIN can list/manage/disable only USER accounts they created. They cannot create ADMIN accounts, disable other ADMIN accounts, enumerate users belonging to another admin, or administer another admin’s project.
- ADMIN can create and maintain catalogue products/families/categories/variants as allowed by the application’s global catalogue policy.
- Commercial mutations (quotation discount/status/revision, order status/invoice, etc.) must verify owned-project access before changing data.

### USER
- No global project visibility.
- Must see only explicitly assigned projects, optional assigned building scope, allowed application scope (`LIGHTING`, `AUTOMATION`), and assigned permissions.
- A building-scoped USER must not receive project-wide or other-building data in APIs, reports, search, counts, exports, PDFs, or nested relationships.
- USER must never see commercial prices/documents unless the relevant project permission explicitly grants it.

## 2. Centralized authorization requirements
Create/use central authorization helpers rather than duplicating weak checks:
- `accessible_project_ids(db, user)`
- `ensure_project_access(db, user, project_id)`
- `ensure_building_access(db, user, project_id, building_id)`
- `project_permissions(...)`
- `require_project_permission(...)`
- `ensure_record_access(...)`
- `membership_scope(...)`
- `membership_workspaces(...)`

Expected semantics:
- SUPER_ADMIN: global.
- ADMIN: only `Project.owner_id == user.id` for project-scoped resources.
- USER: active `ProjectUser` membership plus building/application/permission scope.

Audit **every endpoint**, especially endpoints that call a generic `admin_required()` check. `ADMIN` membership in an `ADMIN_ROLES` set must never by itself imply global project access.

Explicitly test IDOR/BOLA attempts where Admin1 submits Admin2’s project/building/inquiry/quotation/order/invoice IDs. All must return 403/404 as appropriate and must not mutate anything.

## 3. Admin/User invitation and registration workflow
Do not have the creator choose the recipient’s permanent password.

### Creation
SUPER_ADMIN creating ADMIN, or SUPER_ADMIN/ADMIN creating USER, supplies:
- full name
- email
- phone (optional at invitation)
- role (SUPER_ADMIN may choose ADMIN/USER; ADMIN can choose USER only)
- application access

Normalize the email and enforce case-insensitive uniqueness.

Persist creator ownership with `User.created_by_id` and persist a dedicated account invitation record containing:
- target user ID
- normalized fixed email
- hashed one-time token (never plaintext token in DB)
- invited role
- status
- expiry
- consumed/revoked timestamps
- creator
- email dispatch state / last sent time

### Registration email
Send a time-limited HTTPS activation URL to the exact invited email. Production must use SMTP. Do not expose the token in ordinary logs.

### Activation page
The registration page must:
- display email as read-only/locked;
- never accept a replacement email;
- allow the recipient to update their full name and phone;
- require password and confirm-password;
- enforce the existing strong password policy;
- activate only a valid, pending, non-expired, non-revoked token whose normalized email matches the user record;
- consume the token atomically;
- invalidate older sessions/refresh tokens as appropriate;
- allow subsequent login only with that fixed email and chosen password.

The same flow applies to ADMIN and USER invitations.

Support resend. Resend must rotate/revoke prior pending tokens instead of leaving multiple valid registration links indefinitely.

## 4. Disable/re-enable lifecycle
- SUPER_ADMIN can disable/re-enable ADMIN and USER accounts.
- ADMIN can disable/re-enable only USER accounts they created.
- An ADMIN cannot disable SUPER_ADMIN, themselves, another ADMIN, or another admin’s USER.
- Disabling an account must prevent new login and invalidate active refresh/access session state as supported by the application.
- Revoke pending account/project invitations where applicable.
- Re-enable must not silently weaken password security.
- All lifecycle operations must be auditable.

## 5. Project/building/user ownership
- Every newly created project must have a valid owner.
- Existing projects must be migrated/backfilled conservatively.
- Project-user assignments must be managed only by SUPER_ADMIN or the project-owning ADMIN.
- Project-user lookup/resend/update/remove operations must perform the same project ownership check.
- Do not leak another admin’s user data through lookup endpoints.

## 6. “Prepared for / Prepared by” reports
For client project books/reports:
- `Prepared for` remains the customer/client organization.
- Add `Prepared by` using the owning ADMIN’s name (`project.owner.name`) with safe fallback to the company name.
- SUPER_ADMIN viewing a project must not overwrite the project owner attribution merely because they generated the PDF.

Preserve the approved report requirements:
- Project Overview heading.
- Complete Floor View.
- Room Configuration sections.
- Aggregated Bill of Quantities.
- Product Technical Specifications.
- Commercial History.
- Room subtotal before tax shown at room level.
- Tax appears only in the final/commercial financial summary where intended.
- Do not reintroduce unwanted Room type / Occupancy / Main Board details if the approved format excludes them.
- Use populated technical specification rows; map aliases such as Body Material → Body Materials and Burning Hours → Rated Life.

## 7. Catalogue maintainability and UI
Audit Products, Families, Categories/Subcategories, Variants and specification management.

Required experience:
- Adding a category/family/variant/product should be understandable without technical knowledge.
- Use clear grouped forms: Basic Details, Classification, Commercial, Specifications, Images.
- Application context must be explicit and cross-application data must be rejected by backend validation.
- Prevent duplicate or invalid hierarchy entries with human-readable errors.
- Preserve archived records; do not hard-delete referenced catalogue records.
- Product and Add/Edit Family pages must have consistent spacing, labels, hierarchy, empty states, loading states, responsive layout, accessible controls, and premium professional visual treatment.
- Desktop, tablet and phone must be usable without clipped controls or horizontal page overflow; wide data tables may use deliberate internal scrolling.

Do not make cosmetic UI changes that break current workflows.

## 8. Google Drive product media — production source of truth
Production setting must be `MEDIA_STORAGE_PROVIDER=google_drive`.

Required folder strategy should remain deterministic and clean, e.g.:
`<configured root>/<lighting|automation>/<safe product/family folder>/<image file>`

Requirements:
- Validate JPEG/PNG/WebP and size/count limits.
- Persist Drive file ID, folder/parent ID, storage key, checksum, size, MIME type, sort order and primary flag as supported by current schema.
- Backend media endpoint should stream/proxy the private Drive object; never expose Drive OAuth credentials or assume public Drive links.
- Reads/deletes/primary-image operations must use the media row’s storage provider safely.
- Production must not silently fall back to local storage when Drive is selected but credentials are invalid.
- Keep the existing local→Drive migration/reconciliation tooling and document how to migrate legacy local media before switching fully to Drive.
- Verify required dependencies (`google-api-python-client`, `google-auth-httplib2`) are pinned in backend requirements.
- Validate Drive client ID, client secret, refresh token and root folder ID in deployment secrets.

## 9. Email configuration
Production must use SMTP, not console email.
Verify/document:
- SMTP host
- port
- username
- password/app password
- from address
- TLS setting
- frontend/base URL used to create activation links

If SMTP is unavailable in local development, a manual activation link may be returned only as a development fallback. Do not expose manual links in production responses.

## 10. API audit
Inventory all FastAPI routes and test at minimum:
- auth login/me/refresh/logout/change password
- invitation info + activation + resend
- user invite/list/status lifecycle
- project list/detail/create/update
- project user add/update/resend/access lifecycle
- building/floor/room CRUD
- customers/partners
- inquiries/BOQ/quotation generation/revision/status
- orders/invoices/status/PDF
- catalogue hierarchy CRUD
- product variant CRUD
- dynamic specs
- media upload/list/primary/read/delete
- dashboards/search
- reports/PDF endpoints
- operations modules

For each applicable endpoint test:
- unauthenticated → 401
- wrong role → 403
- wrong admin owner → 403
- wrong user membership/building/app → 403
- valid caller → expected 2xx
- invalid payload → useful 4xx
- missing resource → 404
- CSRF protection on state-changing cookie/session flows as designed

Do not report an endpoint as verified merely because it imports.

## 11. Database migrations
Create a forward migration for the new ownership/invitation schema.
- Must work on an existing database upgraded from revision 0012.
- Must also survive this repository’s historical migration behavior where the initial migration uses current `Base.metadata` for a fresh database.
- Avoid duplicate columns/tables/indexes on a clean install; inspect before creating when necessary.
- PostgreSQL production must receive the intended foreign keys/indexes.
- Test `alembic upgrade head` on a clean temporary database.

## 12. Security requirements
- Passwords: Argon2id/current established secure hashing only.
- Invitation tokens: random, high entropy, DB stores only hash.
- Normalize emails consistently.
- No secrets committed to repository or ZIP.
- No cross-admin IDOR/BOLA.
- No authorization based only on frontend route visibility.
- Preserve audit logs for privileged changes.
- Avoid user enumeration through invitation/login responses where practical.
- Sanitize uploaded filenames and continue MIME/content validation.
- Do not expose Google OAuth refresh token/client secret to frontend.

## 13. Responsive/premium UX QA
Audit every route at representative widths around 1440, 1024, 768, 390 px.
Prioritize:
- Login
- Activation/registration
- Dashboard
- Customers
- Projects/project detail
- Building/floor/room detail
- Products catalogue
- Product/family editor
- Access Management
- Inquiry wizard
- Quotations/orders/invoices
- Settings/operations

Keep visual language consistent: strong hierarchy, deliberate spacing, professional cards/tables/forms, readable labels, clear destructive actions, useful empty/error/loading states and touch targets.

## 14. Deployment readiness
Target the existing repository deployment architecture (Render/Docker/PostgreSQL/frontend build).
Verify:
- backend requirements install cleanly;
- frontend install uses lockfile (`npm ci`) and `npm run build` succeeds;
- backend tests all pass;
- Alembic reaches head;
- Render environment sets Google Drive + SMTP + database + application URLs/secrets;
- CORS/cookie/secure settings are correct for production domains;
- bootstrap creates/maintains a SUPER_ADMIN, never a globally privileged ordinary ADMIN;
- health endpoint succeeds after migration/startup;
- no `.env`, OAuth secret, SMTP password, DB password, local DB, `node_modules`, caches or test artifacts are packaged.

## 15. Required automated regression scenarios
Add/retain tests for these exact cases:
1. Super Admin sees projects from Admin1 and Admin2.
2. Admin1 sees only Admin1 projects.
3. Admin2 cannot GET/PATCH/delete Admin1 project/building resources by guessing IDs.
4. Admin1 cannot mutate Admin2 quotation/order/invoice IDs.
5. Admin1 creates User1; Admin1 can see/disable User1; Admin2 cannot see/disable User1.
6. Admin cannot create an ADMIN invitation; SUPER_ADMIN can.
7. Invited email is immutable during activation.
8. Invitee can change name/phone and choose password.
9. Login works using the same invited email and chosen password.
10. Disabled account cannot authenticate and existing refresh sessions are invalidated.
11. Building-scoped USER cannot receive another building in API/report data.
12. Workspace-scoped USER cannot cross LIGHTING/AUTOMATION.
13. Product upload goes through the configured Google Drive provider in production mode.
14. PDF/report ownership attribution uses project owner as Prepared by.

## 16. Validation evidence and delivery
Before packaging, run and record:
- backend full pytest suite;
- migration upgrade to head on clean DB;
- frontend `npm ci` then `npm run build` and frontend tests if present;
- representative API smoke tests for invitation activation and RBAC denial cases;
- production configuration review.

If the execution environment prevents a validation step (for example no outbound package registry access), state that exact limitation. Never label an unexecuted check as passed.

Final delivery must include:
- modified source code only where required;
- migration(s);
- tests;
- updated `.env.example` and Render/Docker configuration without secrets;
- deployment/readiness report listing passed checks and any external prerequisites;
- this master prompt/documentation;
- one clean ZIP without caches, `node_modules`, virtualenvs, `.git`, local databases, credentials, or generated junk.
