import re
from dataclasses import dataclass
from datetime import date, datetime, timedelta, tzinfo
from decimal import Decimal
from uuid import UUID

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.integrations.llm.base import LLMError, LLMProvider
from app.integrations.nutrition.base import FoodData, NutritionError
from app.integrations.speech.base import SpeechError, SpeechProvider
from app.modules.chat import answers, interpretation
from app.modules.chat.interpretation import (
    EstimateRequest,
    FoodRequest,
    SpokenFood,
    SpokenMeal,
    SpokenState,
    Unit,
)
from app.modules.chat.models import ChatMessage
from app.modules.chat.repository import ChatRepository
from app.modules.chat.schemas import MAX_TEXT, EntryLabel, MessageOut, Question, Role
from app.modules.diary import service as diary
from app.modules.foods import service as foods

HISTORY = 50

MEAL_NAMES = {
    diary.MealKind.BREAKFAST: "el desayuno",
    diary.MealKind.LUNCH: "el almuerzo",
    diary.MealKind.MERIENDA: "la merienda",
    diary.MealKind.DINNER: "la cena",
    diary.MealKind.SNACK: "un snack",
}

NOTHING_SAVED = "No guardé nada."
LLM_FAILED = f"No pude interpretar el mensaje. {NOTHING_SAVED} Probá de nuevo en un rato."
NUTRITION_FAILED = (
    f"No pude consultar los datos nutricionales. {NOTHING_SAVED} Probá de nuevo en un rato."
)
# Lo que dice el proveedor cuando el problema no es el mensaje
AI_PROBLEMS = {
    429: "Llegaste al límite gratuito de la IA (Gemini). Esperá un minuto; si sigue, es el "
    "límite del día, que se renueva a la madrugada.",
    503: "La IA (Gemini) está saturada en este momento. Probá de nuevo en unos segundos.",
}
# Lo que se puede reintentar con el mismo mensaje
RETRYABLE = {LLM_FAILED, NUTRITION_FAILED} | {f"{p} {NOTHING_SAVED}" for p in AI_PROBLEMS.values()}
REMAINING = "Para tus objetivos"
NOT_FOUND = "No encontré"
VOICE_FAILED = "No pude pasar tu voz a texto. Probá de nuevo o escribilo."
AUDIO_TYPES = {"audio/webm", "audio/mp4", "audio/ogg", "audio/wav"}
# Un minuto de grabación entra de sobra
MAX_AUDIO_BYTES = 3_000_000
RECIPE_FAILED = "No pude leer los ingredientes. Probá de nuevo en un rato."
NOT_FOOD = (
    "Solo puedo ayudarte a anotar lo que comiste o tomaste. "
    "No reconocí ningún alimento: contame qué fue y cuánto."
)
ANOTHER_DAY = f"Por ahora solo puedo anotar comidas de hoy. {NOTHING_SAVED}"
SEVERAL_MEALS = f"Mandame una comida por mensaje, así no las mezclo. {NOTHING_SAVED}"


@dataclass
class FoundFood:
    """Un alimento dicho por la persona, ya encontrado. Sin gramos, falta la cantidad."""

    spoken: SpokenFood
    state: foods.FoodState
    food: foods.Food
    grams: Decimal | None


# Porciones que juntan varias unidades
BULK = re.compile(r"\b(cup|pint|quart|gallon|pie|package|bag|pound|lb)\b", re.IGNORECASE)


# Medidas de cocina: valen solo si la porción elegida es esa misma medida
KITCHEN = {"tablespoon": "tbsp", "teaspoon": "tsp", "cup": "cup"}


# Envases que se cuentan enteros: valen lo que pesa el paquete
CONTAINERS = {"packet", "package", "can", "pot"}


class FoodNotFoundError(Exception):
    def __init__(self, names: list[str]) -> None:
        super().__init__("Alimento no encontrado")
        self.names = names


