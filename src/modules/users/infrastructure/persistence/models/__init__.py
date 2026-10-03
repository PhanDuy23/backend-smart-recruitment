from modules.users.infrastructure.persistence.models.sqlite import BaseModel
from shared.infrastructure.db import register_model

# Register this module's base model so init_db() creates the tables
register_model(BaseModel)
