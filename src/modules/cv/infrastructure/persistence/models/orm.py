from core.persistence.orm import AppBase


class BaseModel(AppBase):
    """Module alias for the app-wide ORM base."""

    __abstract__ = True
