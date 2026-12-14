"""Endpoints de autenticación (registro, login JSON, token OAuth2 para Swagger y /me).

[AUTENTICACIÓN] Permite demostrar en vivo:
  1. Inicio de sesión exitoso -> retorna JWT válido.
  2. Acceso válido a ruta protegida (/api/auth/me, /api/products, /api/sales).
  3. Rechazo sin token válido -> HTTP 401 Unauthorized.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from app.core.config import settings
from app.core.security import get_current_user
from app.dependencies import get_auth_service
from app.schemas.auth import (
    KeycloakCallbackRequest,
    TokenResponse,
    UserLoginRequest,
    UserRegisterRequest,
    UserResponse,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["Autenticación"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar un nuevo usuario administrador",
)
def register(
    payload: UserRegisterRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> dict[str, Any]:
    return auth_service.register(
        email=payload.email, password=payload.password, role=payload.role
    )


@router.post(
    "/login",
    response_model=TokenResponse,
    summary="Iniciar sesión con correo y contraseña (JSON)",
)
def login(
    payload: UserLoginRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> dict[str, Any]:
    return auth_service.login(email=payload.email, password=payload.password)


@router.post(
    "/token",
    response_model=TokenResponse,
    summary="Iniciar sesión vía OAuth2 Form (botón Authorize de Swagger UI)",
)
def login_oauth2_form(
    form_data: OAuth2PasswordRequestForm = Depends(),
    auth_service: AuthService = Depends(get_auth_service),
) -> dict[str, Any]:
    return auth_service.login(email=form_data.username, password=form_data.password)


@router.get(
    "/providers",
    summary="Consultar configuración pública de proveedores de autenticación (Keycloak OIDC)",
)
def get_auth_providers() -> dict[str, Any]:
    return {
        "local_enabled": True,
        "keycloak_enabled": settings.keycloak_enabled,
        "keycloak_public_url": settings.keycloak_public_url,
        "keycloak_realm": settings.keycloak_realm,
        "keycloak_client_id": settings.keycloak_client_id,
    }


@router.post(
    "/keycloak/callback",
    response_model=TokenResponse,
    summary="Completar inicio de sesión federado con Keycloak (Authorization Code + PKCE)",
)
def keycloak_callback(
    payload: KeycloakCallbackRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> dict[str, Any]:
    return auth_service.login_with_keycloak_code(
        code=payload.code,
        redirect_uri=payload.redirect_uri,
        code_verifier=payload.code_verifier,
    )


@router.get(
    "/me",
    response_model=UserResponse,
    summary="Obtener perfil del usuario autenticado (ruta protegida con JWT)",
)
def get_me(current_user: dict[str, Any] = Depends(get_current_user)) -> dict[str, Any]:
    return current_user
