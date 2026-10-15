from pydantic import Secret
from sqlactive import DBConnection


async def init_db(database_url: Secret[str]) -> DBConnection:
    """Initialize database connection.

    Schema management is handled exclusively by Alembic migrations.
    Run `uv run alembic upgrade head` to apply pending migrations.
    """
    conn = DBConnection(database_url.get_secret_value(), echo=False)
    await conn.init_db()
    return conn
