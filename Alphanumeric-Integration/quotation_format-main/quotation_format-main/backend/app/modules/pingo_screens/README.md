# Pingo Screens backend integration

The module uses the existing Clerk verification and active-user registry. Each
active Clerk user receives a private Pingo workspace; quotation and customer
queries are filtered by that workspace. This maps the source Supabase
organization/member boundary to the integrated application's existing
per-user ownership model because the integrated application has no shared
organization or membership tables. No second authentication system or
Supabase connection is used.

The source editor stores uploaded product images inline in quotation data, so
they remain in the configured database's JSON columns. Issued PDFs are stored
as private binary data and served only after the same ownership check. Supabase Storage
is not required. The issue operation validates pricing on the server, stores
an immutable PDF and quotation snapshot, and records an audit event.

The Pingo frontend previously stored drafts in browser `localStorage`. An
empty workspace offers an opt-in import when that legacy key is available to
the current origin; the browser copy is not removed. Browser storage is
origin-specific, so data saved on the standalone app's different host or port
must be exported/imported separately before retiring that origin. No remote
Supabase data is imported, and no production data migration is performed.

The current local `backend/.env` targets MySQL 8.0.46 database `quotation_db`;
the Pingo migration uses SQLAlchemy's generic UUID/JSON types for that actual
configuration. Apply the additive Alembic revision `pingo_20261203` before
using Pingo Screens. Its downgrade only removes the new
Pingo-prefixed tables and must not be used where those tables contain data.
