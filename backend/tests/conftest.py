from collections.abc import Iterator
from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_session
from app.core.security import LOCAL_USER_ID, get_current_user_id
from app.integrations.llm import get_llm
from app.integrations.llm.base import LLMProvider
from app.integrations.nutrition import get_brands, get_nutrition
from app.integrations.nutrition.base import FoodData, NutritionError, NutritionProvider, Portion
from app.main import app


class FakeLLM(LLMProvider):
    """Devuelve en orden las respuestas preparadas. Una excepción simula una falla."""

    def __init__(self) -> None:
        self.answers: list[dict | Exception] = []
        self.calls: list[str] = []

    def _call(
        self, instructions: str, content: str, schema: type[BaseModel], is_retry: bool
    ) -> str:
        self.calls.append(content)
        if not self.answers:
            raise AssertionError("Llamada a la IA que el test no esperaba")
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return schema.model_construct(**answer).model_dump_json(warnings=False)


class FakeNutrition(NutritionProvider):
    def __init__(self) -> None:
        self.foods: dict[str, list[FoodData]] = {}
        self.searches: list[str] = []
        self.fails = False

    def search(self, query: str) -> list[FoodData]:
        self.searches.append(query)
        if self.fails:
            raise NutritionError("caído")
        return self.foods.get(query, [])


def food(source_id: str, kcal: str, protein: str, carbs: str, fat: str, **portions) -> FoodData:
    return FoodData(
        source="usda",
        source_id=source_id,
        description=source_id,
        kcal=Decimal(kcal),
        protein=Decimal(protein),
        carbs=Decimal(carbs),
        fat=Decimal(fat),
        portions=[Portion(label=k, grams=Decimal(v)) for k, v in portions.items()],
    )


@pytest.fixture
def llm() -> FakeLLM:
    return FakeLLM()


@pytest.fixture
def nutrition() -> FakeNutrition:
    fake = FakeNutrition()
    fake.foods = {
        "chicken raw dry": [food("chicken-raw", "120", "22.5", "0", "2.62")],
        "rice raw dry": [food("rice-raw", "365", "7.13", "80", "0.66")],
        "rice cooked": [food("rice-cooked", "130", "2.69", "28.2", "0.28")],
        "egg raw dry": [food("egg-raw", "143", "12.4", "0.96", "9.96", egg="50", cup="245")],
        "banana": [food("banana", "89", "1.09", "22.8", "0.33", medium="118")],
        "cheese": [food("cheese", "300", "20", "2", "24", cup="113")],
        "milk": [food("milk", "61", "3.2", "4.8", "3.3", cup="244")],
    }
    return fake


@pytest.fixture
def brands() -> FakeNutrition:
    return FakeNutrition()


@pytest.fixture
def session() -> Iterator[Session]:
    engine = create_engine(
        "sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False}
    )
    event.listen(engine, "connect", lambda c, _: c.execute("PRAGMA foreign_keys=ON"))
    Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as session:
        yield session


@pytest.fixture
def client(
    session: Session, llm: FakeLLM, nutrition: FakeNutrition, brands: FakeNutrition
) -> Iterator[TestClient]:
    def use_session() -> Iterator[Session]:
        try:
            yield session
        finally:
            session.rollback()

    app.dependency_overrides = {
        get_session: use_session,
        get_llm: lambda: llm,
        get_nutrition: lambda: nutrition,
        get_brands: lambda: brands,
        # Los tests no dependen de lo que haya en .env; el ingreso se prueba aparte
        get_current_user_id: lambda: LOCAL_USER_ID,
    }
    yield TestClient(app, raise_server_exceptions=False)
    app.dependency_overrides = {}