class ChatService:
    def __init__(
        self,
        session: Session,
        llm: LLMProvider,
        food_service: foods.FoodService,
        diary_service: diary.DiaryService,
        user_id: UUID,
    ) -> None:
        self._session = session
        self._llm = llm
        self._foods = food_service
        self._diary = diary_service
        self._repository = ChatRepository(session, user_id)

    def history(self, since: datetime) -> list[MessageOut]:
        """El chat arranca limpio cada día: solo lo escrito desde que empezó."""
        messages = self._repository.last(HISTORY, since)
        entries = self._diary.find([UUID(id_) for m in messages for id_ in m.entry_ids])
        return [to_out(message, entries) for message in messages]

    def send(self, text: str, sent_at: datetime, day: date | None = None) -> list[MessageOut]:
        """Guarda el mensaje, lo responde y devuelve los dos."""
        # Lo que quedó sin responder ayer ya no se pregunta
        recent = self._repository.last(HISTORY, start_of_today(sent_at.tzinfo))
        pending = recent[-1].pending if recent else None
        question = self._repository.add(ChatMessage(role=Role.USER, text=text))
        reply = self._repository.add(self._reply(text, sent_at, pending, day, recent))
        # Un solo guardado: quedan todos los registros del mensaje o ninguno
        self._session.commit()
        entries = self._diary.find([UUID(id_) for id_ in reply.entry_ids])
        return [to_out(question, {}), to_out(reply, entries)]

    def change_state(self, message_id: UUID, entry_id: UUID, state: str) -> MessageOut:
        message = self._repository.get(message_id)
        entry = self._diary.find([entry_id]).get(entry_id)
        if message is None or entry is None or str(entry_id) not in message.entry_ids:
            raise AppError("not_found", "No encontré ese registro.", 404)
        self._set_state(entry, state)
        return to_out(message, self._diary.find([UUID(id_) for id_ in message.entry_ids]))

    def use_label(self, message_id: UUID, entry_id: UUID, label: EntryLabel) -> MessageOut:
        """Lo detectó mal y ella carga los datos: cambia ese registro y lo recuerda."""
        message = self._repository.get(message_id)
        entry = self._diary.find([entry_id]).get(entry_id)
        if message is None or entry is None or str(entry_id) not in message.entry_ids:
            raise AppError("not_found", "No encontré ese registro.", 404)
        grams = label.eaten_grams or entry.grams
        if same_values(label, entry):
            # Solo cambió cuánto comió: se corrige el registro y el alimento queda como estaba
            self._diary.correct(entry.id, diary.EntryChange(grams=grams))
            return to_out(message, self._diary.find([UUID(id_) for id_ in message.entry_ids]))
        # Sin peso por unidad, "una" es la cantidad que está cargando
        label.grams_per_unit = label.grams_per_unit or float(grams)
        previous, previous_name = entry.food_id, entry.name
        food = self._foods.use_label(entry.name, label)
        # "una (200 g)" deja de valer si cambió los gramos
        amount_text = entry.amount_text if grams == entry.grams else None
        state = foods.FoodState.NOT_APPLICABLE
        item = to_entry(label.name, food, state, grams, amount_text)
        self._diary.replace(entry, item)
        # Las recetas y lo demás de ese día con el mismo alimento también usan la tabla nueva
        day = entry.meal.day
        self._diary.food_changed(day, previous, previous_name, food, label.name)
        message.text = f"Listo, usé tus datos para {label.name} y quedó en tus alimentos."
        message.pending = None
        self._session.commit()
        return to_out(message, self._diary.find([UUID(id_) for id_ in message.entry_ids]))

    def change_entry_state(self, entry_id: UUID, state: str) -> None:
        entry = self._diary.find([entry_id]).get(entry_id)
        if entry is None:
            raise AppError("not_found", "No encontré ese registro.", 404)
        self._set_state(entry, state)

    def _set_state(self, entry, state: str) -> None:
        if entry.state == state:
            return
        if entry.state == foods.FoodState.NOT_APPLICABLE:
            raise AppError("no_state", "Ese alimento no se separa en crudo y cocido.")
        new_state = foods.FoodState(state)
        food = self._food_in_state(entry.name, foods.FoodState(entry.state), new_state)
        item = to_entry(entry.name, food, new_state, entry.grams, entry.amount_text)
        self._diary.replace(entry, item)
        self._session.commit()

    def _reply(
        self,
        text: str,
        sent_at: datetime,
        pending: dict | None,
        day: date | None,
        recent: list[ChatMessage],
    ) -> ChatMessage:
        # Un saludo no necesita la IA
        greeting = answers.greeting_for(text)
        if greeting:
            return greet(greeting, pending)
        if pending and pending["question"] == Question.SAVE:
            answer = self._answer_save(text, pending)
            if answer:
                return answer
            pending = None
        try:
            saved = self._last_saved(recent)
            meal = self._understand(text, pending, sent_at.date(), saved)
            if meal is None:
                return ask_meal(SpokenMeal.model_validate(pending["meal"]), None)
            if meal.asks_remaining:
                return self._tell_remaining(sent_at.date(), day, pending)
            if meal.correction and saved:
                return self._correct(meal.correction, saved)
            if not meal.foods:
                return say(NOT_FOOD)
            if meal.another_day and meal.days_ago is None:
                return say(ANOTHER_DAY)
            if meal.several_meals:
                return say(SEVERAL_MEALS)
            if meal.days_ago is None and day and day < sent_at.date():
                # Queda guardado en la comida, también si falta preguntar algo
                meal.days_ago = (sent_at.date() - day).days
            return self._register(meal, sent_at)
        except LLMError as error:
            problem = AI_PROBLEMS.get(error.status)
            return failed(f"{problem} {NOTHING_SAVED}" if problem else LLM_FAILED, pending)
        except NutritionError:
            return failed(NUTRITION_FAILED, pending)
        except FoodNotFoundError as error:
            names = " ni ".join(f"“{name}”" for name in error.names)
            return say(f"{NOT_FOUND} {names}. {NOTHING_SAVED} Probá escribirlo de otra forma.")

    def _tell_remaining(self, today: date, day: date | None, pending: dict | None) -> ChatMessage:
        """Solo informa: no anota nada y deja en pie lo que estaba preguntando."""
        chosen = min(day or today, today)
        text = remaining_text(
            self._diary.day(chosen).remaining, day_label((today - chosen).days, chosen)
        )
        message = say(text)
        message.pending = pending
        return message

    def read_ingredients(self, text: str, today: date) -> list[tuple[str, foods.Food, Decimal]]:
        """Los ingredientes de una receta, con el mismo camino que una comida."""
        try:
            message = f"Ingredientes de una receta: {text}"
            spoken = interpretation.interpret(
                self._llm, message, None, today, own=self._foods.own_names()
            ).foods
            if not spoken:
                raise AppError("no_ingredients", "No reconocí ningún ingrediente.", 422)
            unsaid = [food.name for food in spoken if not food.quantity]
            found = [] if unsaid else self._find_foods(spoken, ingredients=True)
        except LLMError as error:
            message = AI_PROBLEMS.get(error.status, RECIPE_FAILED)
            raise AppError("unavailable", message, 503) from error
        except NutritionError as error:
            raise AppError("unavailable", RECIPE_FAILED, 503) from error
        except FoodNotFoundError as error:
            names = " ni ".join(error.names)
            raise AppError("food_not_found", f"{NOT_FOUND} {names}.", 422) from error
        unsaid += [item.spoken.name for item in found if item.grams is None]
        if unsaid:
            names = " y ".join(unsaid)
            raise AppError("no_amount", f"Decime cuántos gramos lleva de {names}.", 422)
        return [(item.spoken.name, item.food, item.grams) for item in found]

    def _answer_save(self, text: str, pending: dict) -> ChatMessage | None:
        """None si no contestó ni sí ni no: es otro mensaje."""
        if answers.is_no(text):
            return say("Dale, no lo guardo. Queda anotado igual.")
        if not answers.is_yes(text):
            return None
        for item in pending["foods"]:
            state = foods.FoodState(item["state"])
            self._foods.keep(item["name"], state, item["search_term"], UUID(item["food_id"]))
        return say("Listo, quedó en tus alimentos. La próxima lo anoto directo.")

    def _last_saved(self, recent: list[ChatMessage]) -> list[diary.DiaryEntry]:
        """Lo último que anotó en el chat de hoy y sigue en el diario."""
        for message in reversed(recent):
            ids = [UUID(id_) for id_ in message.entry_ids]
            found = self._diary.find(ids) if ids else {}
            if found:
                return [found[id_] for id_ in ids if id_ in found]
        return []

    def _correct(
        self, correction: interpretation.Correction, entries: list[diary.DiaryEntry]
    ) -> ChatMessage:
        amount = correction.grams or correction.times
        if amount is None and correction.meal is None:
            return say("Decime cuántos gramos eran o en qué comida va.")
        targets = entries
        if correction.item is not None and 0 <= correction.item < len(entries):
            targets = [entries[correction.item]]
        elif amount is not None and len(entries) > 1:
            names = " o ".join(entry.name for entry in entries)
            return say(f"¿Cuál corrijo, {names}? Decime, por ejemplo, “{entries[0].name}, 120 g”.")
        # La IA a veces repite la comida en la que ya estaba: eso no es un cambio
        moved = correction.meal and any(e.meal.kind != correction.meal for e in targets)
        meal = correction.meal if moved else None
        for entry in targets:
            grams = corrected_grams(correction, entry.grams)
            self._diary.correct(entry.id, diary.EntryChange(grams=grams, meal=meal))
        text = "Listo, lo corregí."
        if meal:
            text = f"Listo, lo pasé a {MEAL_NAMES[meal]}.".replace(" a el ", " al ")
        shown = targets if meal else entries
        return ChatMessage(
            role=Role.ASSISTANT, text=text, entry_ids=[str(entry.id) for entry in shown]
        )

    def _understand(
        self, text: str, pending: dict | None, today: date, saved: list[diary.DiaryEntry]
    ) -> SpokenMeal | None:
        """Devuelve None si rechazó la comida sugerida sin decir cuál es."""
        if pending is None:
            recipes = self._foods.recipe_names()
            last = [
                {"item": n, "name": e.name, "grams": float(e.grams), "meal": e.meal.kind}
                for n, e in enumerate(saved)
            ]
            return interpretation.interpret(
                self._llm, text, None, today, recipes, last, self._foods.own_names()
            )
        meal = SpokenMeal.model_validate(pending["meal"])
        if pending["question"] == Question.MEAL:
            if answers.is_no(text):
                return None
            suggested = pending["suggested_meal"]
            kind = answers.read_meal(text, suggested and diary.MealKind(suggested))
            if kind:
                return meal.model_copy(update={"meal": kind})
        else:
            missing = [food for food in meal.foods if food.quantity is None]
            grams = answers.read_grams(text)
            if grams is not None and len(missing) == 1:
                missing[0].quantity = grams
                missing[0].unit = Unit.GRAM
                return meal
        return interpretation.interpret(
            self._llm, text, meal, today, self._foods.recipe_names(), own=self._foods.own_names()
        )

    def _register(self, meal: SpokenMeal, sent_at: datetime) -> ChatMessage:
        unsaid = [food for food in meal.foods if not food.quantity]
        if unsaid:
            return ask_amount(meal, unsaid)
        found = self._find_foods(meal.foods)
        missing = [item.spoken for item in found if item.grams is None]
        if missing:
            return ask_amount(meal, missing)
        if meal.meal is None:
            # La hora de ahora no dice nada sobre la comida de otro día
            suggested = None if meal.days_ago else diary.suggest_meal(sent_at.time())
            return ask_meal(meal, suggested)
        day = sent_at.date() - timedelta(days=meal.days_ago or 0)
        entries = self._diary.add(
            day,
            meal.meal,
            [
                to_entry(i.spoken.name, i.food, i.state, i.grams, i.spoken.amount_text)
                for i in found
            ],
        )
        known = [item.spoken for item in found if not has_one_weight(item.food)]
        message = ChatMessage(
            role=Role.ASSISTANT,
            text=f"¡Anotado en {MEAL_NAMES[meal.meal]}{day_label(meal.days_ago, day)}!"
            f"{raw_notice(known)}",
            entry_ids=[str(entry.id) for entry in entries],
        )
        branded = [item.spoken.name for item in found if item.food.source == foods.BRAND]
        if branded:
            names = " y ".join(branded)
            message.text += f" Los datos de {names} son de Open Food Facts, que carga la gente."
        estimated = [item for item in found if is_estimate(item.food)]
        if estimated:
            self._tell_estimated(message, estimated)
        return message

    def _tell_estimated(self, message: ChatMessage, estimated: list[FoundFood]) -> None:
        """Aclara que son aproximados y ofrece guardar los que todavía no son tuyos."""
        names = " y ".join(item.spoken.name for item in estimated)
        message.text += (
            f" Los valores de {names} son una estimación mía, no salen de ninguna base de datos."
        )
        new = [i for i in estimated if not self._foods.recall(i.spoken.name, i.state)]
        if new:
            message.text += " ¿Querés guardarlo en tus alimentos para la próxima?"
            message.pending = {
                "question": Question.SAVE,
                "foods": [
                    {
                        "name": item.spoken.name,
                        "state": item.state,
                        "search_term": item.spoken.search_term,
                        "food_id": str(item.food.id),
                    }
                    for item in new
                ],
            }

    def _find_foods(self, spoken: list[SpokenFood], ingredients: bool = False) -> list[FoundFood]:
        states = [state_of(food) for food in spoken]
        known = self._foods.recall_all([(f.name, s) for f, s in zip(spoken, states, strict=True)])
        options = self._search_unknown(spoken, states, known)

        # A la IA se le pregunta solo qué alimento es, si es nuevo, y qué porción corresponde
        # Una estimación tiene un solo peso por unidad: no hay nada que elegir
        asked = [
            n
            for n, item in enumerate(spoken)
            if options.get(n) or (known[n] and measure(item) and not has_one_weight(known[n]))
        ]
        requests = [
            FoodRequest(
                name=spoken[n].name,
                state=states[n],
                measure=measure(spoken[n]),
                options=options.get(n) or [foods.to_data(known[n])],
                ingredient=ingredients,
            )
            for n in asked
        ]
        picks = interpretation.pick_foods(self._llm, requests) if requests else {}

        found: list[FoundFood] = []
        not_found: list[int] = []
        for number, item in enumerate(spoken):
            food = known[number]
            pick = picks.get(asked.index(number)) if number in asked else None
            if food is None:
                data = picked_option(options[number], pick)
                if data is None:
                    not_found.append(number)
                    continue
                food = self._foods.remember(item.name, states[number], item.search_term, data)
            found.append(measured(item, states[number], food, pick))
        if not_found and not ingredients:
            in_brands = self._find_in_brands(spoken, not_found)
            found += in_brands.values()
            not_found = [n for n in not_found if n not in in_brands]
        if not_found:
            found += self._estimate([spoken[n] for n in not_found])
        self._weigh(found)
        return found

    def _find_in_brands(self, spoken: list[SpokenFood], numbers: list[int]) -> dict:
        """La IA no siempre reconoce una marca: antes de estimar, se busca como producto."""
        unbranded = [n for n in numbers if not spoken[n].brand]
        results = self._foods.search_brands([spoken[n].name for n in unbranded])
        options = {n: found for n, found in zip(unbranded, results, strict=True) if found}
        if not options:
            return {}
        state = foods.FoodState.NOT_APPLICABLE
        requests = [
            FoodRequest(
                name=spoken[n].name, state=state, measure=measure(spoken[n]), options=options[n]
            )
            for n in options
        ]
        picks = interpretation.pick_foods(self._llm, requests)
        found = {}
        for position, number in enumerate(options):
            data = picked_option(options[number], picks.get(position))
            if data is None:
                continue
            item = spoken[number]
            item.state = SpokenState.NOT_APPLICABLE
            food = self._foods.remember(item.name, state, item.search_term, data)
            found[number] = measured(item, state, food, picks.get(position))
        return found

    def _weigh(self, found: list[FoundFood]) -> None:
        """Lo contado sin peso conocido ("1 sobre") usa el peso típico, y lo dice."""
        missing = [f for f in found if f.grams is None and measure(f.spoken)]
        if not missing:
            return
        requests = [
            EstimateRequest(name=f.spoken.name, state=f.state, measure=measure(f.spoken))
            for f in missing
        ]
        estimates = interpretation.estimate_foods(self._llm, requests)
        for number, item in enumerate(missing):
            guess = estimates.get(number)
            if guess is None or not guess.grams_per_unit:
                continue
            item.grams = Decimal(str(item.spoken.quantity)) * Decimal(str(guess.grams_per_unit))
            said = item.spoken.amount_text or f"{item.spoken.quantity:g} {item.spoken.measure}"
            item.spoken.amount_text = f"{said} (≈{item.grams:.0f} g)"

    def _search_unknown(
        self,
        spoken: list[SpokenFood],
        states: list[foods.FoodState],
        known: list[foods.Food | None],
    ) -> dict[int, list]:
        """Resultados para lo que nunca usó: las marcas por nombre y el resto en USDA."""
        unknown = [number for number, food in enumerate(known) if food is None]
        branded = [n for n in unknown if spoken[n].brand]
        generic = [n for n in unknown if not spoken[n].brand]
        queries = [
            query_for(spoken[n].search_term, states[n], spoken[n].cooking_method) for n in generic
        ]
        results = dict(zip(generic, self._foods.search(queries), strict=True))
        names = [spoken[n].name for n in branded]
        results.update(zip(branded, self._foods.search_brands(names), strict=True))
        return results

    def _estimate(self, spoken: list[SpokenFood]) -> list[FoundFood]:
        """Para lo que no está en las bases. No se recuerda hasta que ella lo pida."""
        requests = [
            EstimateRequest(name=item.name, state=state_of(item), measure=measure(item))
            for item in spoken
        ]
        estimates = interpretation.estimate_foods(self._llm, requests)
        unknown = [item.name for n, item in enumerate(spoken) if n not in estimates]
        if unknown:
            raise FoodNotFoundError(unknown)
        found = []
        for number, item in enumerate(spoken):
            guess = estimates[number]
            portions = []
            if measure(item) and guess.grams_per_unit:
                grams = Decimal(str(guess.grams_per_unit))
                portions = [foods.Portion(label=measure(item), grams=grams)]
            values = foods.Nutrition.model_validate(guess.model_dump())
            food = self._foods.add_estimate(item.name, values, portions)
            grams = grams_of(item, portions, 0 if portions else None)
            found.append(FoundFood(item, state_of(item), food, grams))
        return found

    def _food_in_state(
        self, name: str, current: foods.FoodState, state: foods.FoodState
    ) -> foods.Food:
        """El mismo alimento, en crudo o en cocido."""
        food = self._foods.recall(name, state)
        if food:
            return food
        term = self._foods.search_term(name, current) or name
        try:
            [options] = self._foods.search([query_for(term, state, None)])
            request = FoodRequest(name=name, state=state, measure=None, options=options)
            picks = interpretation.pick_foods(self._llm, [request]) if options else {}
        except (LLMError, NutritionError) as error:
            text = "No pude buscar el cambio. Probá de nuevo."
            raise AppError("unavailable", text, 503) from error
        data = picked_option(options, picks.get(0))
        if data is None:
            raise AppError("food_not_found", f"No encontré “{name}” en ese estado.", 404)
        return self._foods.remember(name, state, term, data)


