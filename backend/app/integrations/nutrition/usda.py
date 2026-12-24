import re
from decimal import Decimal

import httpx2

from app.integrations.nutrition.base import FoodData, NutritionError, NutritionProvider, Portion

URL = "https://api.nal.usda.gov/fdc/v1"
GENERIC_TYPES = ["Foundation", "SR Legacy", "Survey (FNDDS)"]
# Más resultados hacen más lento el pedido del detalle
MAX_RESULTS = 10

# Energía en kcal: medida directa o, si falta, las dos variantes de Atwater. La 268 está en kJ.
KCAL = ("208", "958", "957")
PROTEIN, FAT, CARBS = "203", "204", "205"

# RACC es una porción legal para etiquetas, no el peso de una unidad
NOT_A_UNIT = {"RACC", "Quantity not specified"}


class UsdaProvider(NutritionProvider):
    def __init__(self, api_key: str) -> None:
        self._client = httpx2.Client(base_url=URL, headers={"X-Api-Key": api_key}, timeout=20)

    def search(self, query: str) -> list[FoodData]:
        found = self._post(
            "/foods/search",
            {"query": query, "dataType": GENERIC_TYPES, "pageSize": MAX_RESULTS},
        )
        ids = [food["fdcId"] for food in found["foods"]]
        if not ids:
            return []
        # La búsqueda no trae los pesos por unidad de todos los alimentos; el detalle, sí
        nutrients = [int(number) for number in (*KCAL, PROTEIN, FAT, CARBS)]
        details = self._post("/foods", {"fdcIds": ids, "format": "full", "nutrients": nutrients})
        foods = {food.source_id: food for raw in details if (food := to_food(raw))}
        return [foods[str(id_)] for id_ in ids if str(id_) in foods]

    def _post(self, path: str, body: dict):
        try:
            response = self._client.post(path, json=body)
            response.raise_for_status()
            return response.json()
        except (httpx2.HTTPError, ValueError) as error:
            raise NutritionError(type(error).__name__) from error


def to_food(raw: dict) -> FoodData | None:
    """Convierte un alimento de USDA. Devuelve None si le falta algún valor."""
    amounts = {
        item["nutrient"]["number"]: Decimal(str(item["amount"]))
        for item in raw.get("foodNutrients", [])
        if item.get("amount") is not None
    }
    kcal = next((amounts[number] for number in KCAL if number in amounts), None)
    if kcal is None or not {PROTEIN, FAT, CARBS} <= amounts.keys():
        return None
    # USDA calcula los carbohidratos por diferencia y a veces dan apenas menos que cero
    zero = Decimal(0)
    return FoodData(
        source="usda",
        source_id=str(raw["fdcId"]),
        description=raw["description"],
        kcal=max(kcal, zero),
        protein=max(amounts[PROTEIN], zero),
        carbs=max(amounts[CARBS], zero),
        fat=max(amounts[FAT], zero),
        portions=[p for item in raw.get("foodPortions", []) if (p := to_portion(item))],
    )


def to_portion(raw: dict) -> Portion | None:
    """Lleva cada porción al peso de una sola unidad."""
    grams = Decimal(str(raw.get("gramWeight") or 0))
    description = raw.get("portionDescription")
    if description:
        amount, label = split_amount(description)
    else:
        amount = Decimal(str(raw.get("amount") or 1))
        unit = raw.get("measureUnit", {}).get("name", "undetermined")
        names = ["" if unit == "undetermined" else unit, raw.get("modifier") or ""]
        label = " ".join(name for name in names if name)
    if grams <= 0 or not label or label in NOT_A_UNIT:
        return None
    return Portion(label=label, grams=grams / amount)


def split_amount(description: str) -> tuple[Decimal, str]:
    """Separa "10 chips" en 10 y "chips", y "1/2 cup" en 0,5 y "cup"."""
    match = re.match(r"(\d+(?:\.\d+)?)(?:/(\d+))?\s+(.+)", description)
    if not match or Decimal(match[1]) == 0:
        return Decimal(1), description
    return Decimal(match[1]) / Decimal(match[2] or 1), match[3]
