> Historical report supplied in the newer input. Its test totals, browser counts and PDF limitations are superseded by [RECHECK_2026-10-01.md](RECHECK_2026-10-01.md). Use that report for this release.

# AlphaNumeric B2B — change and verification report

Date: 2026-10-01. Source: the supplied application ZIP and audit instructions.

## Outcome and limits

The release adds shared customer onboarding, one normalized account across explicit assignments, independently scoped project permissions, customer room/selection editing, immediate suspension/account revocation, and shared authenticated media loading. It preserves the stack, dependency versions, branding, catalogue hierarchy, commercial calculations, Docker structure and existing PDF visual format.

Local frontend tests and TypeScript/production build pass. The backend suite has **56 passed, 5 failed**; the five remaining failures concern PDF tests already failing in the original archive. They are listed below rather than presented as a passing suite. All newly added backend tests pass. This is a tested release candidate, not a claim that the deployed system, real inbox delivery or the reported production media objects have been verified.

Real SMTP/inbox delivery, deployed cookies/proxy behavior, the six reported media records/backing objects, Drive connectivity, mounted production storage and PostgreSQL migration execution are **blocked** because no authorized running production/staging environment was supplied. No original image was guessed or fabricated as recovery.

## Original behavior confirmed

- Invitations generated `/activate?token=…`; the frontend lacked an activation route.
- Project assignment generated a temporary password without dependable email onboarding. The wizard and Project Access used different account/access defaults.
- The wizard’s selected building became the customer access boundary implicitly.
- Several room and room-selection operations were admin-only; frontend controls depended on global role rather than the actual assignment.
- Login navigated to the Lighting dashboard even for customer/Automation-only accounts.
- `/file` used a local filesystem path while `/secure-file` resolved a recorded provider with different authorization. Native image requests bypassed the API refresh wrapper.
- Overlapping CSS produced an unusable narrow sidebar and rendered overflow in login, dashboard, room actions, wizard BOQ, Project Access and RMA states.
- Original backend tests: 36 passed, 6 failed. A quotation PDF raised TypeError because a KeepTogether flowable was treated as an iterable. The small append fix removes that crash without changing its design.

The implementation focused on shared onboarding/auth/media helpers, assignment-level permission checks, safe room/selection operations and measured CSS changes. No dependency upgrade or framework replacement was made.

## Account and access behavior

Email is trimmed and compared case-insensitively. Migration 0012 enforces normalized uniqueness and refuses to merge conflicting existing accounts. Admins must look up and explicitly confirm an existing account before linking it; its ID, password, role and other project memberships are preserved. An established account receives a project/login notification instructing it to use existing credentials.

New assignments default to all buildings. A specific building is an explicit choice. New assignments store their own Lighting/Automation grants; legacy null application scope retains the old account capabilities. Existing restricted buildings and old permission lists are not broadened by migration. Restoring a membership and re-enabling an account are separate, explicit actions.

Project owner/editor permissions cover room/selection management, catalogue browsing, documents, reports, customer commercial documents/prices, requests, proposal decisions and quotation acceptance. Read-only and custom profiles are editable. Wildcards and global catalogue/staff/price administration cannot be assigned through Project Access.

Setup links are single-use and consumed only on password submission. Resend invalidates pending links. Temporary credentials are available for a new account or explicit pending-credential reissue, default to 24 hours, are stored only as hashes, rotate on reissue and cannot open project APIs before password change. Only account/session operations needed for onboarding/sign-out are allowed before that change. Account disabling revokes refresh sessions and advances the authentication version; re-enabling does not revive old access tokens.

SMTP dispatch commits saved access first. Failure returns accurate admin feedback and a readable manual setup link with an explicit Copy action, when a setup link is appropriate. Temporary passwords are never returned for clipboard recovery; use Resend to switch to a fresh setup link or explicit reissue. SMTP acceptance is recorded separately from verified inbox delivery.

