from __future__ import annotations
import os
from dotenv import load_dotenv
load_dotenv()

def get_clerk_settings():
    secret = os.getenv("CLERK_SECRET_KEY", "").strip()
    jwt_key = os.getenv("CLERK_JWT_KEY", "").replace("\\n", "\n").strip()
    origin = os.getenv("FRONTEND_ORIGIN", "http://127.0.0.1:5174").rstrip("/")
    if not secret or not jwt_key:
        raise RuntimeError("CLERK_SECRET_KEY and CLERK_JWT_KEY are required")
    return secret, jwt_key, origin
