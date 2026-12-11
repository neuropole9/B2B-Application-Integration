# AlphaNumeric B2B and Quotation integration

The workspace-level Compose project keeps the existing B2B application as the
primary application on `http://localhost:8080` and runs the existing Quotation
Studio, its integrated modules, and original Pingo Screens alongside it.

## One-time local setup

The B2B and Quotation projects keep their existing local environment files:

- `BusinessToBusiness-main/BusinessToBusiness-main/.env`
- `Alphanumeric-Integration/quotation_format-main/quotation_format-main/backend/.env`
- `Alphanumeric-Integration/quotation_format-main/quotation_format-main/frontend/.env`

Copy the workspace `.env.example` to `.env` and set unique local MySQL
credentials. Keep all `.env` files private and do not commit them. The
Quotation backend `.env` must contain the existing Clerk secret and JWT key;
the frontend `.env` must contain its Clerk publishable key. Those existing
Clerk settings are used as-is and are not printed or copied into this file.

## Start the full local stack

From this workspace directory, run:

```powershell
docker compose up -d --build
```

Open the B2B application at `http://localhost:8080`. Administrators can open
Quotations from the B2B sidebar; the embedded Quotation Studio runs at
`http://localhost:5174`. Its original Pingo Screens application runs at
`http://localhost:8081`. The quotation API is available to the browser on
`http://localhost:8001`; the quotation MySQL service is internal to Compose.

The B2B PostgreSQL and media volumes retain the existing
`businesstobusiness-main_postgres_data` and
`businesstobusiness-main_media_data` names. Quotation uses a separate new
`businesstobusiness-main_quotation_mysql_data` volume. No database or media
volume is removed by this configuration.

## Existing Quotation database records

The configured Quotation backend currently uses a separate MySQL connection.
This stack deliberately does not connect to or alter that database. The new
isolated local MySQL volume starts with the existing Alembic schema but does
not contain a copy of records from the configured database. To use those
records in this isolated stack, provide and verify an authorized database
backup before importing it. Do not point the local Compose service at a
production database or run migrations against that database.

## Shutdown

Stop the containers without deleting volumes:

```powershell
docker compose down
```

Do not use `docker compose down -v`; named volumes contain persistent
application data.

## Authentication and production

B2B route access remains protected by its existing authentication and
administrator RBAC. The quotation application retains its own Clerk sign-in
and backend authorization; embedding does not grant quotation access or
combine user databases. Local development permits the quotation frame at
`http://localhost:5174`. For production, configure the quotation frontend,
API, and `QUOTATIONS_FRAME_ORIGIN` with HTTPS origins and use HTTPS throughout.
