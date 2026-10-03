from pydantic import Secret
from sqlactive import DBConnection
from sqlactive.base_model import ActiveRecordBaseModel


def register_model(base_model: type[ActiveRecordBaseModel]) -> None:
    """Register a SQLAlchemy base model for table creation on startup.

    Call this once per module, typically in the module's di.py or models/__init__.py:

        from shared.infrastructure.db import register_model
        from modules.users.infrastructure.persistence.models.sqlite import BaseModel
        register_model(BaseModel)
    """
    _registry.add(base_model)


# Internal registry — use register_model() to add models
_registry: set[type[ActiveRecordBaseModel]] = set()


async def init_db(database_url: Secret[str]) -> DBConnection:
    conn = DBConnection(database_url.get_secret_value(), echo=False)
    await conn.init_db(*_registry)
    return conn
