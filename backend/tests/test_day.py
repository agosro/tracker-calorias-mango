import pytest
from sqlalchemy import select

from app.modules.diary.models import DiaryEntry

DAY = "2026-12-24"


@pytest.fixture
def day(client):
    def _day():
        response = client.get(f"/api/diary/days/{DAY}")
        assert response.status_code == 200, response.text
        return response.json()

    return _day


@pytest.fixture
def add(client):
    def _add(meal, source_id, query, grams=100, **extra):
        body = {
            "day": DAY,
            "meal": meal,
            "grams": grams,
            "name": source_id,
            "state": "raw",
            "source": "usda",
            "source_id": source_id,
            "query": query,
            **extra,
        }
        return client.post("/api/diary/entries", json=body)

    return _add


def meal_of(day, kind):
    return next(meal for meal in day["meals"] if meal["kind"] == kind)


def test_an_empty_day_shows_the_five_meals(day):
    result = day()
    assert [m["kind"] for m in result["meals"]] == [
        "breakfast",
        "lunch",
        "merienda",
        "dinner",
        "snack",
    ]
    assert result["total"]["kcal"] == 0


def test_adds_by_hand_without_the_ai_and_totals_the_day(add, day, llm):
    assert add("lunch", "chicken-raw", "chicken raw dry", 150).status_code == 200
    add("snack", "banana", "banana", 100)

    result = day()

    assert meal_of(result, "lunch")["total"]["kcal"] == 180
    assert meal_of(result, "snack")["total"]["kcal"] == 89
    assert meal_of(result, "dinner")["entries"] == []
    assert result["total"]["kcal"] == 269
    assert llm.calls == []


def test_changing_grams_recalculates_and_marks_it_corrected(add, client, session):
    [entry] = meal_of(add("lunch", "chicken-raw", "chicken raw dry", 150).json(), "lunch")[
        "entries"
    ]
    assert session.scalar(select(DiaryEntry.corrected)) is False

    result = client.patch(f"/api/diary/entries/{entry['id']}", json={"grams": 200}).json()

    lunch = meal_of(result, "lunch")
    assert (lunch["total"]["kcal"], lunch["total"]["protein"]) == (240, 45)
    assert result["total"]["kcal"] == 240
    assert session.scalar(select(DiaryEntry.corrected)) is True


def test_saving_without_changes_is_not_a_correction(add, client, session):
    [entry] = meal_of(add("lunch", "banana", "banana").json(), "lunch")["entries"]

    client.patch(f"/api/diary/entries/{entry['id']}", json={"grams": 100, "meal": "lunch"})

    assert session.scalar(select(DiaryEntry.corrected)) is False


def test_moves_to_another_meal(add, client):
    [entry] = meal_of(add("lunch", "banana", "banana").json(), "lunch")["entries"]

    result = client.patch(f"/api/diary/entries/{entry['id']}", json={"meal": "dinner"}).json()

    assert meal_of(result, "lunch")["entries"] == []
    assert meal_of(result, "dinner")["total"]["kcal"] == 89


def test_deleting_lowers_the_total(add, client):
    add("lunch", "chicken-raw", "chicken raw dry", 150)
    [entry] = meal_of(add("snack", "banana", "banana").json(), "snack")["entries"]

    result = client.delete(f"/api/diary/entries/{entry['id']}").json()

    assert result["total"]["kcal"] == 180
    assert client.delete(f"/api/diary/entries/{entry['id']}").status_code == 404


@pytest.mark.parametrize("grams", [0, -5, 6000])
def test_rejects_impossible_amounts(add, grams):
    assert add("lunch", "banana", "banana", grams).status_code == 422


def test_rejects_a_food_that_the_source_does_not_have(add, day):
    assert add("lunch", "invented", "banana").status_code == 404
    assert day()["total"]["kcal"] == 0


