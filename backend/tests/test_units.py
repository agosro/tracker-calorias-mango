from decimal import Decimal

import pytest

from app.integrations.nutrition.base import FoodData, Portion
from app.modules.foods import service as foods


def food(description, *portions, source="usda"):
    zero = Decimal(0)
    return FoodData(
        source=source,
        source_id="1",
        description=description,
        kcal=zero,
        protein=zero,
        carbs=zero,
        fat=zero,
        portions=[Portion(label=label, grams=Decimal(grams)) for label, grams in portions],
    )


@pytest.mark.parametrize(
    ("description", "portions", "expected"),
    [
        ("Banana, raw", [("cup, mashed", 225), ("banana", 126), ("slice", 6)], ("unidad", 126)),
        ("Bananas, raw", [("extra large", 152), ('medium (7")', 118)], ("unidad", 118)),
        ("Egg, whole, raw", [("egg", 50), ("cup", 245)], ("unidad", 50)),
        ("Eggs, Grade A, egg whole", [("egg whole without shell", 50)], ("unidad", 50)),
        ("Bread, white", [("slice, snack-size", 10), ("medium or regular slice", 28)],
         ("rebanada", 10)),
        ("Rice, cooked", [("cup, cooked", 158)], None),
        ("Galletitas (Marca)", [("serving", 30)], ("porción", 30)),
    ],
)  # fmt: skip
def test_which_portion_can_be_counted(description, portions, expected):
    unit = foods.item_unit(food(description, *portions))

    assert (unit and (unit.name, unit.grams)) == expected


def test_adding_by_units(client, session):
    label = {"name": "Alfajor", "per_grams": 50, "kcal": 200, "protein": 2, "carbs": 30, "fat": 8,
             "grams_per_unit": 50}  # fmt: skip
    match = client.post("/api/foods", json=label).json()
    assert match["unit"] == {"name": "unidad", "grams": 50}
    entry = {
        "day": "2026-12-24",
        "meal": "snack",
        "units": 2,
        **{key: match[key] for key in ("source", "source_id", "name", "state", "query")},
    }

    day = client.post("/api/diary/entries", json=entry).json()

    [saved] = [e for meal in day["meals"] for e in meal["entries"]]
    assert (saved["grams"], saved["kcal"], saved["amount_text"]) == (100, 400, "2 unidades")
    assert client.post("/api/diary/entries", json=entry | {"grams": 10}).status_code == 422
