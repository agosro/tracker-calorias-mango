from decimal import Decimal

from app.integrations.nutrition.usda import to_food, to_portion


def usda(nutrients: dict[str, float], portions: list[dict] | None = None) -> dict:
    return {
        "fdcId": 1,
        "description": "Rice",
        "foodNutrients": [
            {"nutrient": {"number": n}, "amount": amount} for n, amount in nutrients.items()
        ],
        "foodPortions": portions or [],
    }


def test_energy_is_read_in_kcal_only():
    # 268 es la energía en kJ
    food = to_food(usda({"268": 1510, "957": 359, "958": 370, "203": 7, "204": 1, "205": 80}))
    assert food.kcal == 370


def test_food_without_energy_or_macros_is_discarded():
    assert to_food(usda({"268": 1510, "203": 7, "204": 1, "205": 80})) is None
    assert to_food(usda({"208": 360, "203": 7, "204": 1})) is None


def test_negative_carbs_become_zero():
    assert to_food(usda({"208": 127, "203": 21, "204": 5, "205": -0.428})).carbs == 0


def test_portions_are_reduced_to_one_unit():
    half_cup = to_portion({"portionDescription": "1/2 cup", "gramWeight": 60})
    chips = to_portion({"portionDescription": "10 chips", "gramWeight": 18})
    medium = to_portion(
        {
            "amount": 1,
            "modifier": "medium",
            "gramWeight": 44,
            "measureUnit": {"name": "undetermined"},
        }
    )
    assert (half_cup.label, half_cup.grams) == ("cup", 120)
    assert (chips.label, chips.grams) == ("chips", Decimal("1.8"))
    assert (medium.label, medium.grams) == ("medium", 44)


def test_label_portions_are_not_units():
    assert to_portion({"amount": 1, "gramWeight": 45, "measureUnit": {"name": "RACC"}}) is None
    assert to_portion({"portionDescription": "Quantity not specified", "gramWeight": 50}) is None
