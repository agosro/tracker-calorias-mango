"""Quién está pidiendo. Solo entra la cuenta permitida (AD-4); en la demo, invitados."""

import os
from functools import lru_cache
from typing import Annotated
from uuid import UUID

import jwt
from fastapi import Depends, Header

from app.core.config import Settings, get_settings
from app.core.errors import AppError

# Sin correos permitidos no hay ingreso: la app corre solo en la computadora de Agostina
LOCAL_USER_ID = UUID("00000000-0000-0000-0000-000000000001")

NOT_SIGNED_IN = "Tenés que entrar con tu cuenta de Google."
NOT_ALLOWED = "Esta cuenta no tiene acceso."


@lru_cache
def signing_keys(supabase_url: str) -> jwt.PyJWKClient:
    """Las claves públicas con las que Supabase firma los ingresos."""
    return jwt.PyJWKClient(f"{supabase_url}/auth/v1/.well-known/jwks.json")


def get_current_user_id(
    settings: Annotated[Settings, Depends(get_settings)],
    authorization: Annotated[str, Header()] = "",
) -> UUID:
    if settings.demo:
        return guest_id(authorization, settings.supabase_url)
    allowed = {e.strip().lower() for e in settings.allowed_emails.split(",") if e.strip()}
    if not allowed:
        # Publicada en internet, sin lista no entra nadie
        if os.environ.get("VERCEL"):
            raise AppError("not_configured", NOT_ALLOWED, 403)
        return LOCAL_USER_ID
    claims = read_token(authorization.removeprefix("Bearer "), settings.supabase_url)
    # Solo vale el ingreso con Google: un registro con correo y contraseña no prueba nada
    with_google = "google" in claims.get("app_metadata", {}).get("providers", [])
    with_oauth = any(step.get("method") == "oauth" for step in claims.get("amr", []))
    if not (with_google and with_oauth and claims.get("email", "").lower() in allowed):
        raise AppError("not_allowed", NOT_ALLOWED, 403)
    return UUID(claims["sub"])


def guest_id(authorization: str, supabase_url: str) -> UUID:
    """Solo invitados anónimos: en la demo no entra ninguna cuenta de verdad."""
    claims = read_token(authorization.removeprefix("Bearer "), supabase_url)
    if claims.get("is_anonymous") is not True:
        raise AppError("not_allowed", NOT_ALLOWED, 403)
    return UUID(claims["sub"])


def read_token(token: str, supabase_url: str) -> dict:
    try:
        key = signing_keys(supabase_url).get_signing_key_from_jwt(token)
        return jwt.decode(
            token,
            key.key,
            algorithms=["ES256", "RS256"],
            audience="authenticated",
            issuer=f"{supabase_url}/auth/v1",
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWTError as error:
        raise AppError("not_signed_in", NOT_SIGNED_IN, 401) from error
