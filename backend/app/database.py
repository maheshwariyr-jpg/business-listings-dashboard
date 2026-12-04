from collections.abc import Iterator

from sqlalchemy import URL, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import settings


def build_database_url(database_name: str) -> URL:
    # URL.create escapes special characters in the password for us.
    return URL.create(
        "mysql+pymysql",
        username=settings.db_user,
        password=settings.db_password,
        host=settings.db_host,
        port=settings.db_port,
        database=database_name,
        query={"charset": "utf8mb4"},
    )


engine = create_engine(
    build_database_url(settings.db_name),
    pool_pre_ping=True,
    connect_args={"connect_timeout": 5},
)
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    """Provide one database session per request and always close it."""
    with SessionLocal() as session:
        yield session