def measured(
    item: SpokenFood,
    state: foods.FoodState,
    food: foods.Food,
    pick: interpretation.FoodPick | None,
) -> FoundFood:
    """El alimento con los gramos que comió, si se pueden saber."""
    portion = 0 if has_one_weight(food) else (pick.portion if pick else None)
    grams = grams_of(item, foods.portions_of(food), portion, foods.item_unit(food))
    return FoundFood(item, state, food, grams)


def is_estimate(food: foods.Food) -> bool:
    return food.source == foods.ESTIMATE


def has_one_weight(food: foods.Food) -> bool:
    """Lo estimado, lo del envase y las recetas tienen sus pesos fijos: no hay que elegir."""
    return food.source in (foods.ESTIMATE, foods.LABEL, foods.RECIPE)


def state_of(food: SpokenFood) -> foods.FoodState:
    # Un producto de marca se pesa como se compra
    if food.brand:
        return foods.FoodState.NOT_APPLICABLE
    if food.state == SpokenState.UNSPECIFIED:
        return foods.FoodState.RAW
    return foods.FoodState(food.state)


def query_for(term: str, state: foods.FoodState, cooking_method: str | None) -> str:
    if state == foods.FoodState.RAW:
        # USDA llama "dry" a los fideos y legumbres crudos
        return f"{term} raw dry"
    if state == foods.FoodState.COOKED:
        return f"{term} {cooking_method or 'cooked'}"
    return term


