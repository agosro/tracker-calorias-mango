"""Productos de marca. Los datos los carga la comunidad y a veces vienen incompletos."""

import time
from decimal import Decimal, InvalidOperation

import httpx2

from app.integrations.nutrition.base import FoodData, NutritionError, NutritionProvider, Portion

# Primero los productos de Argentina; si ahí no está, el catálogo completo
URLS = tuple(f"https://{site}.openfoodfacts.org/cgi/search.pl" for site in ("ar", "world"))
MAX_RESULTS = 10
# Responde 503 o una página de error seguido, sobre todo con búsquedas largas
ATTEMPTS = 3
FILLER = {"de", "del", "la", "las", "el", "los", "con"}
FIELDS = "code,product_name,brands,nutriments,serving_quantity,product_quantity"
NUTRIMENTS = {
    "kcal": "energy-kcal_100g",
    "protein": "proteins_100g",
    "carbs": "carbohydrates_100g",
    "fat": "fat_100g",
}


class OpenFoodFactsProvider(NutritionProvider):
    def __init__(self) -> None:
        # Piden identificar la aplicación
        headers = {"User-Agent": "TrackerCalorias/1.0"}
        self._client = httpx2.Client(headers=headers, timeout=10)

    def search(self, query: str) -> list[FoodData]:
        params = {
            "search_terms": " ".join(w for w in query.split() if w.lower() not in FILLER),
            "search_simple": 1,
            "action": "process",
            "json": 1,
            "page_size": MAX_RESULTS,
            "fields": FIELDS,
        }
        failure = None
        for url in URLS:
            try:
                products = self._get(url, params)
            except (httpx2.HTTPError, ValueError, KeyError) as error:
                failure = error
                continue
            if found := [food for raw in products if (food := to_food(raw))]:
                return found
        if failure:
            raise NutritionError(type(failure).__name__) from failure
        return []

    def _get(self, url: str, params: dict) -> list[dict]:
        for attempt in range(1, ATTEMPTS):
            try:
                return read(self._client.get(url, params=params))
            except (httpx2.HTTPStatusError, ValueError):
                time.sleep(attempt)
        return read(self._client.get(url, params=params))


def read(response: httpx2.Response) -> list[dict]:
    response.raise_for_status()
    return response.json()["products"]


def to_food(raw: dict) -> FoodData | None:
    """Convierte un producto. Devuelve None si le falta algo o los valores no pueden ser."""
    name = (raw.get("product_name") or "").strip()
    nutriments = raw.get("nutriments") or {}
    try:
        values = {key: number(nutriments[field]) for key, field in NUTRIMENTS.items()}
        serving = number(raw.get("serving_quantity") or 0)
        package = number(raw.get("product_quantity") or 0)
    except (KeyError, InvalidOperation):
        return None
    macros = values["protein"] + values["carbs"] + values["fat"]
    if not name or not raw.get("code") or min(values.values()) < 0:
        return None
    if values["kcal"] > 900 or macros > 101:
        return None
    brand = (raw.get("brands") or "").split(",")[0].strip()
    weights = {"serving": serving, "package": package}
    portions = [Portion(label=k, grams=g) for k, g in weights.items() if 0 < g <= 5000]
    return FoodData(
        source="off",
        source_id=str(raw["code"]),
        description=f"{name} ({brand})" if brand else name,
        portions=portions,
        **values,
    )


def number(value) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))
