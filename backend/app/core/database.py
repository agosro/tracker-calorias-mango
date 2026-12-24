from collections.abc import Iterator
from functools import lru_cache

from sqlalchemy import Engine, MetaData, create_engine
from sqlalchemy.orm import DeclarativeBase, Session

from app.core.config import get_settings

# Nombres fijos para que Alembic pueda modificar o borrar restricciones
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


@lru_cache
def get_engine() -> Engine:
    # hide_parameters: los errores no muestran lo que se comió en los logs
    return create_engine(get_settings().database_url, pool_pre_ping=True, hide_parameters=True)


def warm_up() -> None:
    """Abre la primera conexión al arrancar, para que no la pague el primer mensaje."""
    get_engine().connect().close()


def get_session() -> Iterator[Session]:
    """Una sesión por pedido. Quien la usa decide cuándo confirmar; si algo falla, se deshace."""
    with Session(get_engine(), expire_on_commit=False) as session:
        yield session
