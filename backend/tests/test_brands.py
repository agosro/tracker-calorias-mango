from decimal import Decimal

from app.integrations.nutrition.base import FoodData
from app.integrations.nutrition.openfoodfacts import to_food
from app.modules.foods.service import names_brand

DAY = "2026-12-24"
ALFAJOR = {
    "code": "779",
    "product_name": "Alfajor",
    "brands": "Havanna, Otra",
    "serving_quantity": "55",
    "nutriments": {
        "energy-kcal_100g": 400,
        "proteins_100g": 6,
        "carbohydrates_100g": 55,
        "fat_100g": 17,
    },
}


def test_reads_a_product():
    food = to_food(ALFAJOR)

    assert (food.description, food.kcal) == ("Alfajor (Havanna)", Decimal(400))
    assert [(p.label, p.grams) for p in food.portions] == [("serving", Decimal(55))]


def test_skips_incomplete_or_impossible_products():
    values = ALFAJOR["nutriments"]
    for wrong in [{}, {**values, "energy-kcal_100g": 4000}, {**values, "fat_100g": 80}]:
        assert to_food({**ALFAJOR, "nutriments": wrong}) is None


def said():
    food = {
        "name": "alfajor",
        "brand": "Havanna",
        "search_term": "alfajor",
        "state": "unspecified",
        "quantity": 100,
        "unit": "g",
    }
    return {"foods": [food], "meal": "merienda"}


def send(client):
    body = {"text": "merendé 100 g de alfajor havanna", "sent_at": f"{DAY}T17:00:00-03:00"}
    return client.post("/api/chat/messages", json=body).json()[1]


def test_the_chat_looks_up_brands_in_open_food_facts(client, llm, nutrition, brands):
    brands.foods["alfajor havanna"] = [to_food(ALFAJOR)]
    llm.answers = [said(), {"picks": [{"request": 0, "option": 0}]}]

    reply = send(client)

    [entry] = reply["entries"]
    assert (entry["kcal"], entry["state"], entry["estimated"]) == (400, "not_applicable", False)
    assert "Open Food Facts" in reply["text"]
    assert nutrition.searches == []


def test_estimates_a_brand_when_the_source_fails(client, llm, brands):
    brands.fails = True
    guess = {"request": 0, "recognized": True, "kcal": 420, "protein": 5, "carbs": 55, "fat": 20}
    llm.answers = [said(), {"estimates": [guess]}]

    [entry] = send(client)["entries"]

    assert (entry["kcal"], entry["estimated"]) == (420, True)


def test_manual_search_shows_brands_and_adds_the_chosen_one(client, llm, brands):
    llm.answers = [{"english": "havanna"}]
    brands.foods["havanna"] = [FoodData.model_validate(to_food(ALFAJOR))]
    [match] = client.get("/api/foods/search", params={"q": "havanna"}).json()
    assert (match["source"], match["name"]) == ("off", "Alfajor (Havanna)")

    body = {
        "day": DAY,
        "meal": "merienda",
        "grams": 55,
        "name": match["name"],
        "state": match["state"],
        "source": "off",
        "source_id": "779",
        "query": "havanna",
    }
    day = client.post("/api/diary/entries", json=body).json()
    assert day["total"]["kcal"] == 220


def test_brands_go_first_only_when_one_is_named():
    assert names_brand("alfajor havanna", "Alfajor (Havanna)")
    assert not names_brand("banana", "Jugo de banana (Tang)")
