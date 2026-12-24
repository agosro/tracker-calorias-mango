import json

import pytest
from sqlalchemy import func, select

from app.integrations.llm.base import LLMError
from app.integrations.nutrition.base import FoodData, Portion
from app.modules.diary.models import DiaryEntry, Meal

LUNCH_TIME = "2026-12-24T13:00:00-03:00"


def spoken(name, term, quantity=None, unit=None, state="unspecified", **extra):
    return {
        "name": name,
        "search_term": term,
        "state": state,
        "quantity": quantity,
        "unit": unit,
        **extra,
    }


def said(*foods, meal=None, **extra):
    return {"foods": list(foods), "meal": meal, **extra}


def picks(*options):
    """Cada opción es el número de alimento, o un par con el número de porción."""
    pairs = [o if isinstance(o, tuple) else (o, None) for o in options]
    return {"picks": [{"request": n, "option": o, "portion": p} for n, (o, p) in enumerate(pairs)]}


# La IA tampoco lo conoce, así que no hay estimación
UNRECOGNIZED = {"estimates": [{"request": 0, "recognized": False}]}
CHICKEN = spoken("pechuga de pollo", "chicken", 150, "g")
RICE = spoken("arroz", "rice", 100, "g")
BANANA = spoken(
    "banana", "banana", 1, "measure", "not_applicable", measure="banana", amount_text="1 unidad"
)


@pytest.fixture
def send(client):
    def _send(text, sent_at=LUNCH_TIME):
        response = client.post("/api/chat/messages", json={"text": text, "sent_at": sent_at})
        assert response.status_code == 200, response.text
        return response.json()[1]

    return _send


@pytest.fixture
def saved(session):
    return lambda: session.scalar(select(func.count()).select_from(DiaryEntry))


def test_calculates_each_food_and_the_total(send, llm, session):
    llm.answers = [said(CHICKEN, RICE, meal="lunch"), picks(0, 0)]

    reply = send("en el almuerzo comí 150 g de pechuga con 100 g de arroz")

    chicken, rice = reply["entries"]
    # Valores esperados calculados a mano desde los datos cada 100 g
    assert (chicken["kcal"], chicken["protein"], chicken["fat"]) == (180, 33.75, 3.93)
    assert (rice["kcal"], rice["carbs"]) == (365, 80)
    assert reply["total"] == {
        "kcal": 545,
        "protein": pytest.approx(40.88),
        "carbs": 80,
        "fat": pytest.approx(4.59),
    }
    assert reply["meal"] == "lunch"
    assert reply["day"] == "2026-12-24"
    assert {e.meal.kind for e in session.scalars(select(DiaryEntry))} == {"lunch"}


def test_messages_survive_a_reload(client, send, llm):
    llm.answers = [said(RICE, meal="lunch"), picks(0)]
    reply = send("almorcé 100 g de arroz")

    history = client.get("/api/chat/messages", params={"since": "2000-01-01T00:00:00-03:00"}).json()

    assert [m["role"] for m in history] == ["user", "assistant"]
    assert history[1] == reply


def test_uses_raw_by_default_and_says_so(send, llm):
    llm.answers = [said(RICE, meal="lunch"), picks(0)]
    reply = send("almorcé 100 g de arroz")
    assert reply["entries"][0]["state"] == "raw"
    assert "crudo para arroz" in reply["text"]


def test_does_not_mention_raw_when_it_was_said(send, llm):
    llm.answers = [
        said({**RICE, "state": "cooked", "state_quote": "cocido"}, meal="lunch"),
        picks(0),
    ]
    reply = send("almorcé 100 g de arroz cocido")
    assert reply["entries"][0]["kcal"] == 130
    assert "crudo" not in reply["text"]


