# AlphaNumeric Quotation Studio

This is the main React/Vite and FastAPI application. It contains the Automation,
Lighting, General, Invoice, and User Management modules. The original Pingo
Screens frontend is started from the sibling workspace directory and opened in
the same browser tab.

For workspace setup and the single startup command, see the
[workspace README](../../README.md).

## Local configuration

Keep local backend and frontend `.env` files out of Git. Use the adjacent
`.env.example` files as templates, and preserve the existing Clerk and database
settings. The backend virtual environment belongs at `backend/venv/`.

The backend listens on port 8000; the frontend listens on port 5174. The Vite
development proxy sends `/api` requests to the backend. Database migrations are
not run automatically during startup.