Customer room payloads use allowlists; actual project/building ownership is resolved from the database. Quantity/notes/variant edits update current selections and editable draft requirements together. Initialized empty selections cannot resurrect historical requirements. Submitted or quoted linked requirements return a clear revision-required conflict; issued quotation/invoice item snapshots are not rewritten. Archive is refused when a room has dependent selections/requirements.

## Configuration and migration

Keep actual secrets in the existing environment/secret manager. Example values below are placeholders:

```dotenv
PUBLIC_APP_URL=https://portal.your-domain.example
ALLOWED_ORIGINS=https://portal.your-domain.example
COOKIE_SECURE=true
INVITATION_EXPIRY_HOURS=24
TEMPORARY_PASSWORD_EXPIRY_HOURS=24
EMAIL_BACKEND=smtp
SMTP_HOST=smtp.your-domain.example
SMTP_PORT=587
SMTP_USERNAME=YOUR_SMTP_USERNAME
SMTP_PASSWORD=YOUR_SMTP_SECRET
SMTP_USE_TLS=true
SMTP_FROM=noreply@your-domain.example
MEDIA_ROOT=/app/media
MEDIA_STORAGE_PROVIDER=local
```

Onboarding sends readable text and HTML via SMTP. Console/file email backends do not persist onboarding credentials; absent SMTP produces admin recovery feedback. Configure a sender accepted by the mail provider, validate SMTP acceptance, then verify receipt and link activation in a real inbox. Production PUBLIC_APP_URL must be the correct trusted HTTPS frontend URL. Retain HttpOnly cookies and same-origin proxying; do not put tokens in image URLs.

Drive may be used as the default provider by setting MEDIA_STORAGE_PROVIDER=google_drive and the existing GOOGLE_DRIVE_CLIENT_ID, GOOGLE_DRIVE_CLIENT_SECRET, GOOGLE_DRIVE_REFRESH_TOKEN and GOOGLE_DRIVE_ROOT_FOLDER_ID secrets. Every media row still resolves its own recorded provider; local bytes remain readable if the default changes.

For a local development database, from `backend/` in the configured virtual environment:

```bash
alembic current
alembic upgrade head
alembic current
```

Expected head: `0012`. Before migration, resolve any normalized email collision through an explicit account-ownership review; the migration aborts without choosing or merging accounts. Existing established password hashes and building restrictions are retained. Undated legacy mandatory-change credentials are expired so an admin must resend/reissue them explicitly.

Migration validation performed: a clean SQLite database upgraded from base to 0012; isolated old-schema tests verified preservation of hashes/restricted suspended membership, normalized uniqueness, collision refusal and safe synthetic downgrade. PostgreSQL execution is blocked; validate 0012 on a staging clone of the deployed PostgreSQL database before release. The existing Docker configuration uses PostgreSQL 18; local SQLite testing is not a substitute for that staging check.

## Safe deployment and rollback

Use the existing project directory and `.env`/secret settings. Back up the live database, the mounted media contents and any Drive objects separately; keep these backups private and outside the release ZIP. Preserve the currently running app image/tag for rollback. Schedule migration/restart in a maintenance window.

Example Docker commands, executed by the operator with the existing deployment credentials:

```bash
mkdir -p /secure/backups/alphanumeric
# Custom-format DB backup; do not publish it with the application.
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > /secure/backups/alphanumeric/pre-0012.dump
# Archive the actual mounted media, not only the source-tree files.
docker compose exec -T app tar -C /app/media -cf - . > /secure/backups/alphanumeric/pre-0012-media.tar
# Build, stop writes, and run the migration against the existing database.
docker compose build app
docker compose stop app
docker compose run --rm --no-deps app alembic current
docker compose run --rm --no-deps app alembic upgrade head
docker compose up -d --no-deps app
docker compose exec -T app alembic current
```

