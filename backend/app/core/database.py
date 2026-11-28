from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import declarative_base, sessionmaker
from backend.app.core.config import settings

engine = create_engine(
    settings.DATABASE_URL,
    connect_args={"check_same_thread": False} if "sqlite" in settings.DATABASE_URL else {}
)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_database_schema() -> None:
    """Create tables and apply the small, SQLite-safe additive migrations.

    This project is intentionally self-hosted.  Keeping these migrations
    additive means an existing local paper-trading database remains usable
    after an upgrade without silently deleting any trading history.
    """
    Base.metadata.create_all(bind=engine)

    if engine.dialect.name != "sqlite":
        return

    additions = {
        "signals": {
            "signal_key": "VARCHAR",
        },
        "trades": {
            "signal_key": "VARCHAR",
            "closed_at": "DATETIME",
        },
        "bot_state": {
            "starting_equity": "FLOAT",
            "peak_equity": "FLOAT",
            "last_heartbeat": "DATETIME",
            "last_error": "TEXT",
        },
    }

    with engine.begin() as connection:
        inspector = inspect(connection)
        for table_name, columns in additions.items():
            existing = {column["name"] for column in inspector.get_columns(table_name)}
            for column_name, column_type in columns.items():
                if column_name not in existing:
                    connection.execute(text(
                        f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_type}"
                    ))

        connection.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS ux_signals_signal_key "
            "ON signals(signal_key) WHERE signal_key IS NOT NULL"
        ))
        connection.execute(text(
            "CREATE UNIQUE INDEX IF NOT EXISTS ux_trades_signal_key "
            "ON trades(signal_key) WHERE signal_key IS NOT NULL"
        ))