def measure(food: SpokenFood) -> str | None:
    if food.quantity and food.unit == Unit.MEASURE:
        return food.measure or "unit"
    return None


def picked_option(options: list[FoodData], pick: interpretation.FoodPick | None) -> FoodData | None:
    if pick is None or pick.option is None or not 0 <= pick.option < len(options):
        return None
    return options[pick.option]


def is_wrong_bulk(label: str, measure: str | None) -> bool:
    """Si la IA eligió una taza, un paquete o una tarta para algo que ella contó por unidad."""
    bulk = BULK.search(label)
    if not bulk or (label == "package" and measure in CONTAINERS):
        return False
    return bulk[0].lower() not in (measure or "").lower()


def is_another_measure(label: str, measure: str | None) -> bool:
    """Una cucharada no pesa lo que una unidad ni lo que un paquete."""
    for name, short in KITCHEN.items():
        if name in (measure or ""):
            return name not in label.lower() and short not in label.lower()
    return False


def grams_of(
    food: SpokenFood,
    portions: list[foods.Portion],
    portion: int | None,
    unit: foods.ItemUnit | None = None,
) -> Decimal | None:
    """Los gramos que comió, o None si hay que preguntarlos."""
    if not food.quantity:
        return None
    quantity = Decimal(str(food.quantity))
    match food.unit:
        case Unit.GRAM:
            return quantity
        case Unit.KILOGRAM:
            return quantity * 1000
        case Unit.MILLILITER | Unit.LITER:
            density = foods.grams_per_ml(portions)
            milliliters = quantity * 1000 if food.unit == Unit.LITER else quantity
            return milliliters * density if density else None
        case Unit.MEASURE if portion is not None and 0 <= portion < len(portions):
            if is_another_measure(portions[portion].label, food.measure):
                return None
            if not is_wrong_bulk(portions[portion].label, food.measure):
                return quantity * portions[portion].grams
            # "7 frutillas" no son 7 tazas ni 7 tartas: vale el peso de una
            return quantity * Decimal(str(unit.grams)) if unit else None
        case Unit.WHOLE:
            whole = next((p.grams for p in portions if p.label == "whole"), None)
            return quantity * whole if whole else None
    return None


