from sqlactive import ActiveRecordBaseModel
from sqlalchemy import MetaData

# Naming convention ensures all constraints get predictable names
# so Alembic can generate correct drop_constraint() in downgrade()
_naming_convention = {
    'ix': 'ix_%(column_0_label)s',
    'uq': 'uq_%(table_name)s_%(column_0_name)s',
    'ck': 'ck_%(table_name)s_%(constraint_name)s',
    'fk': 'fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s',
    'pk': 'pk_%(table_name)s',
}


class BaseModel(ActiveRecordBaseModel):
    __abstract__ = True
    metadata = MetaData(naming_convention=_naming_convention)
