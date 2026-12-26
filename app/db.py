from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from .config import settings

# Normalize Supabase PostgreSQL URLs for the psycopg v3 driver.
database_url = settings.database_url.strip()
if database_url.startswith("postgres://"):
    database_url = "postgresql://" + database_url[len("postgres://"):]
if database_url.startswith("postgresql://"):
    database_url = "postgresql+psycopg://" + database_url[len("postgresql://"):]

engine = create_engine(
    database_url,
    pool_pre_ping=True,
    connect_args={"options": "-c timezone=Asia/Dhaka"},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
