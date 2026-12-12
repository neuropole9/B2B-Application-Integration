import os
from dotenv import load_dotenv
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import sessionmaker

load_dotenv()


def _database_url():
    component_names = {
        "drivername": "DB_DRIVER",
        "username": "DB_USER",
        "password": "DB_PASSWORD",
        "host": "DB_HOST",
        "port": "DB_PORT",
        "database": "DB_NAME",
    }
    configured = {key: os.getenv(name) for key, name in component_names.items()}
    if any(value is not None for value in configured.values()):
        missing = [
            component_names[key]
            for key, value in configured.items()
            if not value
        ]
        if missing:
            raise RuntimeError(
                "Incomplete database configuration; missing "
                + ", ".join(missing)
            )
        return URL.create(
            **{
                **configured,
                "port": int(configured["port"]),
                "query": {"charset": os.getenv("DB_CHARSET", "utf8mb4")},
            }
        )

    database_url = os.getenv("DATABASE_URL")
    if not database_url:
        raise RuntimeError("DATABASE_URL missing in backend/.env")
    return database_url


engine = create_engine(_database_url(), pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
