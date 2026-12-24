from decimal import Decimal

import pytest

from app.modules.chat.interpretation import SpokenFood, Unit
from app.modules.chat.service import grams_of
from app.modules.foods.service import ItemUnit, Portion

PORTIONS = [
    Portion(label="cup, pureed", grams=Decimal(232)),
    Portion(label='medium (1-1/4" dia)', grams=Decimal(12)),
    Portion(label="pie, any size", grams=Decimal(1600)),
]


def counted(quantity, measure):
    return SpokenFood(
        name="frutilla",
        search_term="strawberries",
        state="not_applicable",
        quantity=quantity,
        unit=Unit.MEASURE,
        measure=measure,
    )


@pytest.mark.parametrize(
    ("measure", "picked", "grams"),
    [("unit", 0, 84), ("unit", 2, 84), ("unit", 1, 84), ("cup", 0, 1624)],
)
def test_counting_pieces_never_uses_a_whole_cup_or_pie(measure, picked, grams):
    unit = ItemUnit(name="unidad", grams=12)

    assert grams_of(counted(7, measure), PORTIONS, picked, unit) == grams


def test_a_sachet_weighs_what_the_package_says():
    package = [Portion(label="package", grams=Decimal(25))]

    assert grams_of(counted(2, "packet"), package, 0) == 50
