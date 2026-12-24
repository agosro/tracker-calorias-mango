"""La demo: invitados con datos de ejemplo, borrado a las 24 horas y tope de IA."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest

from app.core.config import Settings, get_settings
from app.core.security import get_current_user_id, guest_id
from app.main import app
from app.modules.demo.models import DemoVisit

GUEST = UUID("00000000-0000-0000-0000-00000000000a")
OTHER = UUID("00000000-0000-0000-0000-00000000000b")
DAY = "2026-12-24"


@pytest.fixture
def demo(client):
    settings = Settings(database_url="sqlite://", gemini_api_key="x", usda_api_key="x", demo=True)
    settings.demo_visitor_limit = 2
    settings.demo_daily_limit = 3
    app.dependency_overrides[get_settings] = lambda: settings

    def enter(user_id=GUEST):
        app.dependency_overrides[get_current_user_id] = lambda: user_id
        return client.post("/api/demo/start", json={"day": DAY}).status_code

    return enter


def entries(client) -> list[str]:
    meals = client.get(f"/api/diary/days/{DAY}").json()["meals"]
    return [entry["name"] for meal in meals for entry in meal["entries"]]


def test_a_guest_starts_with_samples_only_once(demo, client):
    assert demo() == 204
    assert demo() == 204

    assert len(entries(client)) == 7
    assert len(client.get("/api/recipes").json()) == 3
    assert len(client.get("/api/foods").json()) == 10


def test_without_starting_nothing_can_be_read_or_saved(demo, client):
    demo()
    app.dependency_overrides[get_current_user_id] = lambda: OTHER

    assert client.get(f"/api/diary/days/{DAY}").status_code == 403


def test_old_visits_are_erased_and_the_rest_stays(demo, client, session):
    demo()
    demo(OTHER)
    session.get(DemoVisit, GUEST).created_at = datetime.now(UTC) - timedelta(hours=25)
    session.commit()

    demo(OTHER)

    assert session.get(DemoVisit, GUEST) is None
    assert len(entries(client)) == 7
    app.dependency_overrides[get_current_user_id] = lambda: GUEST
    assert client.get(f"/api/diary/days/{DAY}").status_code == 403
    demo()
    assert len(entries(client)) == 7


def say_hello(client) -> int:
    # Un saludo no llama a la IA, pero cuenta como pedido
    body = {"text": "hola", "sent_at": f"{DAY}T12:00:00-03:00"}
    return client.post("/api/chat/messages", json=body).status_code


def test_ai_requests_are_limited_per_guest_and_per_day(demo, client):
    demo()
    assert [say_hello(client) for _ in range(3)] == [200, 200, 429]

    demo(OTHER)
    assert [say_hello(client) for _ in range(2)] == [200, 429]
    # Lo que no usa IA sigue andando
    assert client.get("/api/foods").status_code == 200


def test_outside_the_demo_there_is_no_demo(client):
    assert client.post("/api/demo/start", json={"day": DAY}).status_code == 404


@pytest.mark.parametrize("claims", [{}, {"is_anonymous": False, "email": "a@b.com"}])
def test_only_anonymous_guests_enter_the_demo(monkeypatch, claims):
    monkeypatch.setattr("app.core.security.read_token", lambda *_: {"sub": str(GUEST), **claims})

    with pytest.raises(Exception, match="acceso"):
        guest_id("Bearer x", "https://demo.supabase.co")
