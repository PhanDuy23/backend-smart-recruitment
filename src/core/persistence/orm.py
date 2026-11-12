"""Single ORM registry for the application.

All table models should inherit from AppBase (directly or via module BaseModel aliases)
so foreign keys resolve across modules (e.g. jd_embeddings → job_descriptions).
"""

from sqlactive import ActiveRecordBaseModel
from sqlalchemy import MetaData

_naming_convention = {
    'ix': 'ix_%(column_0_label)s',
    'uq': 'uq_%(table_name)s_%(column_0_name)s',
    'ck': 'ck_%(table_name)s_%(constraint_name)s',
    'fk': 'fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s',
    'pk': 'pk_%(table_name)s',
}


class AppBase(ActiveRecordBaseModel):
    __abstract__ = True
    metadata = MetaData(naming_convention=_naming_convention)