def to_entry(
    name: str, food: foods.Food, state: foods.FoodState, grams: Decimal, amount_text: str | None
) -> diary.NewEntry:
    estimated = is_estimate(food)
    return diary.NewEntry(
        food_id=food.id,
        name=name,
        grams=grams,
        amount_text=amount_text,
        # Lo estimado y lo del envase no tienen versión cruda y cocida para cambiar
        state=foods.FoodState.NOT_APPLICABLE if has_one_weight(food) else state,
        estimated=estimated,
        **foods.calculate(food, grams).model_dump(),
    )


def raw_notice(spoken: list[SpokenFood]) -> str:
    assumed = [food.name for food in spoken if food.state == SpokenState.UNSPECIFIED]
    if not assumed:
        return ""
    return f" Usé el peso en crudo para {' y '.join(assumed)}."


def remaining_text(remaining: foods.NutritionOut, label: str) -> str:
    amounts = [
        (remaining.kcal, "kcal"),
        (remaining.protein, "g de proteínas"),
        (remaining.carbs, "g de carbohidratos"),
        (remaining.fat, "g de grasas"),
    ]
    missing = [f"{value:.0f} {unit}" for value, unit in amounts if value >= 0.5]
    over = [f"{-value:.0f} {unit}" for value, unit in amounts if value <= -0.5]
    parts = []
    if missing:
        parts.append(f"te faltan {join(missing)}")
    if over:
        parts.append(f"te pasaste por {join(over)}")
    text = " y ".join(parts) or "llegaste justo a tus objetivos"
    return f"{REMAINING}{label}: {text}."


