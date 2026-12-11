# Executed verification

Baseline backend: 76 passed. Final backend: **91 passed**, including 15 added tests; 5 warnings. Final frontend: **89 passed** in 10 files, including one added test. Clean npm ci succeeded; final TypeScript/Vite build succeeded. Test commands used one frontend worker with cache disabled after worker startup failures. No assertions/tests were removed to obtain a pass. Python's optional `_wmi` detector was unavailable in the successful isolated backend harness; Python's supported fallback handled platform detection. No application behavior or assertions were changed for this workaround.

All 201 authenticated API route-method requests rejected anonymous clients with 401; health/live/readiness endpoints returned 200 against development SQLite. Route inventory contains 206 route-method entries. SQLite migrations reached 0014 from an empty database and from 0013. Synthetic 0014 customer ownership backfill is also exercised by tests.

Browser: synthetic ADMIN login/dashboard and mobile catalogue/family were observed; exact product model rendered at 360,390,768,1024,1440, with all three observed images loaded and document scrollWidth equal to clientWidth at each width. The final built dashboard, inquiry step 1 and account-access page also fit all five widths; corrected inquiry badges measured 36px each at every width, and mobile/desktop views were inspected. Model screenshots and measurement JSON are retained in the separate verification evidence archive. This is partial visual coverage; completing invitation/customer/project/operations flows and all USER/SUPER_ADMIN visual combinations is not fully verified.

PDF: synthetic quotation generated via authenticated API; all 3 quotation pages rendered and visually inspected, without clipping in this fixture. Project book cover rendered and inspected; 29-page book content covered by retained automated PDF tests, not a full page-by-page visual audit. Missing fixture product images use placeholders. Real company branding and production Drive PDF images remain unverified.

Warnings: Starlette/AnyIO deprecation and Pydantic decimal serializer warnings in synthetic tests. Poppler reported missing Symbol/ArialUnicode display-font warnings but produced readable rendered fixture pages. These warnings were not suppressed in the raw evidence.

FAILED attempts: the input showed 9 added regression failures before patching (4 initial plus 5 subsequent security cases); they passed after correction. Some frontend attempts failed to initialize workers (not assertions), duplicate runs collided on log files, one backend attempt crashed in host WMI and another encountered the prior test database lock. One interim CSS build failed because the new rule contained literal line-break escape text; it was corrected and the final direct TypeScript/Vite build passed. The final backend suite ran in an independent clean source copy, and the final frontend run used disabled cache. See raw attempt logs for exact results.

Reproduction commands from the source root:
```sh
python -m pip install -r backend/requirements-dev.txt
PYTHONPATH=backend python -m pytest backend/tests -q
cd frontend
npm ci
npm run build
npm test -- --pool=threads --maxWorkers=1 --no-file-parallelism --no-cache
```
No production container, PostgreSQL server, actual SMTP recipient, real Drive OAuth account or Render deployment was verified.
