import re
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from uuid import UUID, uuid4

from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.text import normalize
from app.integrations.llm.base import LLMProvider
from app.integrations.nutrition.base import FoodData, NutritionError, NutritionProvider, Portion
from app.modules.foods import translation
from app.modules.foods.models import Food, FoodChoice
from app.modules.foods.repository import FoodRepository
from app.modules.foods.schemas import (
    DisplayName,
    FoodMatch,
    FoodState,
    ItemUnit,
    LabelFood,
    LabelValues,
    MyFood,
    Nutrition,
    NutritionOut,
)

__all__ = [
    "BRAND",
    "DisplayName",
    "ESTIMATE",
    "LABEL",
    "NUTRIENTS",
    "RECIPE",
    "FoodService",
    "FoodState",
    "ItemUnit",
    "LabelFood",
    "Nutrition",
    "NutritionOut",
    "Portion",
    "item_unit",
]

ESTIMATE = "estimate"
# Producto de marca, de Open Food Facts
BRAND = "off"
# Una receta suya, para anotarla como cualquier alimento
RECIPE = "recipe"
# Cargado por ella desde el envase
LABEL = "label"

NUTRIENTS = ("kcal", "protein", "carbs", "fat")
PARALLEL_SEARCHES = 5
# Lo que cargó o se estimó es solo suyo; lo de una fuente se copia antes de cambiarlo
OWN = (ESTIMATE, LABEL)
SAVED_MATCHES = 5
BRAND_MATCHES = 5
SEARCH_FAILED = "No pude consultar los datos nutricionales. Probá de nuevo."

# Mililitros de las medidas de volumen que publica USDA
VOLUMES = {"cup": Decimal("236.59"), "fl oz": Decimal("29.57"), "tablespoon": Decimal("14.79")}


# Los envases tampoco cuentan: "paquete de salmas" es el mismo alimento que "salmas"
FILLER_WORDS = {"de", "del", "la", "las", "el", "los", "con", "paquete", "sobre", "pote", "lata"}