def join(items: list[str]) -> str:
    return " y ".join(filter(None, [", ".join(items[:-1]), items[-1]]))


def day_label(days_ago: int | None, day: date) -> str:
    """Para que se note cuando no quedó en el día de hoy (E01-REQ-24)."""
    if not days_ago:
        return ""
    return f" de ayer, {day:%d/%m}" if days_ago == 1 else f" del {day:%d/%m}"


def corrected_grams(correction: interpretation.Correction, current: Decimal) -> Decimal | None:
    if correction.times:
        return current * Decimal(str(correction.times))
    return Decimal(str(correction.grams)) if correction.grams else None


def same_values(label: EntryLabel, entry: diary.DiaryEntry) -> bool:
    """Si dejó la tabla como se le mostró, con los datos del registro."""
    shown = {"per_grams": entry.grams} | {key: getattr(entry, key) for key in foods.NUTRIENTS}
    return label.name.lower() == entry.name.lower() and all(
        abs(getattr(label, key) - float(value)) <= 0.05 for key, value in shown.items()
    )


def start_of_today(zone: tzinfo | None) -> datetime:
    """La medianoche de hoy donde está ella."""
    return datetime.now(zone).replace(hour=0, minute=0, second=0, microsecond=0)


def transcribe(speech: SpeechProvider, audio: bytes, content_type: str) -> str:
    """El texto de un audio. No guarda nada: ella lo confirma antes de enviarlo (INV-3)."""
    mime_type = content_type.split(";")[0].strip().lower()
    if mime_type not in AUDIO_TYPES or not 0 < len(audio) <= MAX_AUDIO_BYTES:
        raise AppError("bad_audio", "No pude usar esa grabación. Probá de nuevo.", 422)
    try:
        text = speech.transcribe(audio, mime_type)
    except SpeechError as error:
        message = AI_PROBLEMS.get(error.status, VOICE_FAILED)
        raise AppError("unavailable", message, 503) from error
    if not text:
        raise AppError("no_speech", "No te escuché. Probá de nuevo.", 422)
    return text[:MAX_TEXT]


