# AlphaNumeric B2B v5.1.1

Previous catalogue UI restored (2026-10-03): the family catalogue and direct product/variant forms are the default again. See [restoration and update instructions](docs/final-verification/Previous-UI-Restored.md). Advanced model tools remain optional, and the PostgreSQL fixes below are retained.

Docker migration correction (2026-10-03): use this corrected package for PostgreSQL installations. See [the migration fix and restart instructions](docs/final-verification/Docker-Migration-Fix.md). Real Docker startup, PostgreSQL 18 migrations and healthy restarts are now verified; live SMTP, Google Drive and production hosting still require validation.

A full-stack portal for managing lighting and automation projects from product selection through project books and commercial documents.

## Final release verification

Start with [final deployment readiness](docs/final-verification/Deployment-Readiness-Report.md), the [Render environment checklist](docs/final-verification/Render-Environment-Checklist.md), [migration notes](docs/final-verification/Migration-Notes.md) and [test results](docs/final-verification/Test-Results.md). Local checks pass; live production gates remain unverified.

## Premium UI and catalogue integration

This combined release merges the v5.0.13 premium frontend into the v5.1.0 catalogue application. Start with the [current UI merge audit](docs/premium-ui/Audit-Report.md). The catalogue migration and deployment runbooks below remain applicable; their v5.1.0 test results describe that earlier release.

## Catalogue upgrade

This release adds explicit product models, reusable family attributes, inherited specifications/media, a five-step creation wizard, variant generation, imports and technical quotation snapshots. See [current deployment readiness](docs/catalogue-upgrade/Deployment-Readiness-Report.md) and [migration runbook](docs/catalogue-upgrade/Migration-Report.md). Local checks passed; live production gates remain unverified.

## Features

- Separate Lighting and Automation workspaces with backend access controls.
- Customer, project, building, floor, and room management.
- Product catalogue with variants, images, configurable specifications, and pricing.
- Room product assignments, inquiries, BOQs, quotations, orders, and invoices.
- PDF project and building books, technical product sheets, and commercial documents.
- Customer invitations, project membership, audit history, and scoped dashboards.

## Stack

- **Frontend:** React, TypeScript, Vite
- **Backend:** FastAPI, SQLAlchemy, Alembic
- **Database:** PostgreSQL
- **Deployment:** Docker Compose
- **Product media:** Local persistent storage by default; optional Google Drive provider

## Project structure

```text
frontend/            React application and frontend tests
backend/app/         FastAPI routes, models, services, and PDF reports
backend/migrations/  Database migrations
backend/tests/       Backend tests
Images/              Bundled product reference assets
docs/                Architecture, operations, and release notes
docker-compose.yml
render.yaml
```

## Run with Docker Compose

Install Docker Desktop or Docker Engine with Compose. Run these commands from the repository root.

### Windows PowerShell

```powershell
Copy-Item .env.example .env
notepad .env
docker compose --env-file .env config
docker compose --env-file .env up -d --build
```

### macOS or Linux

```bash
cp .env.example .env
# Edit .env with your own values.
docker compose --env-file .env config
docker compose --env-file .env up -d --build
```

Before starting, set a strong `POSTGRES_PASSWORD` and `SECRET_KEY`, an initial administrator email and password, and the required company, GST/PAN, contact, and bank details in `.env`.

For local HTTP testing, set:

```env
COOKIE_SECURE=false
PUBLIC_APP_URL=http://localhost:8080
```

Use `COOKIE_SECURE=true` when deploying with HTTPS.

Open the application at [http://localhost:8080](http://localhost:8080). The health endpoint is `/health`, and API documentation is available at `/api/docs`.

If the application does not start, check its status and logs:

```bash
docker compose --env-file .env ps
docker compose --env-file .env logs --tail=100 app db
```

See [DEPLOY-WINDOWS.md](DEPLOY-WINDOWS.md) for more Windows deployment details.

## Development and tests

### Frontend

```bash
cd frontend
npm ci
npm test
npm run build
```

### Backend

```bash
cd backend
python -m venv .venv
# Activate .venv, then:
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Apply Alembic migrations before starting against an existing database. Do not replace a production database with local sample files.

## Configuration and data

- Copy `.env.example` to `.env`; never commit `.env` or real credentials.
- PostgreSQL and product media use persistent Docker volumes.
- The default media provider is local. Google Drive requires explicit OAuth configuration.
- Back up the database and media before upgrading.
- Do not run `docker compose down -v` on an installation containing data.
- Review access permissions, tax settings, company identity, and PDF output before customer use.

## Repository hygiene

Commit source code, migrations, tests, documentation, and safe example configuration. Do not commit virtual environments, `node_modules`, local databases, backups, runtime uploads, generated PDFs, or secrets.

If a credential has already been committed, removing the file in a later commit is insufficient: rotate the credential and remove it from Git history.

## License

No open-source license has been granted for this project. Keep the repository private unless the owner decides to publish it under an explicit license.