class FoodService:
    def __init__(
        self,
        session: Session,
        nutrition: NutritionProvider,
        brands: NutritionProvider,
        user_id: UUID,
    ) -> None:
        self._session = session
        self._repository = FoodRepository(session, user_id)
        self._nutrition = nutrition
        self._brands = brands

    def recall(self, name: str, state: FoodState) -> Food | None:
        """El alimento que ya se usó antes para ese nombre y estado."""
        found = self._repository.find_choice(normalize(name), state)
        return found or self._own_worded_alike(name)

    def _own_worded_alike(self, name: str) -> Food | None:
        """Uno que ella cargó y que se llama igual salvo "de", "las" y parecidos."""
        words = key_words(name)
        for choice in self._repository.all_choices():
            if choice.food.source == LABEL and key_words(choice.name) == words:
                return choice.food
        return None

    def search(self, queries: list[str]) -> list[list[FoodData]]:
        """Una lista de resultados por búsqueda, en el mismo orden."""
        with ThreadPoolExecutor(PARALLEL_SEARCHES) as pool:
            return list(pool.map(self._nutrition.search, queries))

    def search_brands(self, names: list[str]) -> list[list[FoodData]]:
        """Como search, pero de marcas. Si la fuente falla no hay resultados: se estima."""
        with ThreadPoolExecutor(PARALLEL_SEARCHES) as pool:
            return list(pool.map(self._brand_results, names))

    def _brand_results(self, name: str) -> list[FoodData]:
        try:
            return self._brands.search(name)
        except NutritionError:
            return []

    def recall_all(self, wanted: list[tuple[str, FoodState]]) -> list[Food | None]:
        """Lo mismo que recall, para varios a la vez."""
        keys = [(normalize(name), state) for name, state in wanted]
        choices = self._repository.find_choices([name for name, _ in keys])
        # Un alimento cargado del envase vale se diga como se diga su estado
        found = [
            choices.get((name, state)) or choices.get((name, FoodState.NOT_APPLICABLE))
            for name, state in keys
        ]
        return [f or self._own_worded_alike(name) for f, (name, _) in zip(found, keys, strict=True)]

    def search_term(self, name: str, state: FoodState) -> str | None:
        """Con qué palabras se buscó ese nombre la primera vez."""
        return self._repository.find_search_term(normalize(name), state)

    def remember(self, name: str, state: FoodState, search_term: str, data: FoodData) -> Food:
        """Guarda la elección, para que el mismo nombre dé siempre los mismos valores."""
        food = self._repository.find_food(data.source, data.source_id) or self._add(data)
        if self.recall(name, state) is None:
            self._repository.add_choice(normalize(name), state, search_term, food)
        return food

    def get(self, food_id: UUID) -> Food | None:
        return self._repository.get_food(food_id)

    def add_estimate(self, name: str, values: Nutrition, portions: list[Portion]) -> Food:
        """Un alimento que no está en las bases, con valores aproximados cada 100 g."""
        data = FoodData(
            source=ESTIMATE,
            source_id=str(uuid4()),
            description=name,
            portions=portions,
            **values.model_dump(),
        )
        return self._add(data)

    def add_from_label(self, label: LabelFood) -> FoodMatch:
        """Guarda un alimento propio. Si el nombre ya existía, pasa a usar estos valores."""
        food = self._add_label(label)
        name = normalize(label.name)
        self._repository.replace_choice(name, FoodState.NOT_APPLICABLE, label.name, food)
        self._session.commit()
        return to_match(food, label.name, FoodState.NOT_APPLICABLE, saved=True, query=label.name)

    def use_label(self, old_name: str, label: LabelFood) -> Food:
        """Sus datos pasan a valer para ese alimento, lo diga como antes o con el nombre nuevo.

        No confirma: quien llama guarda todo junto.
        """
        food = self._add_label(label)
        for name in {normalize(old_name), normalize(label.name)}:
            self._repository.remove_choices_named(name)
            self._repository.add_choice(name, FoodState.NOT_APPLICABLE, label.name, food)
        return food

    def mine(self) -> list[MyFood]:
        """Sus alimentos. Las recetas tienen su propia pantalla."""
        return [to_mine(c) for c in self._repository.all_choices() if c.food.source != RECIPE]

    def brand_labels(self, text: str) -> list[LabelFood]:
        """Productos de marca como datos de envase, para que los revise antes de guardar."""
        try:
            found = self._brands.search(text)
        except NutritionError as error:
            raise AppError("unavailable", SEARCH_FAILED, 503) from error
        return [label for data in found[:BRAND_MATCHES] if (label := as_label(data))]

    def set_favorite(self, choice_id: UUID, favorite: bool) -> MyFood:
        choice = self._choice(choice_id)
        choice.favorite = favorite
        self._session.commit()
        return to_mine(choice)

    def edit(self, choice_id: UUID, label: LabelFood) -> MyFood:
        """Cambia los datos de uno de sus alimentos. Lo ya anotado no cambia (INV-6).

        No confirma: quien llama guarda todo junto.
        """
        choice = self._choice(choice_id)
        food = choice.food
        name = normalize(label.name)
        other = self._repository.find_choice(name, FoodState.NOT_APPLICABLE)
        if other and other is not food:
            raise AppError("duplicated", "Ya tenés un alimento con ese nombre.", 409)
        if food.source in OWN:
            data = from_label(label, food.source_id)
            for key, value in data.model_dump(exclude={"portions"}).items():
                setattr(food, key, value)
            food.portions = [portion.model_dump(mode="json") for portion in data.portions]
            food.label_grams = Decimal(str(label.per_grams))
        else:
            # Los de una fuente los comparten los registros: pasa a usar una copia suya
            choice.food = self._add_label(label)
        choice.name = name
        choice.state = FoodState.NOT_APPLICABLE
        choice.search_term = label.name
        return to_mine(choice)

    def chosen(self, choice_id: UUID) -> Food:
        """El alimento que hoy corresponde a uno de su lista."""
        return self._choice(choice_id).food

    def remove(self, choice_id: UUID) -> None:
        """Deja de reconocerlo. El alimento queda porque los registros lo referencian."""
        self._repository.delete_choice(self._choice(choice_id))
        self._session.commit()

    def _choice(self, choice_id: UUID) -> FoodChoice:
        choice = self._repository.get_choice(choice_id)
        if choice is None:
            raise AppError("not_found", "No encontré ese alimento.", 404)
        return choice

    def publish_recipe(
        self,
        food_id: UUID | None,
        recipe_id: str,
        name: str,
        total: Nutrition,
        weight: Decimal,
        servings: int,
    ) -> Food:
        """El alimento de una receta. Los registros anteriores guardan su copia y no cambian."""
        portions = [
            Portion(label="serving", grams=weight / servings),
            Portion(label="whole", grams=weight),
        ]
        values = {key: value * 100 / weight for key, value in total}
        data = FoodData(
            source=RECIPE,
            source_id=recipe_id,
            description=name,
            portions=portions,
            **values,
        )
        food = self.get(food_id) if food_id else None
        if food is None:
            food = self._add(data)
        else:
            self._repository.remove_choices(food)
            for key, value in data.model_dump(exclude={"portions"}).items():
                setattr(food, key, value)
            food.portions = [portion.model_dump(mode="json") for portion in portions]
        self._repository.replace_choice(normalize(name), FoodState.NOT_APPLICABLE, name, food)
        return food

    def unpublish(self, food_id: UUID, name: str) -> None:
        """Deja de reconocerse. El alimento queda porque los registros lo referencian."""
        food = self.get(food_id)
        if food:
            self._repository.remove_choices(food)

    def recipe_names(self) -> list[str]:
        return self._repository.descriptions_of(RECIPE)

    def own_names(self) -> list[str]:
        """Lo que cargó o se estimó, para reconocerlo aunque lo diga de otra forma."""
        return [name for source in OWN for name in self._repository.descriptions_of(source)]

    def keep(self, name: str, state: FoodState, search_term: str, food_id: UUID) -> None:
        """Lo suma a tus alimentos, para usarlo la próxima vez."""
        food = self.get(food_id)
        if food and self.recall(name, state) is None:
            self._repository.add_choice(normalize(name), state, search_term, food)

    def lookup(self, text: str, llm: LLMProvider) -> list[FoodMatch]:
        """Búsqueda a mano: primero lo ya usado, después marcas y USDA (AD-8)."""
        choices = self._repository.search_choices(normalize(text), SAVED_MATCHES)
        saved = [
            to_match(c.food, shown_name(c), FoodState(c.state), saved=True, query=text)
            for c in choices
        ]
        with ThreadPoolExecutor(2) as pool:
            branded = pool.submit(self._brand_results, text)
            generic = pool.submit(self._generic_results, text, llm)
        known = {(match.source, match.source_id) for match in saved}
        found = [
            to_match(data, plain_name(data.description), FoodState.NOT_APPLICABLE, False, text)
            for data in branded.result()[:BRAND_MATCHES]
            if (data.source, data.source_id) not in known
        ]
        try:
            english, results = generic.result()
        except NutritionError as error:
            if not (saved or found):
                raise AppError("unavailable", SEARCH_FAILED, 503) from error
            return saved + found
        # Las marcas van arriba solo si nombró una; si no, primero lo genérico
        named = [match for match in found if names_brand(text, match.name)]
        others = [match for match in found if match not in named]
        results = [d for d in results if (d.source, d.source_id) not in known]
        names = translation.to_spanish(llm, [plain_name(d.description) for d in results])
        generic_matches = [
            to_match(data, name, state_in(data.description), False, english)
            for data, name in zip(results, names, strict=True)
        ]
        return saved + named + generic_matches + others

    def _generic_results(self, text: str, llm: LLMProvider) -> tuple[str, list[FoodData]]:
        english = translation.to_english(llm, text)
        return english, self._nutrition.search(english)

    def obtain(self, source: str, source_id: str, query: str) -> Food:
        """El alimento elegido en la búsqueda. Sus valores salen de la fuente, no del pedido."""
        food = self._repository.find_food(source, source_id)
        if food:
            return food
        provider = self._brands if source == BRAND else self._nutrition
        try:
            found = provider.search(query)
        except NutritionError as error:
            raise AppError("unavailable", SEARCH_FAILED, 503) from error
        for data in found:
            if (data.source, data.source_id) == (source, source_id):
                return self._add(data)
        raise AppError("food_not_found", "No encontré ese alimento. Buscalo de nuevo.", 404)

    def _add_label(self, label: LabelFood) -> Food:
        food = self._add(from_label(label, str(uuid4())))
        food.label_grams = Decimal(str(label.per_grams))
        return food

    def _add(self, data: FoodData) -> Food:
        values = data.model_dump(exclude={"portions"})
        portions = [portion.model_dump(mode="json") for portion in data.portions]
        food = Food(**values, portions=portions)
        self._repository.add_food(food)
        return food