def say(text: str) -> ChatMessage:
    return ChatMessage(role=Role.ASSISTANT, text=text)


def greet(greeting: str, pending: dict | None) -> ChatMessage:
    """Saluda. Si había algo sin responder, lo vuelve a preguntar."""
    if pending is None:
        return say(f"{greeting} Contame qué comiste y cuánto.")
    left = "" if pending["question"] == Question.SAVE else "Me quedó una comida sin anotar. "
    text = f"{greeting} {left}{pending_question(pending)}"
    return ChatMessage(role=Role.ASSISTANT, text=text, pending=pending)


def pending_question(pending: dict) -> str:
    if pending["question"] == Question.SAVE:
        return "¿Guardo lo estimado en tus alimentos?"
    meal = SpokenMeal.model_validate(pending["meal"])
    if pending["question"] == Question.AMOUNT:
        return amount_question([food for food in meal.foods if food.quantity is None])
    return meal_question(pending["suggested_meal"])


def amount_question(missing: list[SpokenFood]) -> str:
    verb = "tomaste" if all(food.drink for food in missing) else "comiste"
    return f"¿Cuántos gramos {verb} de {' y de '.join(food.name for food in missing)}?"


def meal_question(suggested: diary.MealKind | None) -> str:
    return f"¿Lo anoto en {MEAL_NAMES[suggested]}?" if suggested else "¿En qué comida lo anoto?"