def test_search_lists_what_was_used_before_first(add, client, llm, nutrition):
    llm.answers = [
        {
            "foods": [
                {
                    "name": "arroz",
                    "search_term": "rice",
                    "state": "unspecified",
                    "quantity": 100,
                    "unit": "g",
                }
            ],
            "meal": "lunch",
        },
        {"picks": [{"request": 0, "option": 0, "portion": None}]},
    ]
    client.post(
        "/api/chat/messages", json={"text": "almorcé arroz", "sent_at": f"{DAY}T13:00:00-03:00"}
    )

    llm.answers = [{"english": "rice"}]
    [match] = client.get("/api/foods/search", params={"q": "Arroz"}).json()

    assert (match["name"], match["state"], match["saved"]) == ("Arroz", "raw", True)
    assert add("dinner", match["source_id"], "arroz").status_code == 200


def test_search_reports_when_the_source_fails(client, llm, nutrition):
    nutrition.fails = True
    llm.answers = [{"english": "banana"}]
    response = client.get("/api/foods/search", params={"q": "banana"})
    assert response.status_code == 503


def test_chat_offers_manual_entry_and_remembers_a_deleted_record(client, llm):
    llm.answers = [
        {
            "foods": [
                {
                    "name": "unicornio",
                    "search_term": "unicorn",
                    "state": "unspecified",
                    "quantity": 100,
                    "unit": "g",
                }
            ],
            "meal": "lunch",
        },
        {"estimates": [{"request": 0, "recognized": False}]},
    ]
    sent = {"text": "comí unicornio", "sent_at": f"{DAY}T13:00:00-03:00"}
    reply = client.post("/api/chat/messages", json=sent).json()[1]
    assert reply["offer_manual"] is True
    assert reply["saved"] is False


def test_search_shows_the_state_apart_from_the_name(client, llm, nutrition):
    llm.answers = [{"english": "banana"}, {"names": ["Banana"]}]
    nutrition.foods["banana"] = [
        nutrition.foods["banana"][0].model_copy(update={"description": "Banana, raw"})
    ]
    [match] = client.get("/api/foods/search", params={"q": "banana"}).json()
    assert (match["name"], match["state"]) == ("Banana", "raw")


YOGUR = {
    "name": "Yogur Las Tres Niñas",
    "per_grams": 200,
    "kcal": 160,
    "protein": 6,
    "carbs": 24,
    "fat": 4,
    "grams_per_unit": 125,
}


def test_a_food_from_its_label_is_saved_and_used_by_the_chat(client, llm, nutrition):
    match = client.post("/api/foods", json=YOGUR).json()
    # 160 kcal cada 200 g son 80 cada 100 g
    assert (match["kcal"], match["source"]) == (80, "label")
    llm.answers = [{"english": "tres ninas"}]
    [found] = client.get("/api/foods/search", params={"q": "tres ninas"}).json()
    assert found["name"] == "Yogur Las Tres Niñas"

    llm.answers = [
        {
            "foods": [
                {
                    "name": "yogur las tres niñas",
                    "search_term": "yogurt",
                    "state": "unspecified",
                    "quantity": 1,
                    "unit": "measure",
                    "measure": "unit",
                }
            ],
            "meal": "merienda",
        }
    ]
    sent = {"text": "merendé un yogur las tres niñas", "sent_at": f"{DAY}T17:00:00-03:00"}
    reply = client.post("/api/chat/messages", json=sent).json()[1]
    [entry] = reply["entries"]

    assert entry["state"] == "not_applicable" and "crudo" not in reply["text"]
    assert (entry["grams"], entry["kcal"], entry["estimated"]) == (125, 100, False)
    # La única búsqueda en la fuente es la de arriba, no la del chat
    assert nutrition.searches == ["tres ninas"]


@pytest.mark.parametrize("wrong", [{"kcal": 2000}, {"protein": 300}, {"per_grams": 0}])
def test_rejects_label_values_that_cannot_be(client, wrong):
    assert client.post("/api/foods", json={**YOGUR, **wrong}).status_code == 422


