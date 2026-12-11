# AlphaNumeric B2B v5.1.1 — UI merge and audit

Date: 2026-10-03

## Delivered application

Complete frontend and backend source combining the current v5.1.0 catalogue architecture with the v5.0.13 Premium UI frontend. The UI prompt was reviewed as the requested specification. Its embedded assertions and old audit claims were not treated as verification evidence or permission to deploy/send email/import external content.

The incoming ZIP contained older backend implementation differences that would remove reviewed invitation/account-security fixes. Those were not applied. A byte comparison confirms every current backend source/config/test/migration file is retained; only the app version changes to 5.1.1. Existing PIM CSS additions were retained during the three-way stylesheet merge. Dependency versions were not changed.

## Verification

- Clean npm ci succeeded from the existing local npm cache using --offline (package lock enforced).
- Node 24.19.0. Production TypeScript/Vite build passed after the final changes.
- Frontend: **94 tests passed in 11 files**. All earlier tests retained; add a nested-dialog Escape/unique-label regression. Update the family test to explicitly select its category in the redesigned form. The family partial-success retry test passes.
- Backend: **108 tests passed**, 22 existing dependency/serializer warnings. Covers authentication, RBAC, account/workspace ownership, catalogue/model/variants/media/imports, inquiry/commerce and PDF regressions.
- Local browser: **43 page/dialog states, 301 breakpoint captures**, at 360x800, 390x844, 768x1024, 1024x768, 1366x768, 1440x900 and 1920x1080. No page-wide horizontal overflow in the recorded checks. Wide tables/tabs retain contained horizontal scrolling. Actual values and screenshots are in the separate verification evidence ZIP.
- Visual inspection: phone 390x844 and desktop 1440x900 contact sheets across the rendered states; all seven sizes inspected for family catalogue, family creation, SKU editor and builder. All seven sizes were rendered/measured for the other states; this is not a claim that every interaction/state was visually certified.
- Browser interaction: nested category Escape preserved the family draft; restored mobile navigation shows text/icons/workspace labels and opens the product catalogue/family workflow; synthetic local sign-in succeeds. Preview used disposable copied SQLite fixtures and local protected image files.

## Visual, responsive and accessibility fixes

Merged premium typography, spacing, button, field, table, card, modal, settings/access/project and authentication surfaces. Added model/family view switching without removing model creation, variants or specification governance. Added family context and compact model card summaries. Grouped family and SKU forms and publication builder. Fixed missing health-metric grid layout, mobile drawer text/icons hidden by the old tablet-rail CSS, long/deep category rows and title/action wrapping. Ensure mobile controls and fields fit, important shared buttons reach 44px, fields use 16px and reduced-motion preference is respected.

Modal IDs are unique and keyboard handling belongs only to the topmost dialog. Notices announce errors/status. Family search and measurement unit selectors are labelled. PDF/archive actions have visible names. Audit metadata is a keyboard-operable details disclosure. Account disabling requires a user-facing confirmation. No API/business/price/RBAC/Drive/PDF changes were introduced by this UI merge.

## Page-by-page findings

Page labels describe the change scope. Every row below was rendered at the seven listed sizes; visual-inspection scope and limited states are documented above.

