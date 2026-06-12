from app.core.config import Settings

def test_database_url_is_normalized_to_psycopg():
    s = Settings(DATABASE_URL="postgresql://u:p@host/db?sslmode=require", AUTH_SECRET="x")
    assert s.sqlalchemy_url.startswith("postgresql+psycopg://")
    assert "sslmode=require" in s.sqlalchemy_url

def test_postgres_scheme_also_normalized():
    s = Settings(DATABASE_URL="postgres://u:p@host/db", AUTH_SECRET="x")
    assert s.sqlalchemy_url.startswith("postgresql+psycopg://")
