# Previous catalogue UI restored — 2026-10-03

The earlier premium family catalogue and direct product/variant editor are the default again. This is a frontend navigation restoration; the current model/SKU database architecture, identifiers, permissions and PostgreSQL migration fixes are retained.

## Behavior

- Product Catalogue opens the earlier product-family cards, search and filters.
- New Product Family opens the existing single form, with an optional first SKU, price and stock.
- Opening a family goes straight to the previous product browser, with Edit Family and Add Variant actions.
- Add Variant and Edit Product use the earlier direct forms.
- Existing `/product-models/:id` bookmarks resolve to the family editor and the model's first SKU. Models with no SKUs open the family editor. The redirect does not alter any data.
- Advanced model tools are available explicitly at `/app/:workspace/products/models`. These retain the model wizard, generated variant matrix and shared model settings. Explicit model workspaces use `?advanced=1`.
- `/products/families`, `/products/advanced`, and family `?model=<SKU-ID>` bookmarks remain supported. A family `?view=models` explicitly opens its model listing.

## Checks

- TypeScript and Vite production build: PASS.
- Frontend tests: 100 PASS across 12 files, including six routing regression cases and the existing first-SKU retry/draft-preservation test.
- Browser verification used a copy of the existing synthetic SQLite fixture, never the user's database: default catalogue, family creation with SKU RESTORE-UI-001, direct Add Variant form, and creation of SKU RESTORE-UI-002 were verified. The product page displayed both SKUs.
- Earlier Docker/PostgreSQL migration correction remains included; see Docker-Migration-Fix.md. No new backend or migration behavior was introduced by this UI restoration.

## Apply the patch

Save `AlphaNumeric-B2B-v5.1.1-Previous-UI-Patch.zip` to Downloads. Merge it into the existing project from PowerShell:

```powershell
Expand-Archive -LiteralPath "$HOME\Downloads\AlphaNumeric-B2B-v5.1.1-Previous-UI-Patch.zip" -DestinationPath "D:\Arcot" -Force
cd D:\Arcot\alphanumeric-B2B-main
docker compose up --build -d
```

Open http://localhost:8080/app/lighting/products (or `/app/automation/products`) and refresh the browser. Keep the existing `.env`, project folder name, PostgreSQL and media volumes. The patch contains no credentials, database or uploaded media.