@pytest.mark.parametrize(
    ("answer", "meal"),
    [
        ("sí", "lunch"),
        ("no, es un snack", "snack"),
        ("Merienda", "merienda"),
        ("la cena", "dinner"),
    ],
)
def test_asks_the_meal_before_saving(send, llm, saved, answer, meal):
    llm.answers = [said(BANANA), picks((0, 0))]
    question = send("comí una banana")
    assert (question["question"], question["suggested_meal"]) == ("meal", "lunch")
    assert saved() == 0

    llm.answers = [picks((0, 0))]
    reply = send(answer)

    assert reply["meal"] == meal
    assert reply["entries"][0]["grams"] == 118
    assert saved() == 1


def test_rejecting_the_meal_asks_which_one(send, llm, saved):
    llm.answers = [said(BANANA), picks((0, 0))]
    send("comí una banana")

    question = send("no")
    assert (question["question"], question["suggested_meal"]) == ("meal", None)
    assert saved() == 0

    llm.answers = [picks((0, 0))]
    assert send("snack")["meal"] == "snack"


@pytest.mark.parametrize(
    ("hour", "meal"),
    [("10:59", "breakfast"), ("11:00", "lunch"), ("16:00", "merienda"), ("20:00", "dinner")],
)
def test_suggests_the_meal_by_local_time(send, llm, hour, meal):
    llm.answers = [said(RICE), picks(0)]
    reply = send("comí 100 g de arroz", f"2026-12-24T{hour}:00-03:00")
    assert reply["suggested_meal"] == meal


def test_the_day_is_the_local_one(send, llm, session):
    llm.answers = [said(RICE, meal="dinner"), picks(0)]
    # En UTC ya es 25
    send("cené 100 g de arroz", "2026-12-24T22:30:00-03:00")
    assert str(session.scalar(select(Meal.day))) == "2026-12-24"


@pytest.mark.parametrize("quote", [None, "a la plancha"])
def test_ignores_a_cooking_the_person_did_not_say(send, llm, quote):
    grilled = {"state": "cooked", "state_quote": quote, "cooking_method": "grilled"}
    llm.answers = [said({**RICE, **grilled}, meal="lunch"), picks(0)]
    assert send("almorcé 100 g de arroz")["entries"][0]["state"] == "raw"


def test_keeps_the_cooked_state_after_a_question(send, llm):
    cooked = {"state": "cooked", "state_quote": "cocido"}
    llm.answers = [said({**RICE, **cooked}), picks(0)]
    send("comí 100 g de arroz cocido")

    llm.answers = [said({**RICE, **cooked, "quantity": 200}, meal="lunch"), picks(0)]
    [entry] = send("en realidad fueron 200 g y fue el almuerzo")["entries"]

    assert (entry["state"], entry["kcal"]) == ("cooked", 260)


def test_units_use_the_average_weight(send, llm):
    eggs = spoken("huevo", "egg", 2, "measure", measure="egg", amount_text="2 unidades")
    llm.answers = [said(eggs, meal="dinner"), picks((0, 0))]

    [entry] = send("cené dos huevos")["entries"]

    assert (entry["grams"], entry["amount_text"]) == (100, "2 unidades")
    assert entry["kcal"] == 143


def test_milliliters_use_the_density(send, llm):
    milk = spoken("leche", "milk", 200, "ml", "not_applicable")
    llm.answers = [said(milk, meal="breakfast"), picks(0)]
    [entry] = send("desayuné 200 ml de leche")["entries"]
    assert entry["grams"] == pytest.approx(206.26, abs=0.01)


def test_asks_the_amount_and_completes_the_same_meal(send, llm, saved):
    cheese = spoken("queso", "cheese", state="not_applicable")
    llm.answers = [said(RICE, cheese, meal="dinner")]
    question = send("cené 100 g de arroz con queso")
    assert (question["question"], question["missing_amounts"]) == ("amount", 1)
    assert "queso" in question["text"]
    assert "arroz" not in question["text"]
    assert saved() == 0

    llm.answers = [picks(0, 0)]
    reply = send("30 g")

    assert [(e["name"], e["grams"]) for e in reply["entries"]] == [("Arroz", 100), ("Queso", 30)]
    assert reply["meal"] == "dinner"


