from datetime import date
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Header
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.core.security import get_current_user_id
from app.integrations.llm import get_llm
from app.integrations.llm.base import LLMProvider
from app.integrations.nutrition import get_brands, get_nutrition
from app.integrations.nutrition.base import NutritionProvider
from app.integrations.speech import get_speech
from app.integrations.speech.base import SpeechProvider
from app.modules.chat.schemas import EntryLabel, MessageIn, MessageOut, StateIn, TranscriptOut
from app.modules.chat.service import ChatService, transcribe
from app.modules.diary.service import DiaryService
from app.modules.foods.service import FoodService
from app.modules.recipes.service import RecipeIn, RecipeOut, RecipeService

router = APIRouter(prefix="/chat", tags=["chat"])


def get_recipe_service(
    session: Annotated[Session, Depends(get_session)],
    nutrition: Annotated[NutritionProvider, Depends(get_nutrition)],
    brands: Annotated[NutritionProvider, Depends(get_brands)],
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> RecipeService:
    return RecipeService(session, FoodService(session, nutrition, brands, user_id), user_id)


def get_chat_service(
    session: Annotated[Session, Depends(get_session)],
    llm: Annotated[LLMProvider, Depends(get_llm)],
    nutrition: Annotated[NutritionProvider, Depends(get_nutrition)],
    brands: Annotated[NutritionProvider, Depends(get_brands)],
    user_id: Annotated[UUID, Depends(get_current_user_id)],
) -> ChatService:
    food_service = FoodService(session, nutrition, brands, user_id)
    diary_service = DiaryService(session, food_service, user_id)
    return ChatService(session, llm, food_service, diary_service, user_id)


Service = Annotated[ChatService, Depends(get_chat_service)]
Recipes = Annotated[RecipeService, Depends(get_recipe_service)]


# Las recetas se crean acá porque sus ingredientes los interpreta la IA del chat
@router.post("/recipes")
def create_recipe(
    body: RecipeIn,
    service: Service,
    recipes: Recipes,
) -> RecipeOut:
    return recipes.save(body, service.read_ingredients(body.ingredients_text, date.today()))


@router.put("/recipes/{recipe_id}")
def update_recipe(recipe_id: UUID, body: RecipeIn, service: Service, recipes: Recipes) -> RecipeOut:
    found = service.read_ingredients(body.ingredients_text, date.today())
    return recipes.save(body, found, recipe_id)


@router.post("/transcriptions")
def create_transcription(
    audio: Annotated[bytes, Body(media_type="audio/webm")],
    content_type: Annotated[str, Header()],
    speech: Annotated[SpeechProvider, Depends(get_speech)],
) -> TranscriptOut:
    return TranscriptOut(text=transcribe(speech, audio, content_type))


@router.get("/messages")
def list_messages(service: Service, since: AwareDatetime) -> list[MessageOut]:
    return service.history(since)


@router.post("/messages")
def send_message(body: MessageIn, service: Service) -> list[MessageOut]:
    return service.send(body.text, body.sent_at, body.day)


@router.patch("/messages/{message_id}/entries/{entry_id}")
def change_state(message_id: UUID, entry_id: UUID, body: StateIn, service: Service) -> MessageOut:
    return service.change_state(message_id, entry_id, body.state)


@router.put("/messages/{message_id}/entries/{entry_id}/label")
def use_label(message_id: UUID, entry_id: UUID, body: EntryLabel, service: Service) -> MessageOut:
    return service.use_label(message_id, entry_id, body)


@router.patch("/entries/{entry_id}", status_code=204)
def change_entry_state(entry_id: UUID, body: StateIn, service: Service) -> None:
    """Para corregir desde Inicio, donde no hay un mensaje."""
    service.change_entry_state(entry_id, body.state)
