from datetime import UTC, datetime, timedelta

import pytest

from app.integrations.llm.base import LLMError

DAY = "2026-12-24"


def spoken(name, grams):
    return {
        "name": name,
        "search_term": name,
        "state": "not_applicable",
        "quantity": grams,
        "unit": "g",
    }


def say(client, text):
    body = {"text": text, "sent_at": f"{DAY}T17:00:00-03:00"}
    return client.post("/api/chat/messages", json=body).json()[1]


@pytest.fixture
def eat(client, llm):
    def _eat(*names):
        llm.answers = [
            {"foods": [spoken(name, 100) for name in names], "meal": "lunch"},
            {"picks": [{"request": n, "option": 0} for n in range(len(names))]},
        ]
        return say(client, "almorcé " + " y ".join(names))

    return _eat


def day(client):
    return client.get(f"/api/diary/days/{DAY}").json()


def test_corrects_the_grams_of_what_it_just_saved(client, llm, eat):
    before = eat("banana")["entries"][0]
    llm.answers = [{"foods": [], "correction": {"grams": 120}}]

    reply = say(client, "al final eran 120")

    [entry] = reply["entries"]
    assert (entry["grams"], entry["kcal"]) == (120, pytest.approx(before["kcal"] * 1.2))
    assert day(client)["total"]["kcal"] == entry["kcal"]


def test_moves_it_to_another_meal(client, llm, eat):
    eat("banana")
    llm.answers = [{"foods": [], "correction": {"meal": "dinner"}}]

    assert say(client, "no, era en la cena")["meal"] == "dinner"


def test_repeating_the_same_meal_is_not_a_move(client, llm, eat):
    eat("banana")
    llm.answers = [{"foods": [], "correction": {"grams": 120, "meal": "lunch"}}]

    assert say(client, "al final eran 120")["text"] == "Listo, lo corregí."


def test_asks_which_one_when_there_are_several(client, llm, eat):
    eat("banana", "banana")
    llm.answers = [{"foods": [], "correction": {"grams": 120}}]

    assert "¿Cuál corrijo" in say(client, "eran 120")["text"]
    assert {e["grams"] for m in day(client)["meals"] for e in m["entries"]} == {100}


def test_the_chat_starts_empty_each_day(client, eat):
    eat("banana")

    def history(since):
        return client.get("/api/chat/messages", params={"since": since.isoformat()}).json()

    now = datetime.now(UTC)
    assert len(history(now - timedelta(hours=1))) == 2
    assert history(now + timedelta(hours=1)) == []


def test_she_can_replace_what_it_detected_with_her_label(client, llm, eat):
    reply = eat("banana")
    [entry] = reply["entries"]
    label = {"name": "banana", "per_grams": 100, "kcal": 200, "protein": 1, "carbs": 40, "fat": 2}
    url = f"/api/chat/messages/{reply['id']}/entries/{entry['id']}/label"

    changed = client.put(url, json=label).json()

    [fixed] = changed["entries"]
    assert (fixed["grams"], fixed["kcal"]) == (100, 200)
    [mine] = client.get("/api/foods").json()
    assert (mine["source"], mine["kcal"]) == ("label", 200)
    less = client.put(url, json={**label, "eaten_grams": 90}).json()["entries"][0]
    assert (less["grams"], less["kcal"]) == (90, 180)
    wrong = client.put(url, json={**label, "per_grams": 10})
    assert "más que la cantidad" in wrong.json()["message"]
    llm.answers = [{"foods": [spoken("banana", 50)], "meal": "lunch"}]
    assert say(client, "almorcé 50 g de banana")["entries"][0]["kcal"] == 100


def test_changing_only_the_amount_leaves_the_food_as_it_was(client, eat):
    reply = eat("banana")
    [entry] = reply["entries"]
    shown = {key: entry[key] for key in ("name", "kcal", "protein", "carbs", "fat")}
    url = f"/api/chat/messages/{reply['id']}/entries/{entry['id']}/label"
    before = client.get("/api/foods").json()

    body = {**shown, "per_grams": entry["grams"], "eaten_grams": 190}
    [changed] = client.put(url, json=body).json()["entries"]

    assert (changed["grams"], changed["kcal"]) == (190, pytest.approx(entry["kcal"] * 1.9))
    assert client.get("/api/foods").json() == before


def test_half_means_half_of_what_was_saved(client, llm, eat):
    eat("banana")
    llm.answers = [{"foods": [], "correction": {"times": 0.5}}]

    assert say(client, "me tomé la mitad")["entries"][0]["grams"] == 50


def test_one_of_her_food_weighs_what_she_loaded(client, llm, eat):
    reply = eat("banana")
    [entry] = reply["entries"]
    url = f"/api/chat/messages/{reply['id']}/entries/{entry['id']}/label"
    label = {"name": "leche", "per_grams": 100, "kcal": 60, "protein": 3, "carbs": 5, "fat": 3}
    client.put(url, json=label | {"eaten_grams": 190}).raise_for_status()
    one = spoken("leche", 1) | {"unit": "measure", "measure": "unit"}
    llm.answers = [{"foods": [one], "meal": "lunch"}]

    assert say(client, "tomé una leche")["entries"][0]["grams"] == 190


def test_a_failure_from_outside_can_be_retried(client, llm):
    llm.answers = [LLMError(), LLMError()]

    assert say(client, "comí arroz")["can_retry"]


def test_says_when_the_ai_limit_was_reached(client, llm):
    llm.answers = [LLMError(status=429), LLMError(status=503)]

    reply = say(client, "comí arroz")

    assert "límite gratuito" in reply["text"]
    assert reply["can_retry"]
