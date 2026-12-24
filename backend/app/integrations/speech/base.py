from abc import ABC, abstractmethod


class SpeechError(Exception):
    """El servicio de voz no respondió."""

    def __init__(self, message: str = "", status: int | None = None) -> None:
        super().__init__(message)
        self.status = status


class SpeechProvider(ABC):
    @abstractmethod
    def transcribe(self, audio: bytes, mime_type: str) -> str:
        """Lo que se dijo en el audio, o vacío si no se entiende nada. Lanza SpeechError."""
