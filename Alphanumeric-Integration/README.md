# AlphaNumeric Integrated Application

The workspace combines the existing Quotation Studio, the original Pingo Screens
frontend, and the Invoice module already integrated into Quotation Studio.

## Start the application

After completing the one-time setup below, run this from the main frontend
folder:

```powershell
cd quotation_format-main\quotation_format-main\frontend
npm run dev
```

The command starts and checks:

- Main FastAPI backend on `http://127.0.0.1:8000`
- Main React frontend on `http://127.0.0.1:5174`
- Original Pingo Screens frontend on `http://localhost:8080`

Open the main application at `http://127.0.0.1:5174`. Select Pingo Screens to
open the original application in the same tab. Its Back to Home button returns
to the main application at port 5174. Invoice is part of the main frontend and
FastAPI backend; it does not need a separate server.

The workspace root's `npm run dev:all` command is an equivalent launcher. Both
launchers reuse healthy services on their configured ports, report conflicts
instead of changing ports, prefix service logs, and stop services they started
when the launcher receives Ctrl+C.

## One-time setup on Windows

Required tools: Node.js 20 or newer, Corepack/pnpm, and Python 3.11 or newer.
The existing local `.env` files and backend virtual environment are intentionally
not stored in Git.

1. Install main frontend dependencies:

   ```powershell
   npm ci --prefix quotation_format-main\quotation_format-main\frontend
   ```

2. Install original Pingo Screens dependencies:

   ```powershell
   corepack pnpm --dir Pingo-Quotation-generator-main\Pingo-Quotation-generator-main install --frozen-lockfile
   ```

3. If the main backend virtual environment is not present, create it and install
   backend requirements:

   ```powershell
   py -m venv quotation_format-main\quotation_format-main\backend\venv
   .\quotation_format-main\quotation_format-main\backend\venv\Scripts\python.exe -m pip install -r quotation_format-main\quotation_format-main\backend\requirements.txt
   ```

4. Create local environment files from the tracked examples and fill them with
   your own existing Clerk and database settings. Never commit the resulting
   `.env` files:

   ```powershell
   Copy-Item quotation_format-main\quotation_format-main\backend\.env.example quotation_format-main\quotation_format-main\backend\.env
   Copy-Item quotation_format-main\quotation_format-main\frontend\.env.example quotation_format-main\quotation_format-main\frontend\.env
   ```

Do not run database migrations as part of startup. Review and apply migrations
separately using the existing database's migration history.

## Runtime layout

- `quotation_format-main\quotation_format-main\` is the main Quotation Studio
  source and its existing Python virtual environment location.
- `Pingo-Quotation-generator-main\Pingo-Quotation-generator-main\` is the
  original Pingo Screens source used by the launcher.
- Invoice runs through the integrated main application. Its original standalone
  project is not needed to start the integrated application.

The main backend uses the database URL in its local environment. Do not replace
it with another database dialect or migrate data without reviewing the existing
schema and migration state.