| Page / state | Result | Findings / change |
|---|---|---|
| access | TARGETED REDESIGN | Confirm disable; retain role/workspace visibility and onboarding messages. No real invitations sent. |
| activation-missing-token | SHARED DESIGN-SYSTEM IMPROVEMENT | Missing-token state rendered; fixed confirmation input width. Valid emailed registration flow needs live visual QA. |
| approvals | SHARED DESIGN-SYSTEM IMPROVEMENT | Existing functional layout retained; shared typography, controls, surfaces and responsive styling reviewed. |
| audit | TARGETED REDESIGN | Loading, fetch error/retry and expandable metadata instead of full inline JSON. |
| builder | TARGETED REDESIGN | Group publication identity, commercial display, cover/introduction and included content. |
| building-detail | SHARED DESIGN-SYSTEM IMPROVEMENT | Existing functional layout retained; shared typography, controls, surfaces and responsive styling reviewed. |
| catalogue-health | TARGETED REDESIGN | Three-column desktop/two-column mobile metrics; role-correct category shortcut. |
| catalogue-products | SHARED DESIGN-SYSTEM IMPROVEMENT | Existing functional layout retained; shared typography, controls, surfaces and responsive styling reviewed. |
| categories | TARGETED REDESIGN | Cap deep indentation; show parent context; wrap controls; Super Admin governance preserved. |
| change-password | TARGETED REDESIGN | Visible full password requirements; no credential changed. |
| commercial-control | SHARED DESIGN-SYSTEM IMPROVEMENT | Default document tab rendered; scoped API contract unchanged. Other tab data states need live visual QA. |
| create-family | TARGETED REDESIGN | Three grouped sections; busy state, partial-success retry without duplicate family and local draft retained. |
| customer-detail | SHARED DESIGN-SYSTEM IMPROVEMENT | Existing functional layout retained; shared typography, controls, surfaces and responsive styling reviewed. |
| customers | SHARED DESIGN-SYSTEM IMPROVEMENT | Directory cards and search layout retained with premium shared surfaces. |
| dashboard | SHARED DESIGN-SYSTEM IMPROVEMENT | Existing functional layout retained; shared typography, controls, surfaces and responsive styling reviewed. |
| documents | SHARED DESIGN-SYSTEM IMPROVEMENT | Upload form and empty register rendered; no external upload performed. |
| edit-variant | TARGETED REDESIGN | Identity, commercial, stock/delivery, content and specifications headings; metadata-derived fields preserved. |
| exact-variant | TARGETED REDESIGN | Premium gallery/spec layout; one page-level h1; protected images and pricing/history retained. |
| families | TARGETED REDESIGN | Premium summary, dedicated filters and responsive family cards; authenticated media and permitted prices retained. |
| family-models | TARGETED REDESIGN | Family image, identity, category, brand and description above the model grid. |
| floor-detail | SHARED DESIGN-SYSTEM IMPROVEMENT | Existing functional layout retained; shared typography, controls, surfaces and responsive styling reviewed. |
| imports | TARGETED REDESIGN | Validation totals and existing row-error CSV download; separate model/SKU import workflow linked. External discovery was not executed. |
| inline-category | TARGETED REDESIGN | Unique dialog label; only topmost dialog handles Escape/Tab. Parent draft survived browser Escape check. |
| inquiries | SHARED DESIGN-SYSTEM IMPROVEMENT | Existing functional layout retained; shared typography, controls, surfaces and responsive styling reviewed. |
| inquiry-detail | SHARED DESIGN-SYSTEM IMPROVEMENT | Existing functional layout retained; shared typography, controls, surfaces and responsive styling reviewed. |
| inquiry-wizard | SHARED DESIGN-SYSTEM IMPROVEMENT | Initial wizard step rendered; existing draft/typing regression coverage retained. Full five-step visual journey was not repeated. |
| invoice-detail | SHARED DESIGN-SYSTEM IMPROVEMENT | Existing functional layout retained; shared typography, controls, surfaces and responsive styling reviewed. |
| invoices | SHARED DESIGN-SYSTEM IMPROVEMENT | Existing functional layout retained; shared typography, controls, surfaces and responsive styling reviewed. |
| login | SHARED DESIGN-SYSTEM IMPROVEMENT | Login rendered at all seven sizes; synthetic local administrator sign-in succeeded. |
| model-detail | SHARED DESIGN-SYSTEM IMPROVEMENT | Existing functional layout retained; shared typography, controls, surfaces and responsive styling reviewed. |
| models | TARGETED REDESIGN | Retain model-first catalogue; add family-view switch and compact variation summaries. |
| operations | SHARED DESIGN-SYSTEM IMPROVEMENT | Default operational tab rendered; desktop editor/mobile stacking retained. Other tab data states need live visual QA. |
| order-detail | SHARED DESIGN-SYSTEM IMPROVEMENT | Existing functional layout retained; shared typography, controls, surfaces and responsive styling reviewed. |
| orders | SHARED DESIGN-SYSTEM IMPROVEMENT | Existing functional layout retained; shared typography, controls, surfaces and responsive styling reviewed. |
| project-detail | SHARED DESIGN-SYSTEM IMPROVEMENT | KPI, workflow and action hierarchy retained. |
| projects | SHARED DESIGN-SYSTEM IMPROVEMENT | Existing functional layout retained; shared typography, controls, surfaces and responsive styling reviewed. |
| quotation-detail | SHARED DESIGN-SYSTEM IMPROVEMENT | Existing functional layout retained; shared typography, controls, surfaces and responsive styling reviewed. |
| quotations | SHARED DESIGN-SYSTEM IMPROVEMENT | Existing functional layout retained; shared typography, controls, surfaces and responsive styling reviewed. |
| requests | SHARED DESIGN-SYSTEM IMPROVEMENT | Existing functional layout retained; shared typography, controls, surfaces and responsive styling reviewed. |
| room-detail | SHARED DESIGN-SYSTEM IMPROVEMENT | Existing functional layout retained; shared typography, controls, surfaces and responsive styling reviewed. |
| settings | SHARED DESIGN-SYSTEM IMPROVEMENT | Domain cards retained; no runtime secrets added to client. |
| specifications | SHARED DESIGN-SYSTEM IMPROVEMENT | Existing functional layout retained; shared typography, controls, surfaces and responsive styling reviewed. |
| versions | TARGETED REDESIGN | Date and labelled download/archive actions; browser fixture had no versions, so visual check covers empty state. |

## Remaining live QA and deployment gates

**REQUIRES LIVE VISUAL QA:** valid invitation activation and completion, all customer/partner/architect roles with realistic long data, all wizard steps and secondary inline forms, secondary operation/commercial tabs, populated publication versions, media upload/failure/archive progress and every error/permission state. The local browser review covers rendered initial/default states and the specifically described interactions, not an exhaustive acceptance journey for every role.

**REVIEWED / NO CHANGE NEEDED:** current backend security/API contracts, catalogue migrations through 0015, retained Drive provider and PDF code, Dockerfile and hosting configuration are unchanged except the version identifier. Previous migration evidence remains in docs/catalogue-upgrade; no new migration is required for this UI release.

Live PostgreSQL, production-data migration/backup/restore, Google Drive credentials/sharing, SMTP delivery and Docker/Render deployment cannot be certified in this local environment. Follow the retained deployment/migration runbooks before production. No production deployment or third-party import was performed. No runtime databases, credentials, generated media, node_modules or caches are included in the source ZIP.
