> Final verification: configuration checklist only. No Render values were set and no deployment was performed. The checked-in render.yaml is unchanged; runtime startup requires the real values.

# Exact Render environment checklist

This is a configuration checklist, not a record of a deployment. The unchanged Blueprint creates a Docker web service, PostgreSQL database and 1 GB media disk. Verify the chosen paid resource plans in Render before creating resources. Configure every key below on the actual web service.

| Variable | Input method | Required value |
|---|---|---|
| `PORT` | Blueprint/generated/reference value | 10000 (Blueprint value); start.sh reads this port. |
| `ENVIRONMENT` | Blueprint/generated/reference value | production. |
| `DATABASE_URL` | Blueprint/generated/reference value | Render internal PostgreSQL connectionString; app normalizes postgresql:// to psycopg. Never use SQLite in production. |
| `SECRET_KEY` | Blueprint/generated/reference value | Use the generated random value or a strong secret of at least 32 characters; do not use examples. |
| `COOKIE_SECURE` | Blueprint/generated/reference value | true; production HTTPS required. |
| `BOOTSTRAP_ADMIN_EMAIL` | Dashboard secret/business value (sync:false) | Real initial super-admin email, supplied privately. |
| `BOOTSTRAP_ADMIN_PASSWORD` | Dashboard secret/business value (sync:false) | Strong initial secret supplied privately. Remove after successful bootstrap and verify login. |
| `COMPANY_NAME` | Dashboard secret/business value (sync:false) | Real legal/company/bank value. Nonblank is required at production startup; do not use placeholders. |
| `COMPANY_GSTIN` | Dashboard secret/business value (sync:false) | Real legal/company/bank value. Nonblank is required at production startup; do not use placeholders. |
| `COMPANY_PAN` | Dashboard secret/business value (sync:false) | Real legal/company/bank value. Nonblank is required at production startup; do not use placeholders. |
| `COMPANY_ADDRESS` | Dashboard secret/business value (sync:false) | Real legal/company/bank value. Nonblank is required at production startup; do not use placeholders. |
| `COMPANY_PHONE` | Dashboard secret/business value (sync:false) | Real legal/company/bank value. Nonblank is required at production startup; do not use placeholders. |
| `COMPANY_EMAIL` | Dashboard secret/business value (sync:false) | Real legal/company/bank value. Nonblank is required at production startup; do not use placeholders. |
| `BANK_NAME` | Dashboard secret/business value (sync:false) | Real legal/company/bank value. Nonblank is required at production startup; do not use placeholders. |
| `BANK_ACCOUNT_NAME` | Dashboard secret/business value (sync:false) | Real legal/company/bank value. Nonblank is required at production startup; do not use placeholders. |
| `BANK_ACCOUNT_NUMBER` | Dashboard secret/business value (sync:false) | Real legal/company/bank value. Nonblank is required at production startup; do not use placeholders. |
| `BANK_IFSC` | Dashboard secret/business value (sync:false) | Real legal/company/bank value. Nonblank is required at production startup; do not use placeholders. |
| `MEDIA_ROOT` | Blueprint/generated/reference value | /app/media on the configured persistent disk. |
| `MEDIA_STORAGE_PROVIDER` | Blueprint/generated/reference value | google_drive; required by production startup. |
| `GOOGLE_DRIVE_CLIENT_ID` | Dashboard secret/business value (sync:false) | OAuth client ID for the real Drive application. |
| `GOOGLE_DRIVE_CLIENT_SECRET` | Dashboard secret/business value (sync:false) | Private OAuth client secret. |
| `GOOGLE_DRIVE_REFRESH_TOKEN` | Dashboard secret/business value (sync:false) | Private refresh token from the intended Drive account with required scopes. |
| `GOOGLE_DRIVE_ROOT_FOLDER_ID` | Dashboard secret/business value (sync:false) | Existing writable root folder ID accessible to that account; verify ownership/permissions. |
| `GOOGLE_DRIVE_ROOT_FOLDER_NAME` | Blueprint/generated/reference value | AlphaNumeric Quotation (Blueprint default). |
| `PUBLIC_APP_URL` | Dashboard secret/business value (sync:false) | Exact public HTTPS frontend origin, e.g. https://your-service.onrender.com, without query/fragment or credentials. Use the final custom domain if applicable. |
| `EMAIL_BACKEND` | Blueprint/generated/reference value | smtp; required by production startup. |
| `EMAIL_FILE_DIR` | Blueprint/generated/reference value | /app/media/email; not proof of email delivery. |
| `SMTP_HOST` | Dashboard secret/business value (sync:false) | Actual SMTP service hostname. |
| `SMTP_PORT` | Blueprint/generated/reference value | 587 with STARTTLS, or the provider-supported STARTTLS port. |
| `SMTP_USE_TLS` | Blueprint/generated/reference value | true for STARTTLS; code uses SMTP.starttls, not implicit SMTP-over-SSL. |
| `SMTP_USERNAME` | Dashboard secret/business value (sync:false) | Provider login username. |
| `SMTP_PASSWORD` | Dashboard secret/business value (sync:false) | Private provider/app password. |
| `SMTP_FROM` | Dashboard secret/business value (sync:false) | Verified sender address for that SMTP account/domain. |

Optional settings are in `.env.example`: BOOTSTRAP_ADMIN_NAME, invitation/temporary expiry, media limits/quota warning, branding and import domain allowlist. Do not set COMPANY_LOGO_PATH to a missing file; provision a real accessible file if using it. Production CORS is disabled because the frontend is served by the same Docker service; ALLOWED_ORIGINS is development-only in this code.

On a new Blueprint, `sync:false` values are prompted during initial creation; on an existing service, add/update them manually in the Dashboard. Source: [Render Blueprint specification](https://render.com/docs/blueprint-spec). The Blueprint's `DATABASE_URL` references the internal connectionString. The configured health path is `/health`; it executes a database query. Source: [Render health checks](https://render.com/docs/health-checks).

Release sequence: validate the Blueprint; restore-test a backup for upgrades; complete PostgreSQL 0013-to-0014 and empty-database migration gates in staging; build Docker from this source root; run with the privately populated production environment; inspect startup migration/bootstrap logs; check `/health`, `/health/live`, `/health/ready`; deploy to staging Render; check HTTPS, secure cookies, same-origin image/PDF downloads and session revocation; use a real test recipient for invitation SMTP/activation/resend; perform a real Drive upload/read/permission-failure test; visually exercise all critical routes/roles at 360/390/768/1024/1440; only then promote to production.

Local staging commands (Linux/Docker host):
```sh
docker build -t alphanumeric-b2b:5.1.1 .
docker run --rm --env-file /secure/path/production.env -e PORT=8000 -p 8000:8000 -v alphanumeric-media:/app/media alphanumeric-b2b:5.1.1
curl --fail http://localhost:8000/health
curl --fail http://localhost:8000/health/ready
```
These commands are supplied for the remaining gate and have not been executed successfully here. SMTP acceptance is not inbox delivery; confirm receipt and registration using the test mailbox. Do not put credentials in the ZIP or Git repository.