@pytest.mark.parametrize("portion", [None, 9])
def test_asks_when_there_is_no_average_weight(send, llm, saved, portion):
    slices = spoken("queso", "cheese", 2, "measure", "not_applicable", measure="slice")
    unknown = {"estimates": [{"request": 0, "recognized": False}]}
    llm.answers = [said(slices, meal="dinner"), picks((0, portion)), unknown]
    assert send("cené dos fetas de queso")["question"] == "amount"
    assert saved() == 0


def test_a_packet_without_a_known_weight_uses_the_typical_one(send, llm):
    packet = spoken("queso", "cheese", 1, "measure", "not_applicable", measure="sobre")
    typical = {"estimates": [{"request": 0, "recognized": True, "grams_per_unit": 25}]}
    llm.answers = [said(packet, meal="dinner"), picks((0, None)), typical]

    [entry] = send("cené un sobre de queso")["entries"]

    assert entry["grams"] == 25
    assert "≈25 g" in entry["amount_text"]


def test_zero_is_not_an_amount(send, llm, saved):
    llm.answers = [said({**RICE, "quantity": 0}, meal="lunch")]
    assert send("almorcé 0 g de arroz")["question"] == "amount"
    assert saved() == 0


def test_a_new_meal_replaces_the_pending_one(send, llm):
    llm.answers = [said(BANANA), picks((0, 0))]
    send("comí una banana")

    llm.answers = [said(RICE, meal="lunch"), picks(0)]
    reply = send("almorcé 100 g de arroz")

    assert [e["name"] for e in reply["entries"]] == ["Arroz"]
    assert "pending" in json.loads(llm.calls[-2])


def test_unknown_food_saves_nothing(send, llm, saved):
    ghost = spoken("flurbo", "flurbo", 100, "g")
    llm.answers = [said(RICE, ghost, meal="lunch"), picks(0), UNRECOGNIZED]
    reply = send("almorcé 100 g de arroz y 100 g de flurbo")
    assert "flurbo" in reply["text"]
    assert "arroz" not in reply["text"]
    assert saved() == 0


@pytest.mark.parametrize("option", [None, 7, -1])
def test_the_ai_can_only_choose_from_the_results(send, llm, saved, option):
    llm.answers = [said(RICE, meal="lunch"), picks(option), UNRECOGNIZED]
    assert "No encontré" in send("almorcé 100 g de arroz")["text"]
    assert saved() == 0


def test_ai_is_retried_once(send, llm, saved):
    llm.answers = [LLMError(), said(RICE, meal="lunch"), picks(0)]
    assert send("almorcé 100 g de arroz")["entries"]
    assert saved() == 1


def test_two_ai_failures_save_nothing(send, llm, saved):
    # Una falla de conexión y una respuesta que no cumple el formato
    llm.answers = [LLMError(), {"foods": "cualquier cosa"}]
    assert "No guardé nada" in send("almorcé 100 g de arroz")["text"]
    assert len(llm.calls) == 2
    assert saved() == 0


def test_a_failure_keeps_the_pending_meal(send, llm, saved):
    llm.answers = [said(BANANA), picks((0, 0))]
    send("comí una banana")

    llm.answers = [LLMError(), LLMError()]
    failed = send("snack")
    assert "No guardé nada" in failed["text"]
    assert failed["question"] == "meal"
    assert saved() == 0

    llm.answers = [picks((0, 0))]
    assert send("snack")["meal"] == "snack"


def test_nutrition_failure_saves_nothing(send, llm, nutrition, saved):
    nutrition.fails = True
    llm.answers = [said(RICE, meal="lunch")]
    assert "No guardé nada" in send("almorcé 100 g de arroz")["text"]
    assert saved() == 0


