import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.database import warm_up
from app.core.errors import AppError
from app.core.security import get_current_user_id
from app.modules.chat.router import router as chat_router
from app.modules.demo.router import demo_limits
from app.modules.demo.router import router as demo_router
from app.modules.diary.router import router as diary_router
from app.modules.foods.router import router as foods_router
from app.modules.profile.router import router as profile_router
from app.modules.recipes.router import router as recipes_router

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    try:
        warm_up()
    except Exception as error:
        # Sin base la app arranca igual; el error se verá en el primer pedido
        logger.warning("No se pudo conectar a la base: %s", type(error).__name__)
    yield


# Sin páginas de documentación: la API es solo para la app
app = FastAPI(title="Tracker de calorías", lifespan=lifespan, openapi_url=None)
# Todo pide ingreso salvo /health
private = [Depends(get_current_user_id)]
for router in (chat_router, profile_router, diary_router, foods_router, recipes_router):
    app.include_router(router, prefix="/api", dependencies=[*private, Depends(demo_limits)])
# Sin topes: es donde el invitado todavía no tiene su visita
app.include_router(demo_router, prefix="/api", dependencies=private)


def error_response(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"code": code, "message": message})


@app.exception_handler(AppError)
def handle_app_error(_: Request, error: AppError) -> JSONResponse:
    return error_response(error.status, error.code, error.message)


@app.exception_handler(RequestValidationError)
def handle_validation_error(_: Request, error: RequestValidationError) -> JSONResponse:
    # Las reglas propias ya vienen explicadas en castellano
    first = error.errors()[0]
    message = "Los datos enviados no son válidos."
    if first["type"] == "value_error":
        message = f"{first['ctx']['error']}. Revisá los números."
    return error_response(422, "invalid_request", message)


@app.exception_handler(Exception)
def handle_unexpected_error(_: Request, error: Exception) -> JSONResponse:
    # Solo el tipo: el detalle puede incluir lo que se comió
    logger.error("Error inesperado: %s", type(error).__name__)
    return error_response(500, "unexpected", "Algo falló y no se guardó nada. Probá de nuevo.")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
