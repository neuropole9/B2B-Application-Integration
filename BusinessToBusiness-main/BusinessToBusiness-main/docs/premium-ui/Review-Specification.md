# AlphaNumeric B2B — Master UI/UX Audit and Premium Redesign Prompt

Use this prompt against **AlphaNumeric B2B v5.0.13 or later**.

## Mission

Audit the complete frontend page-by-page and improve only presentation, usability, responsiveness and information architecture. Preserve all working backend/API/RBAC/invitation/Google Drive/PDF/business behavior.

Do not perform a cosmetic recolor only. The real goal is to remove inconsistent CRUD-looking screens, reduce visual clutter, simplify product/catalogue management and make the entire application feel like one premium B2B platform.

## Non-negotiable rules

1. Audit before patching.
2. Do not rewrite working backend logic.
3. Do not change API routes or request/response contracts just to redesign a screen.
4. Do not remove permissions, ownership checks, workspace restrictions or session handling.
5. Do not make protected media public to solve image UI issues.
6. Do not remove existing validations.
7. Do not delete working features because they are difficult to style.
8. Reuse shared components and design tokens before adding page-specific hacks.
9. Keep desktop, tablet and phone usable.
10. Every changed form must preserve keyboard/focus behavior.
11. Every modal must remain usable without viewport overflow.
12. Long names, emails, project names, SKUs and descriptions must wrap or truncate intentionally.
13. Empty, loading, error, success and disabled states must all be designed.
14. Avoid decorative UI that reduces clarity.
15. Keep the visual language restrained, professional and suitable for Lighting/Automation B2B operations.

---

# 1. GLOBAL DESIGN SYSTEM AUDIT

Audit:

- typography scale;
- page title hierarchy;
- spacing rhythm;
- background surfaces;
- card borders/shadows;
- primary/secondary/danger buttons;
- icon sizing;
- input/select/textarea height;
- labels/help text;
- table headers/rows;
- status badges;
- notices;
- empty states;
- loading states;
- pagination;
- tabs;
- breadcrumbs;
- modals;
- toolbars;
- responsive behavior;
- hover/focus/active/disabled states.

Create one shared visual language instead of separate styles for every feature.

Prefer shared CSS/classes/components for repeated patterns.

---

# 2. PRODUCT CATALOGUE PAGE — HIGHEST PRIORITY

Route:

`/app/:workspace/products`

The page must immediately answer:

- how many product families exist;
- what categories exist;
- what filters are active;
- which family belongs to which category/brand;
- how many exact variants exist;
- availability/stock state;
- starting price for permitted admin users;
- how to open the family;
- how to create a new family.

Required layout:

1. Page header.
2. Small summary/context strip.
3. Dedicated search/filter surface.
4. Result count/current state.
5. Responsive family-card grid.
6. Pagination.

Family cards should contain:

- primary image;
- brand;
- category;
- availability;
- family name;
- concise description;
- variant count;
- stock/availability summary;
- starting price when authorized;
- one clear primary action.

Do not overload cards with full technical specifications.

Images must use the existing authenticated media path.

---

# 3. CREATE PRODUCT FAMILY FLOW — HIGHEST PRIORITY

Do not show one long undifferentiated developer form.

Organize into understandable sections:

## Section 1 — Family identity

- application is already implied by workspace;
- family name;
- brand;
- category;
- inline create category.

## Section 2 — Catalogue content

- short description;
- common features;
- common applications;
- optional longer shared content if already supported.

## Section 3 — Optional first variant

- SKU;
- model/variant name;
- price;
- opening stock;
- unit;
- tax.

Make it clear that the user is **not required** to create every variant while creating the family.

Creating a missing category must not wipe unfinished family values.

---

# 4. PRODUCT FAMILY PAGE

Route:

`/app/:workspace/products/:familyId`

When no exact variant is selected, treat this as a **family browser**, not as a giant product detail page.

The page should show:

- breadcrumbs;
- family name;
- brand/category/application;
- family description;
- admin actions;
- exact model count;
- clear model/variant grid.

Each model card should show only the most useful comparison data:

- exact image;
- variant/model name;
- SKU/model number;
- status;
- 2–4 key specifications;
- clear action to open the model.

Avoid forcing users to read full technical specs on every model card.

---

# 5. EXACT PRODUCT / VARIANT PAGE

When a variant is selected, the page should become a full product-detail experience.

Priority order:

1. image gallery;
2. model identity;
3. availability/status;
4. price/stock for authorized admins;
5. key specifications;
6. full specifications;
7. features;
8. applications;
9. media/admin controls.

Do not mix editing controls into customer-facing content in a visually confusing way.

Admin operations should be clearly separated from product information.

---

# 6. PRODUCT EDIT / ADD VARIANT MODALS