def test_search_in_spanish_asks_usda_in_english(client, llm, nutrition):
    nutrition.foods["banana"], nutrition.foods["avocado"] = [], nutrition.foods["banana"]
    llm.answers = [{"english": "avocado"}, {"names": ["Palta"]}]

    [match] = client.get("/api/foods/search", params={"q": "palta"}).json()

    assert (match["name"], match["query"]) == ("Palta", "avocado")
    assert nutrition.searches == ["avocado"]


def rice_answers(**meal):
    food = {
        "name": "arroz",
        "search_term": "rice",
        "state": "unspecified",
        "quantity": 100,
        "unit": "g",
    }
    return [{"foods": [food], **meal}, {"picks": [{"request": 0, "option": 0}]}]


def say_to_chat(client, text, **extra):
    body = {"text": text, "sent_at": f"{DAY}T21:00:00-03:00", **extra}
    return client.post("/api/chat/messages", json=body).json()[1]


def test_last_night_goes_to_yesterday(client, llm):
    llm.answers = rice_answers(meal="dinner", another_day=True, days_ago=1)

    reply = say_to_chat(client, "anoche cené 100 g de arroz")

    assert reply["day"] == "2026-12-23"
    assert "de ayer, 23/12" in reply["text"]
    assert client.get(f"/api/diary/days/{DAY}").json()["total"]["kcal"] == 0


def test_the_chosen_day_is_kept_while_it_asks_the_meal(client, llm):
    llm.answers = rice_answers()

    first = say_to_chat(client, "comí 100 g de arroz", day="2026-12-20")
    assert first["question"] == "meal"
    assert first["suggested_meal"] is None
    reply = say_to_chat(client, "en el almuerzo")

    assert reply["day"] == "2026-12-20"
    assert "del 20/12" in reply["text"]


def test_month_marks_days_and_counts_the_complete_ones(add, client):
    for meal in ("breakfast", "lunch", "merienda", "dinner"):
        add(meal, "banana", "banana", 100)
    add("breakfast", "banana", "banana", 100, day="2026-12-22")
    add("lunch", "banana", "banana", 100, day="2026-12-22")
    add("snack", "banana", "banana", 100, day="2026-12-22")
    add("dinner", "banana", "banana", 100, day="2026-11-30")

    month = client.get("/api/diary/months/2026/12").json()

    assert month["days"] == [
        {"day": "2026-12-22", "complete": False},
        {"day": DAY, "complete": True},
    ]
    assert month["complete_days"] == 1


def test_the_day_says_what_is_left_of_the_goals(add, client, day):
    assert (day()["goals"]["kcal"], day()["remaining"]["kcal"]) == (1700, 1700)
    goals = {"kcal": 2000, "protein": 100, "carbs": 200, "fat": 70}
    assert client.put("/api/profile/goals", json=goals).status_code == 200

    add("lunch", "banana", "banana", 100)

    assert day()["remaining"]["kcal"] == 2000 - day()["total"]["kcal"]
    assert client.get("/api/profile/preferences").json()["theme"] == "cream"


def test_changing_the_theme_keeps_the_goals(client):
    client.put("/api/profile/goals", json={"kcal": 2000, "protein": 1, "carbs": 2, "fat": 3})
    client.put("/api/profile/preferences", json={"theme": "dark"})

    assert client.get("/api/profile/goals").json()["kcal"] == 2000
    assert client.get("/api/profile/preferences").json()["theme"] == "dark"


def test_asking_what_is_left_saves_nothing(client, llm, day):
    llm.answers = [{"foods": [], "asks_remaining": True}]

    reply = say_to_chat(client, "¿cuánta proteína me falta?")

    assert "1700 kcal, 130 g de proteínas, 160 g de carbohidratos y 60 g de grasas" in reply["text"]
    assert reply["entries"] == []
    assert day()["total"]["kcal"] == 0
