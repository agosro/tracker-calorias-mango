from types import SimpleNamespace

from app.integrations.llm.gemini import LIMITS, GeminiProvider, without_limits
from app.modules.chat.interpretation import FoodPicks, SpokenMeal


def test_limits_are_not_sent_but_the_fields_are():
    schema = without_limits(SpokenMeal.model_json_schema())
    text = str(schema)
    assert not [limit for limit in LIMITS if limit in text]
    assert "state_quote" in schema["$defs"]["SpokenFood"]["properties"]


def test_the_retry_uses_the_fallback_model(monkeypatch):
    provider = GeminiProvider("clave-falsa", "principal", "respaldo")
    used = []

    def generate_content(model, contents, config):
        used.append(model)
        return SimpleNamespace(text="" if model == "principal" else '{"picks": []}')

    fake = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    monkeypatch.setattr(provider, "_client", fake)

    assert provider.generate("", "", FoodPicks) == FoodPicks(picks=[])
    assert used == ["principal", "respaldo"]