Audit these for excessive form density.

Group fields into:

- identity;
- commercial;
- technical specifications;
- stock;
- media;
- status/visibility.

Dynamic specs must remain metadata-driven.

Do not hard-code family-specific form layouts.

Use section headings and help text.

Required/optional fields must be obvious.

Validation must appear near the affected control where possible.

---

# 7. PRODUCT IMAGE MANAGEMENT

The UI should clearly show:

- primary image;
- secondary images;
- upload progress;
- image order;
- set-primary action;
- delete/archive action;
- failed upload state;
- missing-image state.

Do not expose Google Drive implementation details to normal users.

The user needs to manage images, not storage-provider internals.

---

# 8. CATALOGUE MANAGEMENT HOME

Routes:

`/app/:workspace/catalogue`

Show meaningful catalogue health information using compact metrics:

- categories;
- families;
- exact products;
- missing images;
- missing prices;
- missing required specs;
- draft;
- active;
- archived.

Separate healthy counts from action-required counts visually, but do not use alarming styling for normal draft work.

Actions should be grouped logically:

- organise categories;
- add product;
- import;
- build/publish;
- versions.

---

# 9. CATEGORY / FAMILY ORGANISATION UI

Route:

`/app/:workspace/catalogue/categories`

This page currently risks looking like a raw CRUD screen.

Required structure:

- editor panel;
- category hierarchy/tree panel;
- clear active/archive status;
- parent relationship;
- product count;
- reorder controls;
- edit action;
- archive/restore action.

Deep hierarchy must remain readable.

Do not let indentation push action buttons off-screen.

Mobile should stack editor/tree vertically.

---

# 10. IMPORT PAGE

Route:

`/app/:workspace/catalogue/imports`

Clearly separate:

- download template;
- choose file;
- validation-only dry run;
- result/error report;
- authorized external-source import where supported.

The page must clearly communicate that a validation run does not mutate data.

Do not bury import failures inside generic notices only; show row-level result access when available.

---

# 11. CATALOGUE BUILDER / PUBLISHED VERSIONS

Routes:

- `/catalogue/builder`
- `/catalogue/versions`

Builder should read like a publication workflow, not a settings dump.

Group:

- identity/version;
- cover content;
- price display;
- inclusion options;
- publish action.

Published versions should clearly show:

- name;
- code;
- version;
- status;
- product count;
- published date if available;
- preview;
- download;
- archive.

---

# 12. CUSTOMER LIST

Route:

`/app/:workspace/customers`

Audit:

- search/filter density;
- customer-card spacing;
- company identity;
- contact information;
- project/building counts;
- responsive behavior;
- create-customer action.

The card should not become too tall simply because optional contact fields are missing.

---

# 13. CUSTOMER DETAIL

Make project/customer context clear.

Use strong separation between:

- customer identity;
- contacts;
- projects;
- activity;
- admin controls.

Do not show empty data as visually equal to important populated information.

---

# 14. PROJECT LIST

Route:

`/app/:workspace/projects`

Cards should prioritize:

- project name;
- customer/company;
- location;
- status;
- buildings/floors/rooms summary;
- application/workspace;
- clear open-project action.

Admin ownership may be visible to SUPER_ADMIN where useful.

---

# 15. PROJECT DETAIL

This is a major operational screen.

Audit:

- KPI strip;
- workflow tracker;
- building list;
- activity;
- access management;
- document actions;
- inquiry/quotation/order state.

Avoid presenting every action at identical visual weight.

Use one primary action per current workflow state where practical.

---

# 16. BUILDING / FLOOR / ROOM PAGES

These should visually communicate hierarchy:

Project → Building → Floor → Room → Products.

Improve:

- breadcrumbs;
- context headers;
- KPI density;
- cards;
- room/product layout;
- responsive navigation.

Room product cards must keep image, identity, quantity and actions readable without becoming oversized.

---

# 17. INQUIRY LIST AND DETAIL

Audit tables for:

- status readability;
- customer/project identity;
- dates;
- assigned workflow stage;
- primary action.

Avoid too many tiny columns.

On phone/tablet either:

- use controlled horizontal table scrolling;
- or a purpose-built compact layout.

Do not allow page-level horizontal overflow.

---

# 18. INQUIRY WIZARD

Preserve existing wizard functionality.

Audit each step for:

- visible progress;
- short explanatory copy;
- reasonable section grouping;
- sticky actions where appropriate;
- mobile usability;
- product picker clarity;
- selected-room summary;
- validation visibility.

Do not reset user input when they open an inline secondary form.

---

# 19. QUOTATIONS / ORDERS / INVOICES

List screens should use consistent commercial tables.

Detail screens should distinguish:

- document identity;
- project/customer context;
- line items;
- financial totals;
- status/workflow actions;
- preview/download.

