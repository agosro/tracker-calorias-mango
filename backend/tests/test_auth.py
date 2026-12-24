from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import ec

from app.core import security
from app.core.config import Settings, get_settings
from app.core.security import get_current_user_id
from app.main import app

URL = "https://proyecto.supabase.co"
KEY = ec.generate_private_key(ec.SECP256R1())


class Keys:
    def get_signing_key_from_jwt(self, token):
        jwt.get_unverified_header(token)
        return type("Key", (), {"key": KEY.public_key()})


def token(**changes) -> str:
    claims = {
        "sub": str(uuid4()),
        "email": "ella@gmail.com",
        "aud": "authenticated",
        "iss": f"{URL}/auth/v1",
        "exp": datetime.now(UTC) + timedelta(hours=1),
        "app_metadata": {"providers": ["google"]},
        "amr": [{"method": "oauth"}],
        **changes,
    }
    return jwt.encode(claims, KEY, algorithm="ES256")


@pytest.fixture
def ask(client, monkeypatch):
    """Pide las preferencias con el ingreso real, con la lista puesta."""
    monkeypatch.setattr(security, "signing_keys", lambda _: Keys())
    del app.dependency_overrides[get_current_user_id]
    app.dependency_overrides[get_settings] = lambda: Settings(
        supabase_url=URL, allowed_emails="ella@gmail.com"
    )

    def _ask(value: str | None):
        headers = {"Authorization": f"Bearer {value}"} if value else {}
        return client.get("/api/profile/preferences", headers=headers).status_code

    return _ask


def test_the_allowed_account_gets_in(ask):
    assert ask(token()) == 200


def test_nobody_gets_in_without_a_valid_token(ask):
    assert ask(None) == 401
    assert ask("cualquier cosa") == 401
    assert ask(token(exp=datetime.now(UTC) - timedelta(minutes=1))) == 401
    assert ask(token(iss="https://otro.supabase.co/auth/v1")) == 401


@pytest.mark.parametrize(
    "wrong",
    [
        {"email": "otra@gmail.com"},
        # El mismo correo, registrado con contraseña en vez de Google
        {"app_metadata": {"providers": ["email"]}},
        {"amr": [{"method": "password"}]},
    ],
)
def test_other_accounts_are_rejected(ask, wrong):
    assert ask(token(**wrong)) == 403


def test_health_does_not_ask_who_you_are(ask, client):
    assert client.get("/health").status_code == 200
