"""Read-only media diagnosis. Never deletes records or guesses replacement files."""
import argparse
import json
from pathlib import Path
from sqlalchemy import select
from app.db import SessionLocal
from app import models as m
from app.config import settings
from app.media_storage import get_media_provider


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--id", action="append", dest="ids", help="Inspect an exact media UUID (repeatable)")
    parser.add_argument("--dry-run", action="store_true", help="Compatibility flag; every run is read-only")
    args = parser.parse_args()
    counts = {"ready": 0, "missing_record": 0, "missing_object": 0, "archived": 0, "not_ready": 0, "provider_error": 0, "orphan": 0}
    print(json.dumps({"media_root": str(Path(settings.media_root).expanduser().resolve()), "read_only": True}))
    with SessionLocal() as db:
        rows = [db.get(m.ProductMedia, mid) for mid in args.ids] if args.ids else list(db.scalars(select(m.ProductMedia)))
        for index, row in enumerate(rows):
            if not row:
                counts["missing_record"] += 1
                print(json.dumps({"id": args.ids[index], "diagnosis": "missing_record"})); continue
            value = {"id": row.id, "product_id": row.product_id, "family_id": row.product_family_id,
                     "workspace": (row.product or row.family).workspace if (row.product or row.family) else row.workspace,
                     "provider": row.storage_provider, "storage_key": row.storage_key,
                     "provider_file_id": row.provider_file_id, "upload_status": row.upload_status,
                     "archived": row.archived_at is not None, "url": f"/api/v1/product-media/{row.id}/file"}
            state = "archived" if row.archived_at else "not_ready" if row.upload_status != "READY" else "orphan" if not (row.product or row.family) else "ready"
            try:
                value["object_exists"] = get_media_provider(row.storage_provider).exists(row.provider_file_id or row.storage_key, row.storage_key)
                if not value["object_exists"] and state == "ready": state = "missing_object"
            except Exception as exc:
                # Only exception class is reported; provider messages may contain tokens/PII.
                state = "provider_error"; value["error_type"] = type(exc).__name__
            value["diagnosis"] = state; counts[state] += 1; print(json.dumps(value))
    print(json.dumps({"counts": counts}))
    return 2 if counts["provider_error"] else 1 if any(value for key, value in counts.items() if key != "ready") else 0


if __name__ == "__main__": raise SystemExit(main())