The existing start script also executes `alembic upgrade head` before startup. After restart, verify `/health/ready`, both applications, customer/admin login, setup/temporary onboarding, scope, suspension/disable, media, reports and commercial workflows. Leave bootstrap credentials blank for an existing installation. Do not reseed production.

Rollback: stop application writes; use a tested recovery procedure to restore the private pre-migration database snapshot and matching media/provider state, then run the preserved prior app image with its prior configuration. Restore into an isolated replacement database first and switch only after validation. Do not overwrite live storage with an unverified source folder. Migration downgrade refuses when project-only invitations would be discarded; normal rollback should use the coherent backup and prior image. Revoke/rotate sessions as part of a rollback that restores earlier account state.

No command here deletes volumes, wipes media, drops production tables or recreates seeded customers. Never use `docker compose down -v` for this deployment.

`media_data:/app/media` mounts over files at that image path. An existing named volume can mask files copied by the Docker build; rebuilding does not restore absent volume bytes. Render similarly mounts a persistent disk at `/app/media`. The current deployed contents were not available. If reconciliation identifies missing local objects, recover only the exact verified original bytes into the recorded relative keys with path containment, correct ownership and a backup. A fresh Docker volume can initialize from image contents; that is different from the contents of an already existing volume.

## Reported 401/404 media diagnosis

Confirmed source findings: the two media aliases had incompatible local/provider resolution and authorization; native image tags could receive an expired-cookie 401 without triggering JavaScript refresh. Both aliases now share the private recorded-provider handler. Cards, pickers, thumbnails, model galleries and zoom views use a shared authenticated loader, deduplicate active fetches, refresh once, revoke object URLs and show stable Image unavailable states. A missing image does not cause logout or repeated retries.

The unspecified production 401 cannot be attributed to a particular request without its network trace. An initial signed-out `/auth/me` 401 is expected. On the real system, inspect the failing request’s cookie presence/expiry, frontend/API origin, HTTPS Secure/SameSite handling, proxy forwarding and the single refresh result. Do not assume it has the same cause as the six 404s.

For each exact reported ID, live record existence, archived/upload state, relationship/application, recorded provider/key/object ID, backing-object existence, resolved MEDIA_ROOT and mounted-volume contents are blocked:

| Media ID | Live record/provider/object result |
|---|---|
| e2ee41b6-4975-4bef-85b9-e6e64c5329c3 | Blocked: live database and deployed storage unavailable |
| f2e0f907-aa4e-4e47-afd6-5aee2b93874d | Blocked: live database and deployed storage unavailable |
| d170d92f-c221-4a29-8729-9c9d77bbb4b8 | Blocked: live database and deployed storage unavailable |
| f17a3873-50aa-4dc4-bf58-74af5a90334b | Blocked: live database and deployed storage unavailable |
| 89037838-96e3-4e88-99d5-1cb9bb933aad | Blocked: live database and deployed storage unavailable |
| 6119fe67-654b-403c-b996-0092e30485dd | Blocked: live database and deployed storage unavailable |

No verified original filenames/backing objects can be named as unrecoverable from these UUIDs alone. Their absence from source paths does not prove that their database records or deployed objects are missing. The archived backup dumps were preserved in the original ZIP and excluded from this release; they are not asserted to represent current production state.

Run the read-only diagnostic from `backend/` against the actual configured database/storage, or with `docker compose exec -T app` followed by this command:

```bash
python scripts/reconcile_media.py --dry-run \
  --id e2ee41b6-4975-4bef-85b9-e6e64c5329c3 \
  --id f2e0f907-aa4e-4e47-afd6-5aee2b93874d \
  --id d170d92f-c221-4a29-8729-9c9d77bbb4b8 \
  --id f17a3873-50aa-4dc4-bf58-74af5a90334b \
  --id 89037838-96e3-4e88-99d5-1cb9bb933aad \
  --id 6119fe67-654b-403c-b996-0092e30485dd
```