def failed(text: str, pending: dict | None) -> ChatMessage:
    """Conserva lo pendiente, para que alcance con repetir la respuesta."""
    return ChatMessage(role=Role.ASSISTANT, text=text, pending=pending)


def ask_amount(meal: SpokenMeal, missing: list[SpokenFood]) -> ChatMessage:
    # Lo que no se pudo pasar a gramos queda sin cantidad, para completarlo con la respuesta
    for item in missing:
        item.quantity = None
        item.unit = None
        item.measure = None
        item.amount_text = None
    message = say(amount_question(missing))
    message.pending = {"question": Question.AMOUNT, "meal": meal.model_dump(mode="json")}
    return message


def ask_meal(meal: SpokenMeal, suggested: diary.MealKind | None) -> ChatMessage:
    message = say(meal_question(suggested))
    message.pending = {
        "question": Question.MEAL,
        "meal": meal.model_dump(mode="json"),
        "suggested_meal": suggested,
    }
    return message


def missing_amounts(pending: dict) -> int:
    if pending.get("question") != Question.AMOUNT:
        return 0
    return sum(food["quantity"] is None for food in pending["meal"]["foods"])


def offers_manual(message: ChatMessage) -> bool:
    """La IA o los datos fallaron, o no se encontró el alimento (E01-REQ-11 y 12)."""
    return message.role == Role.ASSISTANT and (
        message.text in RETRYABLE or message.text.startswith(NOT_FOUND)
    )


def to_out(message: ChatMessage, entries: dict[UUID, diary.DiaryEntry]) -> MessageOut:
    own = [entries[UUID(id_)] for id_ in message.entry_ids if UUID(id_) in entries]
    pending = message.pending or {}
    return MessageOut(
        id=message.id,
        role=Role(message.role),
        text=message.text,
        question=pending.get("question"),
        missing_amounts=missing_amounts(pending),
        greeting=message.role == Role.ASSISTANT
        and (answers.is_greeting_reply(message.text) or message.text.startswith(REMAINING)),
        suggested_meal=pending.get("suggested_meal"),
        saved=bool(message.entry_ids),
        offer_manual=offers_manual(message),
        can_retry=message.text in RETRYABLE,
        meal=own[0].meal.kind if own else None,
        day=own[0].meal.day if own else None,
        entries=[diary.EntryOut.model_validate(entry, from_attributes=True) for entry in own],
        total=foods.total(own).model_dump() if own else None,
    )


def delete_user_data(session: Session, user_id: UUID) -> None:
    """No confirma: quien llama guarda todo junto."""
    ChatRepository(session, user_id).delete_all()
