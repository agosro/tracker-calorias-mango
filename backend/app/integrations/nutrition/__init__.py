from functools import lru_cache

from app.core.config import get_settings
from app.integrations.nutrition.base import NutritionProvider
from app.integrations.nutrition.openfoodfacts import OpenFoodFactsProvider
from app.integrations.nutrition.usda import UsdaProvider


@lru_cache
def get_nutrition() -> NutritionProvider:
    return UsdaProvider(get_settings().usda_api_key)


@lru_cache
def get_brands() -> NutritionProvider:
    """Productos de marca (AD-12)."""
    return OpenFoodFactsProvider()
