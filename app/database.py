from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker

from app.config import DATABASE_URL

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base = declarative_base()


def ensure_schema_columns(target_engine=engine) -> None:
    """Add new columns to pre-existing tables without dropping data."""
    column_specs = {
        "subjects": [
            ("slug", "VARCHAR(120)"),
            ("is_active", "BOOLEAN NOT NULL DEFAULT TRUE"),
        ],
        "pods": [
            ("current_streak", "INTEGER NOT NULL DEFAULT 0"),
            ("best_streak", "INTEGER NOT NULL DEFAULT 0"),
        ],
        "weekly_pledges": [
            ("target_sessions", "INTEGER NOT NULL DEFAULT 5"),
            ("effective_target_sessions", "INTEGER NOT NULL DEFAULT 5"),
        ],
        "checkins": [
            ("pod_id", "INTEGER"),
            ("subject_id", "INTEGER"),
            ("rescue_id", "INTEGER"),
        ],
        "rescues": [
            ("duration_minutes", "INTEGER"),
        ],
    }

    insp = inspect(target_engine)
    existing_tables = set(insp.get_table_names())
    dialect = target_engine.dialect.name

    with target_engine.begin() as conn:
        for table_name, cols in column_specs.items():
            if table_name not in existing_tables:
                continue
            existing_cols = {c["name"] for c in insp.get_columns(table_name)}
            for col_name, col_type in cols:
                if col_name in existing_cols:
                    continue
                if dialect == "postgresql":
                    conn.execute(
                        text(
                            f'ALTER TABLE "{table_name}" ADD COLUMN IF NOT EXISTS "{col_name}" {col_type}'
                        )
                    )
                else:
                    conn.execute(
                        text(
                            f'ALTER TABLE "{table_name}" ADD COLUMN "{col_name}" {col_type}'
                        )
                    )


def get_db():
    db = SessionLocal()

    try:
        yield db
    finally:
        db.close()