def from_label(label: LabelFood, source_id: str) -> FoodData:
    """Los datos del envase, pasados a cada 100 g."""
    values = {
        key: Decimal(str(getattr(label, key))) * 100 / Decimal(str(label.per_grams))
        for key in NUTRIENTS
    }
    portions = []
    if label.grams_per_unit:
        portions = [Portion(label="unit", grams=Decimal(str(label.grams_per_unit)))]
    return FoodData(
        source=LABEL,
        source_id=source_id,
        description=label.name,
        portions=portions,
        **values,
    )


def as_label(data: FoodData) -> LabelFood | None:
    """None si los datos de la fuente no tienen sentido."""
    try:
        return LabelFood(
            name=plain_name(data.description)[:80],
            per_grams=100,
            grams_per_unit=data.portions[0].grams if data.portions else None,
            **{key: round(float(getattr(data, key)), 1) for key in NUTRIENTS},
        )
    except ValidationError:
        return None


def to_mine(choice: FoodChoice) -> MyFood:
    food = choice.food
    units = [p.grams for p in portions_of(food) if p.label in ("unit", "serving")]
    return MyFood(
        id=choice.id,
        name=shown_name(choice),
        source=food.source,
        state=choice.state,
        grams_per_unit=units[0] if units else None,
        favorite=choice.favorite,
        label=label_of(food),
        **{key: getattr(food, key) for key in NUTRIENTS},
    )