def test_all_or_nothing(client, llm, session, saved):
    llm.answers = [said(CHICKEN, RICE, meal="lunch"), picks(0, 0)]
    # La base rechaza el segundo registro
    session.connection().exec_driver_sql(
        "CREATE TRIGGER fail BEFORE INSERT ON diary_entries WHEN NEW.name = 'arroz' "
        "BEGIN SELECT RAISE(ABORT, 'falla'); END"
    )
    session.commit()

    response = client.post(
        "/api/chat/messages", json={"text": "almorcé pollo y arroz", "sent_at": LUNCH_TIME}
    )

    assert response.status_code == 500
    assert response.json()["code"] == "unexpected"
    assert saved() == 0
    assert (
        client.get("/api/chat/messages", params={"since": "2000-01-01T00:00:00-03:00"}).json() == []
    )


@pytest.mark.parametrize("flag", ["another_day", "several_meals"])
def test_does_not_save_what_it_cannot_place(send, llm, saved, flag):
    llm.answers = [said(RICE, meal="dinner", **{flag: True})]
    assert "No guardé nada" in send("anoche cené 100 g de arroz")["text"]
    assert saved() == 0


def test_same_name_reuses_the_same_food(send, llm, nutrition):
    llm.answers = [
        said(RICE, meal="lunch"),
        picks(0),
        said({**RICE, "name": "Arróz"}, meal="dinner"),
    ]
    send("almorcé 100 g de arroz")
    send("cené 100 g de arroz")
    assert nutrition.searches == ["rice raw dry"]


def test_changing_the_state_recalculates(client, send, llm):
    llm.answers = [said(CHICKEN, RICE, meal="lunch"), picks(0, 0)]
    message = send("almorcé 150 g de pechuga con 100 g de arroz")
    rice = message["entries"][1]
    url = f"/api/chat/messages/{message['id']}/entries/{rice['id']}"

    llm.answers = [picks(0)]
    cooked = client.patch(url, json={"state": "cooked"}).json()
    assert (cooked["entries"][1]["state"], cooked["entries"][1]["kcal"]) == ("cooked", 130)
    assert cooked["total"]["kcal"] == 310

    # La vuelta a crudo sale de la memoria, sin la IA
    raw = client.patch(url, json={"state": "raw"}).json()
    assert raw["total"]["kcal"] == 545


def test_failed_state_change_keeps_the_values(client, send, llm):
    llm.answers = [said(RICE, meal="lunch"), picks(0)]
    message = send("almorcé 100 g de arroz")
    url = f"/api/chat/messages/{message['id']}/entries/{message['entries'][0]['id']}"

    llm.answers = [LLMError(), LLMError()]
    response = client.patch(url, json={"state": "cooked"})

    assert response.status_code == 503
    assert set(response.json()) == {"code", "message"}
    assert (
        client.get("/api/chat/messages", params={"since": "2000-01-01T00:00:00-03:00"}).json()[1][
            "entries"
        ][0]["kcal"]
        == 365
    )


def test_invalid_input_uses_the_error_format(client):
    response = client.post("/api/chat/messages", json={"text": "", "sent_at": LUNCH_TIME})
    assert response.status_code == 422
    assert set(response.json()) == {"code", "message"}


@pytest.mark.parametrize(
    ("text", "reply"),
    [
        ("Hola", "¡Hola!"),
        ("holaa Mango, ¿cómo estás?", "¡Hola!"),
        ("Buen día", "¡Buen día!"),
        ("buenos días!", "¡Buen día!"),
        ("Buenas tardes", "¡Buenas tardes!"),
        ("hola, buenas noches", "¡Buenas noches!"),
    ],
)
def test_answers_a_greeting_without_searching(send, llm, nutrition, saved, text, reply):
    answer = send(text)

    assert answer["text"].startswith(reply)
    assert answer["greeting"] is True
    assert (llm.calls, nutrition.searches, saved()) == ([], [], 0)


