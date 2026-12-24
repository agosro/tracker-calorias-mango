from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from app.core.config import get_settings
from app.core.database import Base

# Alembic necesita importar los modelos para detectar los cambios
from app.modules.auth import models as auth_models  # noqa: F401
from app.modules.chat import models as chat_models  # noqa: F401
from app.modules.demo import models as demo_models  # noqa: F401
from app.modules.diary import models as diary_models  # noqa: F401
from app.modules.foods import models as foods_models  # noqa: F401
from app.modules.profile import models as profile_models  # noqa: F401
from app.modules.recipes import models as recipes_models  # noqa: F401

if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name)

engine = create_engine(get_settings().database_url, poolclass=pool.NullPool)

with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