def label_of(food: Food) -> LabelValues:
    grams = food.label_grams or Decimal(100)
    values = {key: round(getattr(food, key) * grams / 100, 1) for key in NUTRIENTS}
    return LabelValues(per_grams=grams, **values)


def to_match(
    food: Food | FoodData, name: str, state: FoodState, saved: bool, query: str
) -> FoodMatch:
    return FoodMatch(
        source=food.source,
        source_id=food.source_id,
        name=name,
        state=state,
        kcal=food.kcal,
        saved=saved,
        query=query,
        unit=item_unit(food),
    )


def item_unit(food: Food | FoodData) -> ItemUnit | None:
    """La porción que se puede contar: una banana, una rebanada, una porción de receta.

    Las tazas, cucharadas y demás medidas no sirven para contar unidades.
    """
    portions = portions_of(food)
    words = set(re.findall(r"[a-z]+", food.description.lower()))
    words |= {word.rstrip("s") for word in words}
    rules = [
        ("unidad", lambda label: label == "unit"),
        ("porción", lambda label: label == "serving"),
        ("unidad", lambda label: re.match(r"medium\b(?!.*slice)", label)),
        ("unidad", lambda label: label in words or label == "fruit"),
        # "egg whole without shell": la porción empieza nombrando al alimento
        ("unidad", lambda label: label.split()[0] in words and "cup" not in label),
        ("unidad", lambda label: re.match(r"(regular|large)\b(?!.*slice)", label)),
        ("rebanada", lambda label: re.match(r"(medium or regular )?slice\b", label)),
        ("envase", lambda label: label.startswith("container")),
    ]
    for name, matches in rules:
        for portion in portions:
            if matches(portion.label.lower()):
                return ItemUnit(name=name, grams=portion.grams)
    # Lo que estimó la IA trae su propia medida en español: "empanada"
    if food.source == ESTIMATE and portions:
        return ItemUnit(name=portions[0].label, grams=portions[0].grams)
    return None


