import logging
from abc import ABC, abstractmethod

from pydantic import BaseModel, ValidationError

from app.integrations.llm.prompts import GUARD

logger = logging.getLogger(__name__)


class LLMError(Exception):
    """La IA no respondió o devolvió algo inválido."""

    def __init__(self, message: str = "", status: int | None = None) -> None:
        super().__init__(message)
        # El código HTTP del proveedor: 429 es límite de uso y 503, saturado
        self.status = status


class LLMProvider(ABC):
    def generate[T: BaseModel](self, instructions: str, content: str, schema: type[T]) -> T:
        """Devuelve una respuesta que cumple el esquema. Reintenta una sola vez."""
        statuses = []
        for is_retry in (False, True):
            try:
                answer = self._call(instructions + GUARD, content, schema, is_retry)
                return schema.model_validate_json(answer)
            except LLMError as error:
                statuses.append(error.status)
                logger.warning("Falló la IA: %s", error)
            except ValidationError:
                # Sin el detalle, que incluye lo que se comió
                logger.warning("Falló la IA: la respuesta no cumple el formato")
        # El límite pesa más que lo que haya fallado después: es lo que ella puede resolver
        status = 429 if 429 in statuses else statuses[-1] if statuses else None
        raise LLMError("La IA falló después de un reintento", status)

    @abstractmethod
    def _call(
        self, instructions: str, content: str, schema: type[BaseModel], is_retry: bool
    ) -> str:
        """Un pedido al proveedor. Devuelve JSON o lanza LLMError."""