The script reports resolved media root, row/relationship/application/provider metadata and object checks without deleting records. Exit 0 means ready; 1 means missing/not-ready/archived/orphan results; 2 means provider errors. Keep diagnostics admin-only because keys/object IDs are operational metadata. Recover/re-upload originals only after a verified missing-object diagnosis; never match replacement bytes by a similar filename alone.

## Actual tests and builds

Commands run from the repository root/backend/frontend as appropriate; use the installed original dependency versions:

```bash
PYTHONPATH=.:backend python -m pytest -q backend/tests
cd frontend
npm ci
npm test
npm run build
```

| Check | Actual result |
|---|---|
| Original backend baseline | 36 passed, 6 failed |
| Updated full backend suite | 56 passed, 5 failed; 5 dependency warnings |
| New backend access/migration/provider tests | All 19 pass |
| Frontend | 84 passed across 9 files (original 61 plus 23 new regressions) |
| TypeScript | Passed via `tsc -b`, included in the build script |
| Vite production build | Passed; dependency versions unchanged |
| Clean Alembic install | SQLite base → 0012 passed |
| Migration preservation/collision tests | Passed on isolated synthetic SQLite schemas |
| Browser | 618 page/state/width observations; no JavaScript page errors; demonstrated overflow repaired and relevant states rechecked |
| PostgreSQL, real SMTP/inbox, production media/cookies | Blocked as described above |

Remaining original PDF failures:

1. `test_project_book_uses_cards_room_subtotal_and_tax_only_in_final_summary`: expects headings/content not emitted by the supplied report format.
2. `test_technical_aliases_and_two_compact_cards`: expects the unsupported `Body Materials` technical alias.
3. `test_room_and_floor_sheets_show_client_location_and_product_counts_only`: expects Room type/Occupancy/board information to be absent although the supplied format includes it.
4. `test_long_protocol_value_paginates_without_clipping`: passes a KeepTogether object to a list-oriented build API; the test fails before its pagination assertion.
5. `test_exact_project_workspace_103_unit_commercial_lifecycle_is_scoped_and_idempotent`: commercial generation, calculations, distinct quotation/invoice PDFs and snapshot assertions now proceed, but the supplied project book lacks the expected `Project Overview` heading.

These tests were not removed, skipped or rewritten to hide failures. The original quotation append crash is fixed; its dedicated trailing-page regression now passes. The PDF format was preserved rather than redesigned to match incompatible expectations. Very long technical-card pagination still requires a separate PDF-format decision and is not claimed to pass.

## Browser verification matrix

Chromium rendered the actual Vite/FastAPI application with controlled synthetic fixtures at 320, 390, 430, 768, 1024 and 1440px (portrait height 860px), plus a 768×390 landscape room-dialog check. No synthetic data was inserted into production. Measurements checked document/body width, contained table/tab scrolling, loading completion, JavaScript errors and modal width. Screenshots were visually inspected for room controls, Project Access, wizard and gallery states. A final targeted pass rechecked repaired dashboard, access, RMA and BOQ states at all six widths, including image zoom and queued long upload filenames.

P means rendered at that width and final known overflow resolved. A/C means admin/customer applicable views; internal-only pages were tested as admin, with customer unauthorized navigation guarded. This is browser viewport validation, not a physical iOS/Android virtual-keyboard or inbox/deployed-network test.

