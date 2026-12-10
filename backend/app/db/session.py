from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import settings

# Supabase is the production database now. Prefer its connection string, and keep
# DATABASE_URL as the fallback for SQLite/local development and older deployments.
_url = (settings.SUPABASE_DB_URL or "").strip() or settings.DATABASE_URL

# Render, Supabase and many hosts hand out plain "postgresql://" (or "postgres://")
# URLs. SQLAlchemy then defaults to the psycopg2 driver, which isn't installed here
# (we install psycopg 3 via "psycopg[binary]"). Force the psycopg3 driver explicitly.
if _url.startswith("postgres://"):
    _url = "postgresql+psycopg://" + _url[len("postgres://"):]
elif _url.startswith("postgresql://"):
    _url = _url.replace("postgresql://", "postgresql+psycopg://", 1)

# SQLite needs this flag because FastAPI uses several threads; PostgreSQL does not.
_args = {"check_same_thread": False} if _url.startswith("sqlite") else {}
if _url.startswith("postgresql+psycopg://"):
    # Fail fast instead of hanging silently if the database is unreachable
    # (e.g. wrong region, network issue) - without this, a bad connection
    # can hang until the host's deploy health check times out.
    _args["connect_timeout"] = 10
    # Supabase requires TLS. Only add it when the URL does not already say so, and
    # only for Supabase hosts, so a local PostgreSQL setup keeps working unchanged.
    if "supabase" in _url and "sslmode=" not in _url:
        _args["sslmode"] = "require"
engine = create_engine(_url, connect_args=_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
