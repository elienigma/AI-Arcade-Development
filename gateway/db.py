from sqlalchemy import Column, ForeignKey, Integer, MetaData, String, Table, create_engine, event

from shared.arcade import setting
from shared.runtime import DATA

engine = create_engine(setting("DATABASE_URL", f"sqlite:///{DATA / 'gateway.sqlite3'}"),
                       pool_pre_ping=True)
if engine.dialect.name == "sqlite":
    @event.listens_for(engine, "connect")
    def foreign_keys(conn, _):
        conn.execute("PRAGMA foreign_keys=ON")

metadata = MetaData()
users = Table("users", metadata,
    Column("id", String(32), primary_key=True),
    Column("email", String(254), unique=True, nullable=False),
    Column("username", String(20), nullable=False),
    Column("username_key", String(20), unique=True, nullable=False),
    Column("password_hash", String(255), nullable=False),
    Column("version", Integer, nullable=False, default=0))
sessions = Table("sessions", metadata,
    Column("sid", String(32), primary_key=True),
    Column("owner", ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("refresh", String(64), nullable=False, unique=True),
    Column("expires", Integer, nullable=False))
spent_refresh = Table("spent_refresh", metadata,
    Column("refresh", String(64), primary_key=True),
    Column("sid", String(32), nullable=False),
    Column("expires", Integer, nullable=False))
resets = Table("reset_tokens", metadata,
    Column("digest", String(64), primary_key=True),
    Column("owner", ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("expires", Integer, nullable=False))
results = Table("results", metadata,
    Column("game", String(15), primary_key=True),
    Column("game_id", String(32), primary_key=True),
    Column("owner", ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
    Column("points", Integer, nullable=False),
    Column("used", Integer, nullable=False))