| Page | Role | 320 | 390 | 430 | 768 | 1024 | 1440 | Additional states |
|---|---|---|---|---|---|---|---|---|
| Login | Public | P | P | P | P | P | P | Long/validation form layout; returned-account routing unit-tested |
| Activation | Public | P | P | P | P | P | P | Token/password form; success/error/mismatch unit-tested |
| Change Password | A/C | P | P | P | P | P | P | Mandatory-change form and landing |
| Dashboard | A | P | P | P | P | P | P | Charts, long names, final 320px grid fix |
| Products | A/C | P | P | P | P | P | P | Cards, filters, authenticated images |
| Product Detail | A/C | P | P | P | P | P | P | Exact model, gallery/zoom, admin upload dialog and long queued filename |
| Catalogue | A | P | P | P | P | P | P | Home, categories, products, imports, builder, versions |
| Customers | A | P | P | P | P | P | P | Cards/filter layout |
| Customer Detail | A | P | P | P | P | P | P | Long company/project information |
| Projects | A/C | P | P | P | P | P | P | My Projects and long project name |
| Project Detail | A/C | P | P | P | P | P | P | Overview, buildings, products, inquiries, quotations, orders, invoices, documents |
| Building Detail | A/C | P | P | P | P | P | P | Overview, floors, products, mainboards, documents; floor/room expansion |
| Floor Detail | A/C | P | P | P | P | P | P | Populated rooms, create-room dialog, empty-state unit test |
| Room Detail | A/C | P | P | P | P | P | P | Edit dialog, product picker, action wrapping, image fallback; landscape dialog |
| Project Documents | A/C | P | P | P | P | P | P | Document lists and available/empty display |
| Inquiries | A/C | P | P | P | P | P | P | Status tabs and table container |
| Create Inquiry | A | P | P | P | P | P | P | Empty/validation state and onboarding scope |
| Edit Inquiry | A | P | P | P | P | P | P | All five populated wizard steps |
| Inquiry Detail | A/C | P | P | P | P | P | P | Overview and scoped content; unavailable/error feedback |
| Quotations | A | P | P | P | P | P | P | List/table |
| Quotation Detail | A/C | P | P | P | P | P | P | Detail/document controls |
| Orders | A/C | P | P | P | P | P | P | List/table |
| Order Detail | A/C | P | P | P | P | P | P | Detail/document controls |
| Invoices | A | P | P | P | P | P | P | List/table |
| Invoice Detail | A/C | P | P | P | P | P | P | Detail/document controls |
| Product Requests | A/C | P | P | P | P | P | P | Form/picker |
| Approvals | A/C | P | P | P | P | P | P | Available/empty proposal state |
| Operations | A | P | P | P | P | P | P | All eight tabs, populated/empty states and RMA form |
| Commercial Operations | A | P | P | P | P | P | P | All six tabs and forms |
| Settings | A | P | P | P | P | P | P | Forms/panels |
| Audit | A | P | P | P | P | P | P | Table |
| Shared navigation/modals | A/C | P | P | P | P | P | P | Mobile drawer/logout/app switch, search/breadcrumbs, confirmation, save/cancel and contained scroll |

## Administrator and customer use

Admin: open a project → Project Access. Enter email → Check email/account → verify and confirm an existing person, or select setup-link/temporary credentials for a new account. Choose all buildings or one building, applications and profile; assign access. Read the saved dispatch state/warning, use a readable manual setup link or Resend when needed. Edit an existing assignment’s scope/permissions explicitly. Suspend this project affects that membership; Disable whole account affects all assignments/sessions. Restore/re-enable are separately labeled actions. ADMIN and SUPER_ADMIN use the same controls.

Customer: use the email link to choose a password, then sign in with that email/password across every assigned project. Temporary-login users first change their password. My Projects displays active assignments; select a building/floor/room to use the controls granted for that project. A missing image displays Image unavailable; a locked linked selection explains that the established inquiry revision process is required. Sign out is available in mobile navigation.

## Every changed source file