@pytest.mark.parametrize("text", ["hola, almorcé 100 g de arroz", "mango"])
def test_a_message_with_food_is_not_a_greeting(send, llm, text):
    llm.answers = [said(RICE, meal="lunch"), picks(0)]
    answer = send(text)
    assert answer["greeting"] is False
    assert answer["entries"]


def test_a_greeting_keeps_the_pending_question(send, llm, saved):
    llm.answers = [said(BANANA), picks((0, 0))]
    send("comí una banana")

    greeting = send("hola")
    assert "¿Lo anoto en el almuerzo?" in greeting["text"]
    assert greeting["question"] == "meal"
    assert saved() == 0

    llm.answers = [picks((0, 0))]
    assert send("sí")["meal"] == "lunch"


MILANESA = spoken("milanesa", "beef steak breaded", 1, "measure", "not_applicable", measure="unit")


def estimate(**values):
    base = {"request": 0, "recognized": True, "kcal": 250, "protein": 20, "carbs": 12, "fat": 14}
    return {"estimates": [{**base, "grams_per_unit": 150, **values}]}


def test_estimates_what_no_database_has_and_says_so(send, llm):
    llm.answers = [said(MILANESA, meal="lunch"), estimate()]

    reply = send("almorcé una milanesa")

    [entry] = reply["entries"]
    # 150 g a 250 kcal cada 100 g
    assert (entry["grams"], entry["kcal"], entry["estimated"]) == (150, 375, True)
    assert "estimación" in reply["text"]
    assert reply["question"] == "save"


def test_a_saved_estimate_is_reused(send, llm):
    llm.answers = [said(MILANESA, meal="lunch"), estimate()]
    send("almorcé una milanesa")
    assert "tus alimentos" in send("sí, guardalo")["text"]

    llm.answers = [said(MILANESA, meal="dinner")]
    reply = send("cené una milanesa")

    assert reply["entries"][0]["kcal"] == 375
    assert reply["entries"][0]["estimated"] is True
    assert reply["question"] is None


def test_an_estimate_is_not_kept_unless_asked(send, llm):
    llm.answers = [said(MILANESA, meal="lunch"), estimate()]
    send("almorcé una milanesa")
    send("no")

    llm.answers = [said(MILANESA, meal="dinner"), estimate()]
    assert send("cené una milanesa")["question"] == "save"


def test_another_message_skips_the_save_question(send, llm):
    llm.answers = [said(MILANESA, meal="lunch"), estimate()]
    send("almorcé una milanesa")

    llm.answers = [said(RICE, meal="dinner"), picks(0)]
    assert send("cené 100 g de arroz")["entries"]


def product(name, kcal, **portions):
    values = {"protein": 8, "carbs": 70, "fat": 6}
    return FoodData(
        source="off",
        source_id=name,
        description=name,
        kcal=kcal,
        portions=[Portion(label=k, grams=g) for k, g in portions.items()],
        **values,
    )


def test_looks_up_an_unrecognized_brand_before_estimating(send, llm, brands):
    brands.foods["salmas"] = [product("Salmas", 378, serving=18)]
    salmas = spoken("paquete de salmas 40 g", "crackers", 40, "g", "not_applicable")
    llm.answers = [said(salmas, meal="merienda"), picks(0)]

    [entry] = send("merendé un paquete de salmas de 40 g")["entries"]

    assert (entry["name"].lower(), entry["kcal"], entry["estimated"]) == ("salmas", 151.2, False)


def test_a_spoon_is_not_a_whole_unit(send, llm):
    dulce = spoken("dulce de leche", "dulce de leche", 1, "g", "not_applicable")
    llm.answers = [said(dulce, meal="lunch"), estimate(grams_per_unit=None)]
    send("comí 1 g de dulce de leche")
    send("sí")
    spoonful = {**dulce, "unit": "measure", "quantity": 0.5, "measure": "tablespoon"}
    llm.answers = [said(spoonful, meal="dinner"), estimate(grams_per_unit=20)]

    [entry] = send("cené media cucharada de dulce de leche")["entries"]

    assert entry["grams"] == 10
