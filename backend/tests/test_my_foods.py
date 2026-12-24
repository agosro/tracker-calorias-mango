import pytest

LABEL = {
    "name": "Alfajor de maicena",
    "per_grams": 50,
    "kcal": 200,
    "protein": 3,
    "carbs": 30,
    "fat": 8,
    "grams_per_unit": 50,
}


def add(client, **changes):
    assert client.post("/api/foods", json={**LABEL, **changes}).status_code == 200
    return client.get("/api/foods").json()


def test_lists_her_foods_per_100_grams(client):
    [food] = add(client)

    assert (food["name"], food["kcal"], food["grams_per_unit"]) == ("Alfajor de maicena", 400, 50)
    assert food["favorite"] is False


def test_marks_a_favorite(client):
    [food] = add(client)

    client.put(f"/api/foods/{food['id']}/favorite", json={"favorite": True})

    assert client.get("/api/foods").json()[0]["favorite"] is True


def test_corrects_the_values_without_changing_past_days(client):
    saved = client.post("/api/foods", json=LABEL).json()
    [food] = client.get("/api/foods").json()
    entry = {
        "day": "2026-12-24",
        "meal": "snack",
        "grams": 50,
        "name": food["name"],
        "state": "not_applicable",
        "source": "label",
        "source_id": saved["source_id"],
        "query": "alfajor",
    }
    before = client.post("/api/diary/entries", json=entry).json()["total"]

    changed = client.put(
        f"/api/diary/days/2026-12-25/foods/{food['id']}", json={**LABEL, "kcal": 100}
    ).json()

    assert changed["kcal"] == 200
    assert client.get("/api/diary/days/2026-12-24").json()["total"] == before


def test_editing_a_food_from_a_source_gives_her_own_copy(client, llm):
    banana = {
        "name": "banana",
        "search_term": "banana",
        "state": "not_applicable",
        "quantity": 100,
        "unit": "g",
    }
    llm.answers = [
        {"foods": [banana], "meal": "lunch"},
        {"picks": [{"request": 0, "option": 0}]},
    ]
    sent = {"text": "almorcé 100 g de banana", "sent_at": "2026-12-24T13:00:00-03:00"}
    client.post("/api/chat/messages", json=sent).raise_for_status()
    [food] = client.get("/api/foods").json()
    before = client.get("/api/diary/days/2026-12-24").json()["total"]

    changed = client.put(
        f"/api/diary/days/2026-12-25/foods/{food['id']}", json={**LABEL, "name": "banana"}
    ).json()

    assert (changed["name"], changed["source"], changed["kcal"]) == ("Banana", "label", 400)
    assert client.get("/api/diary/days/2026-12-24").json()["total"] == before


def test_two_foods_cannot_share_a_name(client):
    add(client)
    other = next(f for f in add(client, name="Alfajor negro") if f["name"] == "Alfajor negro")

    assert (
        client.put(f"/api/diary/days/2026-12-25/foods/{other['id']}", json=LABEL).status_code == 409
    )


def test_removing_a_food_forgets_it(client):
    [food] = add(client)

    assert client.delete(f"/api/foods/{food['id']}").status_code == 204
    assert client.get("/api/foods").json() == []


def test_brand_products_are_shown_before_saving(client, brands):
    client.get("/api/foods/brands", params={"q": "alfajor"}).raise_for_status()

    assert client.get("/api/foods").json() == []


def test_the_table_keeps_the_grams_she_wrote(client):
    label = {"name": "leche", "per_grams": 190, "kcal": 126, "protein": 6.7, "carbs": 21, "fat": 1}
    client.post("/api/foods", json=label).raise_for_status()
    [food] = client.get("/api/foods").json()
    assert food["label"] == {k: label[k] for k in ("per_grams", "kcal", "protein", "carbs", "fat")}

    changed = client.put(
        f"/api/diary/days/2026-12-25/foods/{food['id']}", json=label | {"per_grams": 200}
    ).json()
    assert changed["label"]["per_grams"] == 200


def test_her_food_is_found_without_the_small_words(client, llm):
    label = {"name": "leche de las nenas", "per_grams": 190, "kcal": 126, "protein": 6.7}
    client.post("/api/foods", json=label | {"carbs": 21, "fat": 1}).raise_for_status()
    one = {"name": "leche nenas", "search_term": "milk", "state": "not_applicable"}
    llm.answers = [{"foods": [one | {"quantity": 1, "unit": "measure"}], "meal": "snack"}]

    message = {"text": "tomé una", "sent_at": "2026-12-24T16:00:00-03:00"}
    [entry] = client.post("/api/chat/messages", json=message).json()[1]["entries"]

    assert (entry["grams"], entry["kcal"]) == (190, pytest.approx(126, abs=0.1))


def test_changing_a_table_updates_that_day_only(client, llm):
    label = {"name": "leche", "per_grams": 100, "kcal": 60, "protein": 3, "carbs": 5, "fat": 3}
    client.post("/api/foods", json=label).raise_for_status()
    [mine] = client.get("/api/foods").json()
    one = {"name": "leche", "search_term": "milk", "state": "not_applicable", "quantity": 200}
    days = ("2026-12-23", "2026-12-24")
    for day in days:
        llm.answers = [{"foods": [one | {"unit": "g"}], "meal": "snack"}]
        message = {"text": "tomé leche", "sent_at": f"{day}T16:00:00-03:00"}
        client.post("/api/chat/messages", json=message).raise_for_status()

    url = f"/api/diary/days/{days[1]}/foods/{mine['id']}"
    client.put(url, json=label | {"kcal": 80}).raise_for_status()

    before, after = (client.get(f"/api/diary/days/{day}").json()["total"]["kcal"] for day in days)
    assert (before, after) == (120, 160)


def test_a_recipe_follows_its_food_but_what_was_logged_does_not(client, llm):
    label = {"name": "leche", "per_grams": 100, "kcal": 60, "protein": 3, "carbs": 5, "fat": 3}
    client.post("/api/foods", json=label).raise_for_status()
    [mine] = client.get("/api/foods").json()
    one = {"name": "leche", "search_term": "milk", "state": "not_applicable", "quantity": 200}
    llm.answers = [{"foods": [one | {"unit": "g"}]}]
    recipe = {"name": "licuado", "ingredients_text": "200 g de leche", "servings": 1}
    client.post("/api/chat/recipes", json=recipe | {"category": ""}).raise_for_status()
    eaten = one | {"name": "licuado", "quantity": 1, "unit": "whole"}
    llm.answers = [{"foods": [eaten], "meal": "snack"}]
    message = {"text": "tomé licuado", "sent_at": "2026-12-24T16:00:00-03:00"}
    client.post("/api/chat/messages", json=message).raise_for_status()

    url = f"/api/diary/days/2026-12-24/foods/{mine['id']}"
    client.put(url, json=label | {"kcal": 80}).raise_for_status()

    [changed] = client.get("/api/recipes").json()
    assert changed["total"]["kcal"] == 160
    assert client.get("/api/diary/days/2026-12-24").json()["total"]["kcal"] == 120
