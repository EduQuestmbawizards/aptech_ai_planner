from sqlalchemy import MetaData, create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker
from sqlalchemy.pool import NullPool
from app.core.config import settings

db_url = settings.DATABASE_URL

# Normalize PostgreSQL URL for SQLAlchemy psycopg2 driver
if db_url.startswith("postgres://"):
    db_url = db_url.replace("postgres://", "postgresql+psycopg2://", 1)
elif db_url.startswith("postgresql://") and not db_url.startswith("postgresql+"):
    db_url = db_url.replace("postgresql://", "postgresql+psycopg2://", 1)

engine_kwargs = {
    "pool_pre_ping": True,
}

if db_url.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}
elif ":6543" in db_url:
    # Supabase Transaction Pooler (port 6543) requires NullPool to prevent prepared statement conflicts
    engine_kwargs["poolclass"] = NullPool
else:
    # Supabase direct connection (port 5432) or Session pooler
    engine_kwargs["pool_size"] = 10
    engine_kwargs["max_overflow"] = 20
    engine_kwargs["pool_recycle"] = 300

engine = create_engine(db_url, **engine_kwargs)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

_pg_schema = settings.DB_SCHEMA.strip() if (not db_url.startswith("sqlite") and settings.DB_SCHEMA) else None
Base = declarative_base(metadata=MetaData(schema=_pg_schema)) if _pg_schema else declarative_base()

def ensure_db_schema():
    """Ensure the isolated PostgreSQL schema exists before creating or querying tables."""
    if _pg_schema and engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            conn.execute(text(f"CREATE SCHEMA IF NOT EXISTS {_pg_schema}"))

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

