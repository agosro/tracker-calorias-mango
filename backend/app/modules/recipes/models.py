from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import JSON, ForeignKey, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Recipe(Base):
    """Una receta suya. Sus valores cada 100 g viven en un alimento, para anotarla como tal."""

    __tablename__ = "recipes"
    __table_args__ = (UniqueConstraint("user_id", "name"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID]
    name: Mapped[str]
    category: Mapped[str]
    servings: Mapped[int]
    weight: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    # Si indicó el peso final; si no, es la suma de los ingredientes (AD-13)
    weighed: Mapped[bool]
    # Como los escribió, para poder editarlos
    ingredients_text: Mapped[str]
    ingredients: Mapped[list[dict]] = mapped_column(JSON)
    food_id: Mapped[UUID] = mapped_column(ForeignKey("foods.id"))
