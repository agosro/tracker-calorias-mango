import pytest

from app.integrations.speech import get_speech
from app.integrations.speech.base import SpeechError, SpeechProvider
from app.main import app


class FakeSpeech(SpeechProvider):
    def __init__(self) -> None:
        self.text = "comí una banana"
        self.heard = []

    def transcribe(self, audio, mime_type):
        self.heard.append(mime_type)
        if self.text is None:
            raise SpeechError("caída")
        return self.text


@pytest.fixture
def speech(client):
    fake = FakeSpeech()
    app.dependency_overrides[get_speech] = lambda: fake
    return fake


def send(client, content_type="audio/webm;codecs=opus", audio=b"sonido"):
    return client.post(
        "/api/chat/transcriptions", content=audio, headers={"Content-Type": content_type}
    )


def test_returns_the_text_without_saving_anything(client, speech):
    assert send(client).json() == {"text": "comí una banana"}
    assert speech.heard == ["audio/webm"]
    assert (
        client.get("/api/chat/messages", params={"since": "2000-01-01T00:00:00-03:00"}).json() == []
    )


@pytest.mark.parametrize(
    ("content_type", "audio"), [("text/plain", b"x"), ("audio/webm", b"x" * 3_000_001)]
)
def test_rejects_what_is_not_a_short_recording(client, speech, content_type, audio):
    assert send(client, content_type, audio).status_code == 422
    assert speech.heard == []


@pytest.mark.parametrize(("text", "status"), [("", 422), (None, 503)])
def test_says_when_it_could_not_hear(client, speech, text, status):
    speech.text = text
    assert send(client).status_code == status