Do not visually mix destructive actions with preview/download actions.

---

# 20. ACCESS MANAGEMENT

Route:

`/app/:workspace/access`

This page is security-sensitive and must also be easy to understand.

Separate:

- invite/create account;
- application/workspace grants;
- role;
- project/building access;
- account status;
- resend invite;
- disable/re-enable.

Use clear role/status labels.

Do not hide important security state in small gray text.

Confirmation should be required for destructive/disable operations when appropriate.

Do not alter RBAC rules while redesigning.

---

# 21. SETTINGS

Group configuration by domain.

Cards should have:

- icon;
- clear heading;
- one-sentence explanation;
- current values;
- action when applicable.

Do not expose secrets.

---

# 22. OPERATIONS / COMMERCIAL CONTROL

Forms and tables should feel like one workflow.

Use:

- stable tab navigation;
- compact but readable tables;
- dedicated editor panel;
- sticky editor on large desktop only;
- stacked editor on tablet/mobile.

Do not let the side editor reduce the table below a usable width.

---

# 23. AUDIT LOG

Audit log should optimize scanability.

Prioritize:

- timestamp;
- actor;
- action;
- entity;
- concise metadata.

Large metadata payloads should not destroy row height.

Use expandable/detail presentation where supported instead of displaying huge serialized objects directly.

---

# 24. LOGIN / ACTIVATION / CHANGE PASSWORD

These screens should use the same branding and field language.

Activation email must remain immutable.

Do not make the email field look editable if backend rejects email changes.

Show password requirements before submission, not only after errors.

Mobile keyboard and 16px input font behavior must remain correct.

---

# 25. RESPONSIVE BREAKPOINT ACCEPTANCE

Test at minimum:

- 360 × 800;
- 390 × 844;
- 768 × 1024;
- 1024 × 768;
- 1366 × 768;
- 1440 × 900;
- 1920 × 1080.

For every route verify:

- no page-level horizontal scrolling;
- sidebar/mobile nav works;
- page title actions remain reachable;
- modals fit viewport;
- form fields do not become too narrow;
- tables use contained horizontal scrolling where necessary;
- product cards do not clip;
- product images maintain aspect ratio;
- buttons remain at least comfortable touch targets on mobile;
- no text overlaps;
- no sticky element covers content.

---

# 26. ACCESSIBILITY

Preserve/improve:

- semantic buttons;
- labels;
- aria labels where needed;
- focus-visible states;
- keyboard modal trapping;
- Escape modal close;
- sufficient contrast;
- status meaning not communicated by color alone;
- readable font sizes;
- 44px mobile targets for important controls.

---

# 27. PERFORMANCE

Do not introduce huge image payloads or animation libraries simply to make pages look premium.

Keep:

- lazy route loading;
- lazy media loading;
- authenticated media behavior;
- lightweight CSS transitions.

Avoid expensive backdrop/blur effects on large scrolling surfaces.

---

# 28. CODE MAINTAINABILITY

Prefer:

- shared tokens;
- shared Card/Button/PageTitle/Modal/Status components;
- shared layout classes;
- small page-specific overrides.

Avoid:

- large inline style objects;
- repeated hex values everywhere;
- duplicated button components;
- separate form controls for every page;
- hard-coded widths that only work on one laptop.

---

# 29. DO NOT BREAK THESE FUNCTIONAL AREAS

After visual changes re-test:

- authentication;
- workspace switching;
- RBAC;
- invitation activation;
- account disable/re-enable;
- customer ownership;
- project ownership;
- product creation;
- family creation;
- category creation;
- dynamic specifications;
- product media upload/read;
- room product assignment;
- inquiry wizard;
- quotation/order/invoice workflow;
- PDF preview/download;
- catalogue publication;
- access management;
- Google Drive-backed images.

---

# 30. REQUIRED VALIDATION

Run with a supported Node version:

```bash
cd frontend
rm -rf node_modules
npm ci
npm run build
npm test
```

Run backend regression suite:

```bash
cd backend
python -m pytest -q
```

Do not delete tests to make a redesign pass.

---

# 31. DELIVERY FORMAT

Return:

1. page-by-page audit findings;
2. files changed;
3. visual problems solved;
4. responsive fixes;
5. accessibility fixes;
6. functional regression results;
7. frontend build/test result;
8. remaining browser-only issues;
9. updated source ZIP;
10. SHA-256 of the ZIP.

For each page label the result as:

- TARGETED REDESIGN;
- SHARED DESIGN-SYSTEM IMPROVEMENT;
- REVIEWED / NO CHANGE NEEDED;
- REQUIRES LIVE VISUAL QA.

Never claim a page has been visually verified unless it was actually rendered and inspected in a browser at the stated breakpoints.