def names_brand(text: str, name: str) -> bool:
    """Si alguna palabra buscada está en la marca, que va entre paréntesis al final."""
    brand = re.search(r"\(([^()]*)\)$", name)
    words = normalize(brand[1]).split() if brand else []
    return any(word in words for word in normalize(text).split())


def plain_name(description: str) -> str:
    """Sin "raw" ni "cooked": el estado se muestra aparte y se puede cambiar."""
    return re.sub(r",\s*(raw|cooked)\b", "", description, flags=re.IGNORECASE)


def state_in(description: str) -> FoodState:
    """El estado que declara la descripción de USDA."""
    if re.search(r"\braw\b", description, re.IGNORECASE):
        return FoodState.RAW
    if re.search(r"\bcooked\b", description, re.IGNORECASE):
        return FoodState.COOKED
    return FoodState.NOT_APPLICABLE


def shown_name(choice) -> str:
    """El nombre guardado no tiene tildes ni eñes; lo tuyo se muestra como lo escribiste."""
    own = choice.food.source in (ESTIMATE, LABEL, RECIPE)
    return choice.food.description if own else choice.name


def portions_of(food: Food) -> list[Portion]:
    portions = [Portion.model_validate(portion) for portion in food.portions]
    # Si cargó la tabla de un envase de 190 g y no dijo cuánto pesa uno, pesa eso
    if not portions and food.label_grams and food.label_grams != 100:
        return [Portion(label="unit", grams=food.label_grams)]
    return portions


def key_words(name: str) -> set[str]:
    return set(normalize(name).split()) - FILLER_WORDS


def to_data(food: Food) -> FoodData:
    return FoodData.model_validate(food, from_attributes=True)


def grams_per_ml(portions: list[Portion]) -> Decimal | None:
    """Densidad, a partir del peso de una taza u otra medida de volumen."""
    for measure, milliliters in VOLUMES.items():
        for portion in portions:
            if re.match(rf"{measure}\b", portion.label, re.IGNORECASE):
                return portion.grams / milliliters
    return None


def calculate(food: Food, grams: Decimal) -> Nutrition:
    """Valores de una cantidad. Es el único lugar donde se calculan (AD-9)."""
    return Nutrition(**{key: getattr(food, key) * grams / 100 for key in NUTRIENTS})


def total(items: Iterable) -> Nutrition:
    """Suma los valores de cualquier objeto que tenga calorías y macros."""
    items = list(items)
    return Nutrition(
        **{key: sum((getattr(i, key) for i in items), Decimal(0)) for key in NUTRIENTS}
    )


def rescale(values, grams: Decimal, new_grams: Decimal) -> Nutrition:
    """Los valores de un registro para otra cantidad, a partir de su copia (AD-10)."""
    return Nutrition(**{key: getattr(values, key) * new_grams / grams for key in NUTRIENTS})


def delete_user_data(session: Session, user_id: UUID) -> None:
    """No confirma: quien llama guarda todo junto."""
    FoodRepository(session, user_id).delete_all()