| File | Reason |
|---|---|
| `.env.example` | Document trusted production URL, SMTP onboarding, and temporary-credential expiry using placeholders. |
| `backend/.env.example` | Document the same onboarding settings for local development. |
| `backend/app/api.py` | Normalize/reuse accounts; manage membership scope, applications and lifecycle; enforce resource/financial boundaries; return effective permissions and onboarding state. |
| `backend/app/catalog_api.py` | Use shared private media resolution; enforce catalogue visibility; allow scoped access to selected product families. |
| `backend/app/config.py` | Add TEMPORARY_PASSWORD_EXPIRY_HOURS with a 24-hour default. |
| `backend/app/deps.py` | Validate account authentication version, expiry and mandatory password change; resolve actual route resources and application boundaries. |
| `backend/app/main.py` | Validate trusted production onboarding URL; support the configured local or Drive provider without making local deployments require Drive credentials. |
| `backend/app/media_access.py` | Shared recorded-provider, private authorization and streaming implementation for both image aliases; scoped product-use fallback and correct MIME/headers. |
| `backend/app/media_storage.py` | Distinguish a Drive object 404 from provider/configuration/connectivity failures. |
| `backend/app/models.py` | Add account revocation/expiry metadata, optional assignment application grants, invitation dispatch/method fields, nullable invitation inquiry, and current-selection initialization markers. |
| `backend/app/onboarding.py` | Shared account reuse, explicit confirmation, single-use setup/temporary onboarding, multipart SMTP notification, safe saved-state warnings and resend/reissue. |
| `backend/app/pdf.py` | Fix the existing quotation crash by appending the KeepTogether technical card instead of extending it; retain its visual format. |
| `backend/app/release5_api.py` | Share wizard onboarding and resend behavior; enforce activation lifecycle; preserve both media URL aliases. |
| `backend/app/release_api.py` | Permit scoped customer room operations with field allowlists; enforce floor/document boundaries and password-change session revocation. |
| `backend/app/reports_TableFormat.py` | Prevent deleted, initialized selections from reappearing through historical requirement fallback; retain the existing report layout. |
| `backend/app/reports_api.py` | Require explicit report permission and the actual building/application grant for books, sheets and exports. |
| `backend/app/security.py` | Add normalized email, authentication-version token claims and temporary-credential expiry checks. |
| `backend/app/workspace_api.py` | Authorize room selections by assignment; support quantity/notes/variant changes; synchronize editable draft requirements; preserve submitted/quoted locks and scoped summaries. |
| `backend/migrations/versions/0012_customer_access_lifecycle.py` | Add only lifecycle/scope metadata and normalized uniqueness; abort collisions; preserve existing passwords/building restrictions; support current-metadata clean installs. |
| `backend/scripts/reconcile_media.py` | Add exact-ID, read-only diagnosis with separate missing record/object, orphan, upload state, and provider error results. |
| `backend/tests/seed_fixture.py` | Give the synthetic customer fixture an explicit reports.view grant required by the new authorization. |
| `backend/tests/test_access_migration.py` | Test upgrade preservation, collision refusal, functional email uniqueness and reversible synthetic-schema downgrade. |
| `backend/tests/test_customer_access.py` | Test account reuse, scope and operation permissions, revocation, invitation/temporary lifecycle, SMTP behavior, media, legacy drafts, snapshots and financial redaction. |
| `backend/tests/test_media_storage.py` | Model actual Drive 404s and test that connectivity failures propagate separately. |
| `backend/tests/test_workflow.py` | Update rotated-link status and explicit catalogue/media visibility expectations; retain commercial and unrelated regression scenarios. |
| `docker-compose.yml` | Pass the configurable 24-hour temporary-password expiry into the existing app service. |
| `frontend/src/api/client.ts` | Share one refresh, retry once, distinguish auth/permission/missing-resource responses, send active application and clear protected state. |
| `frontend/src/api/session.test.tsx` | Test concurrent refresh, terminal expiry, 403/404, initial signed-out requests, image deduplication, refresh and cleanup. |
| `frontend/src/app/App.tsx` | Add activation and customer floor/room routes; use returned-account landing and reset protected workspace components. |
| `frontend/src/app/AuthContext.tsx` | Use the returned login account; reset auth and restricted state on login/logout/terminal failure. |
| `frontend/src/app/Layout.tsx` | Provide phone/tablet navigation with logout and permitted application switching; close drawer/search on route changes. |
| `frontend/src/app/application.ts` | Centralize allowed-application, internal/customer and password-change landing; expose project permission checks. |
| `frontend/src/app/customerAccess.test.tsx` | Test account landing variants, activation, explicit existing-account confirmation, scope/fallback, suspend/restore and resource controls. |
| `frontend/src/components/AuthenticatedImage.tsx` | Deduplicate private byte fetches, refresh through the API wrapper, provide stable missing-image states, revoke object URLs and clear restricted caches. |
| `frontend/src/components/ProjectAccess.tsx` | Admin account lookup/confirmation, onboarding choice, building/application/profile editing, onboarding feedback, resend/reissue and separate project/account lifecycle actions. |
| `frontend/src/components/RoomEditor.tsx` | Scoped create/edit room form containing only editable fields and clear server errors. |
| `frontend/src/components/UI.tsx` | Apply the authenticated image loader, size missing-image states to their thumbnails, and keep customer breadcrumbs away from admin customer directories. |
| `frontend/src/features/inquiries/StepProjectClient.tsx` | Make invitation scope independent of inquiry building; add account verification and temporary-onboarding choice. |
| `frontend/src/features/inquiries/inquiryWizard.types.ts` | Represent the optional onboarding method in wizard state. |
| `frontend/src/pages/ActivationPage.tsx` | Password/confirmation/visibility, token submission, policy/error/success states and normal sign-in link. |
| `frontend/src/pages/BuildingDetailPage.tsx` | Keep customer navigation within My Projects and make empty/populated floors reachable through an Open floor action. |
| `frontend/src/pages/ChangePasswordPage.tsx` | Return to the account’s permitted customer/internal landing after password change. |
| `frontend/src/pages/CreateInquiryPage.tsx` | Keep access scope explicit; retain saved onboarding warnings/manual setup links and avoid losing them through immediate navigation. |
| `frontend/src/pages/DashboardPage.tsx` | Apply the existing admin dashboard to SUPER_ADMIN as well as ADMIN. |
| `frontend/src/pages/FloorDetailPage.tsx` | Use returned room permissions; show a working scoped create-room editor and load/download errors. |
| `frontend/src/pages/InquiryDetailPage.tsx` | Show unavailable/forbidden fetch feedback and a Restricted label when estimated prices are withheld. |
| `frontend/src/pages/LoginPage.tsx` | Normalize input and route from the returned authenticated account without an AuthContext timing race. |
| `frontend/src/pages/ProductDetailPage.tsx` | Use the shared private image loader in product/gallery/zoom views. |
| `frontend/src/pages/ProjectDetailPage.tsx` | Use ProjectAccess and effective project permissions while preserving the project tabs and summaries. |
| `frontend/src/pages/ProjectsPage.tsx` | Use plural My Projects, scoped customer destinations and visible load errors. |
| `frontend/src/pages/RoomDetailPage.tsx` | Expose permission-aware create/edit/archive and add/edit/replace/remove controls with safe workflow errors. |
| `frontend/src/styles.css` | Focused, measured navigation/grid/intrinsic-width fixes; phone form text/touch controls; wrapping, dynamic-height modals and responsive access/room/BOQ layouts. |
| `frontend/src/types.ts` | Represent membership/building/application/onboarding state and returned resource permissions. |

The report itself is added as `docs/CUSTOMER_ACCESS_AUDIT.md` and is supplied separately. Generated TypeScript caches, build output, runtime databases, test-media output, original backup dumps, old generated sample PDFs/validation artifacts, .env secrets and node_modules are excluded from the release ZIP. Original application code/assets and non-test uploaded source media are retained. The untouched original archive is preserved separately.

Original archive SHA-256: `5388b9b4db22a5139c2795d16dc887278986de3bf73491867670f55feb1208f9`.
