import os
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from database.models import Base
from sqlalchemy import text
from sqlalchemy import inspect
import sys

# Ensure we're reading from the correct root path
ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(ROOT_DIR, 'database', 'jobs.db')
engine = create_engine(f"sqlite:///{DB_PATH}", echo=False)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def _sqlite_add_column_if_missing(table_name: str, column_name: str, ddl_fragment: str) -> None:
    """
    Lightweight migration helper for SQLite.
    SQLite supports ADD COLUMN but not DROP COLUMN (without table rebuild),
    so we only add new columns if missing.
    """
    inspector = inspect(engine)
    cols = {c["name"] for c in inspector.get_columns(table_name)}
    if column_name in cols:
        return
    with engine.begin() as conn:
        conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {ddl_fragment}"))

def init_db():
    print(f"Initializing database at {DB_PATH}...")
    Base.metadata.create_all(bind=engine)
    # Apply minimal migrations for existing DBs (additive only)
    try:
        # jobs table additions
        _sqlite_add_column_if_missing("jobs", "apply_url", "VARCHAR(1024)")
        _sqlite_add_column_if_missing("jobs", "apply_email", "VARCHAR(255)")
        _sqlite_add_column_if_missing("jobs", "match_score_before", "FLOAT")
        _sqlite_add_column_if_missing("jobs", "keywords_added_json", "TEXT")
        _sqlite_add_column_if_missing("jobs", "skills_gap_json", "TEXT")
        _sqlite_add_column_if_missing("jobs", "recommendations_json", "TEXT")

        # applications table additions
        _sqlite_add_column_if_missing("applications", "status", "VARCHAR(50) DEFAULT 'queued'")
        _sqlite_add_column_if_missing("applications", "error", "TEXT")
    except Exception as e:
        # Avoid failing setup entirely due to migrations; runtime logs will show issues.
        print(f"Warning: migrations failed: {e}")
    print("Database initialized successfully.")

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

if __name__ == "__main__":
    init_db()
