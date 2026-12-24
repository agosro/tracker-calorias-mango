import httpx2

from app.integrations.nutrition.openfoodfacts import OpenFoodFactsProvider

PRODUCT = {
    "code": "1",
    "product_name": "Gelatina sabor frambuesa",
    "brands": "Royal",
    "nutriments": {
        "energy-kcal_100g": 375,
        "proteins_100g": 12.5,
        "carbohydrates_100g": 75,
        "fat_100g": 0,
    },
}


def test_looks_in_the_whole_catalog_when_argentina_has_nothing():
    def answer(request: httpx2.Request) -> httpx2.Response:
        found = [PRODUCT] if request.url.host.startswith("world") else []
        return httpx2.Response(200, json={"products": found})

    provider = OpenFoodFactsProvider()
    provider._client = httpx2.Client(transport=httpx2.MockTransport(answer))

    [food] = provider.search("gelatina de frambuesa royal")

    assert food.description == "Gelatina sabor frambuesa (Royal)"
