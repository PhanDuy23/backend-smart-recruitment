from pydantic import Secret
from sqlactive import DBConnection


async def init_db(database_url: Secret[str]) -> DBConnection:
    """Initialize database connection.

    Schema management is handled exclusively by Alembic migrations.
    Run `uv run alembic upgrade head` to apply pending migrations.

    pool_pre_ping: kiểm tra connection còn sống trước mỗi lần mượn —
    tránh lỗi "connection is closed" khi PostgreSQL đóng idle connection.
    pool_recycle: tái tạo connection định kỳ, không giữ kết nối vô thời hạn.
    """
    conn = DBConnection(
        database_url.get_secret_value(),
        echo=False,
        pool_pre_ping=True,
        pool_recycle=300,
    )
    await conn.init_db()
    return conn
