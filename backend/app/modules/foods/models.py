from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import JSON, ForeignKey, Numeric, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Food(Base):
    """Alimento con sus valores cada 100 g."""

    __tablename__ = "foods"
    __table_args__ = (UniqueConstraint("source", "source_id"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    source: Mapped[str]
    source_id: Mapped[str]
    description: Mapped[str]
    kcal: Mapped[Decimal] = mapped_column(Numeric(10, 4))
    protein: Mapped[Decimal] = mapped_column(Numeric(10, 4))
    carbs: Mapped[Decimal] = mapped_column(Numeric(10, 4))
    fat: Mapped[Decimal] = mapped_column(Numeric(10, 4))
    portions: Mapped[list[dict[str, str]]] = mapped_column(JSON)
    # Para cuántos gramos estaba la tabla que ella cargó, para mostrársela igual
    label_grams: Mapped[Decimal | None] = mapped_column(Numeric(10, 4))


class FoodChoice(Base):
    """Qué alimento corresponde a un nombre dicho por la persona, según su estado (AD-8)."""

    __tablename__ = "food_choices"
    __table_args__ = (UniqueConstraint("user_id", "name", "state"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID]
    name: Mapped[str]
    state: Mapped[str]
    # Palabras de búsqueda en inglés, sin el estado. Sirven para pasar de crudo a cocido
    search_term: Mapped[str]
    food_id: Mapped[UUID] = mapped_column(ForeignKey("foods.id"))
    favorite: Mapped[bool] = mapped_column(default=False, server_default=false())

    # En la misma consulta: cada ida a la base cuesta tiempo
    food: Mapped[Food] = relationship(lazy="joined")
