from decimal import Decimal

import pytest

DAY = "2026-12-24"


def spoken(name, quantity, unit="g", **extra):
    return {
        "name": name,
        "search_term": name,
        "state": "not_applicable",
        "quantity": quantity,
        "unit": unit,
        **extra,
    }


@pytest.fixture
def create(client, llm, nutrition):
    """Una receta de 100 g de banana y 100 g de banana, 4 porciones."""

    def _create(**changes):
        llm.answers += [
            {"foods": [spoken("banana", 100), spoken("banana", 100)]},
            {"picks": [{"request": 0, "option": 0}, {"request": 1, "option": 0}]},
        ]
        body = {
            "name": "Gelatina de frambuesa",
            "ingredients_text": "100 g de banana y 100 g de banana",
            "servings": 4,
            **changes,
        }
        return client.post("/api/chat/recipes", json=body)

    return _create


def say(client, text):
    body = {"text": text, "sent_at": f"{DAY}T17:00:00-03:00"}
    return client.post("/api/chat/messages", json=body).json()[1]


def test_code_adds_up_the_ingredients(create):
    recipe = create().json()

    total = recipe["total"]["kcal"]
    assert total == sum(item["kcal"] for item in recipe["ingredients"])
    assert recipe["weight"] == 200
    assert recipe["per_serving"]["kcal"] == pytest.approx(total / 4)
    assert recipe["per_100g"]["kcal"] == pytest.approx(total / 2)


@pytest.mark.parametrize(
    ("amount", "grams"),
    [
        (spoken("gelatina de frambuesa", 0.25, "whole"), 50),
        (spoken("gelatina de frambuesa", 2, "measure", measure="serving"), 100),
        (spoken("gelatina de frambuesa", 80), 80),
    ],
)
def test_eats_a_part_by_fraction_serving_or_weight(create, client, llm, amount, grams):
    total = create().json()["total"]["kcal"]
    llm.answers = [{"foods": [amount], "meal": "merienda"}]

    [entry] = say(client, "comí de mi gelatina")["entries"]

    assert entry["grams"] == grams
    assert entry["kcal"] == pytest.approx(total * grams / 200)


def test_the_final_weight_replaces_the_sum(create, client, llm):
    total = create(final_weight=400).json()["total"]["kcal"]
    llm.answers = [{"foods": [spoken("gelatina de frambuesa", 100)], "meal": "merienda"}]

    [entry] = say(client, "comí 100 g de gelatina")["entries"]

    assert entry["kcal"] == pytest.approx(total / 4)


def test_editing_or_deleting_does_not_change_past_days(create, client, llm):
    recipe = create().json()
    llm.answers = [{"foods": [spoken("gelatina de frambuesa", 1, "whole")], "meal": "merienda"}]
    say(client, "comí toda la gelatina")
    before = client.get(f"/api/diary/days/{DAY}").json()["total"]

    llm.answers = [{"foods": [spoken("banana", 500)]}]
    body = {"name": "Gelatina", "ingredients_text": "500 g de banana", "servings": 1}
    assert client.put(f"/api/chat/recipes/{recipe['id']}", json=body).status_code == 200
    assert client.delete(f"/api/recipes/{recipe['id']}").status_code == 204

    assert client.get(f"/api/diary/days/{DAY}").json()["total"] == before
    assert client.get("/api/recipes").json() == []


def test_asks_for_a_missing_amount_and_saves_nothing(client, llm):
    llm.answers = [{"foods": [spoken("banana", None)]}]
    body = {"name": "Licuado", "ingredients_text": "banana", "servings": 1}

    response = client.post("/api/chat/recipes", json=body)

    assert response.status_code == 422
    assert "banana" in response.json()["message"]
    assert client.get("/api/recipes").json() == []


def test_two_recipes_cannot_share_a_name(create):
    create()
    assert create().status_code == 409


def test_shows_up_in_the_manual_search(create, client, llm):
    create()
    llm.answers = [{"english": "gelatin"}]

    [match] = client.get("/api/foods/search", params={"q": "gelatina"}).json()

    assert (match["source"], match["name"]) == ("recipe", "Gelatina de frambuesa")
    assert Decimal(str(match["kcal"])) > 0


def test_a_whole_banana_is_one_unit(client, llm, nutrition):
    llm.answers = [
        {"foods": [spoken("banana", 1, "whole")], "meal": "merienda"},
        {"picks": [{"request": 0, "option": 0, "portion": 0}]},
    ]

    reply = say(client, "comí una banana")

    assert reply["question"] is None
    assert reply["entries"][0]["grams"] > 0
