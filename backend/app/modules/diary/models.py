from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Numeric, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class Meal(Base):
    """Una comida de un día. Agrupa registros."""

    __tablename__ = "meals"
    __table_args__ = (UniqueConstraint("user_id", "day", "kind"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID]
    day: Mapped[date]
    kind: Mapped[str]


class DiaryEntry(Base):
    """Lo que se comió, con una copia de sus valores (AD-10)."""

    __tablename__ = "diary_entries"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID]
    meal_id: Mapped[UUID] = mapped_column(ForeignKey("meals.id"), index=True)
    food_id: Mapped[UUID] = mapped_column(ForeignKey("foods.id"))
    name: Mapped[str]
    grams: Mapped[Decimal] = mapped_column(Numeric(10, 4))
    amount_text: Mapped[str | None]
    state: Mapped[str]
    kcal: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    protein: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    carbs: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    fat: Mapped[Decimal] = mapped_column(Numeric(12, 4))
    # Cambiado a mano después de guardarse (E01-REQ-20)
    corrected: Mapped[bool] = mapped_column(default=False, server_default=false())
    # Valores aproximados de la IA, no de una base de datos
    estimated: Mapped[bool] = mapped_column(default=False, server_default=false())
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(UTC)
    )

    meal: Mapped[Meal] = relationship()
