"""Servicio de autenticación dual: Local (bcrypt + JWT) y Keycloak (OIDC + PKCE).

[SOLID - S] Única responsabilidad: coordinar el inicio de sesión local, registro
y el intercambio OIDC con Keycloak.
[SOLID - D] Depende de la interfaz IUserRepository inyectada por constructor.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Optional

from app.core.exceptions import ConflictError, UnauthorizedError
from app.core.observability import record_auth_attempt, tracer
from app.core.security import (
    create_access_token,
    decode_access_token,
    exchange_keycloak_authorization_code,
    hash_password,
    verify_password,
)
from app.domain.interfaces import IUserRepository

logger = logging.getLogger("paperboost.auth")


class AuthService:
    """Gestiona inicio de sesión tradicional (correo/clave) y federado con Keycloak."""

    def __init__(self, user_repository: IUserRepository) -> None:
        # [SOLID - D] Inyección de abstracción, sin acoplamiento a PostgreSQL.
        self._user_repo = user_repository

    def register(self, email: str, password: str, role: str = "Emprendedor") -> dict[str, Any]:
        # [OBSERVABILIDAD - Traces] Span personalizado para auditar registros en SigNoz
        with tracer.start_as_current_span("AuthService.register") as span:
            normalized_email = email.strip().lower()
            span.set_attribute("auth.email", normalized_email)

            existing = self._user_repo.find_by_email(normalized_email)
            if existing:
                record_auth_attempt(action="register", success=False)
                raise ConflictError(
                    f"Ya existe una cuenta registrada con el correo '{normalized_email}'."
                )

            user_id = f"USER-{uuid.uuid4().hex[:8].upper()}"
            hashed = hash_password(password)
            created_user = self._user_repo.create_user(
                user_id=user_id,
                email=normalized_email,
                password_hash=hashed,
                role=role.strip() or "Emprendedor",
            )
            token = create_access_token(
                {"sub": created_user["id"], "email": created_user["email"], "role": created_user["role"]}
            )
            record_auth_attempt(action="register", success=True)
            logger.info("Usuario registrado exitosamente: %s (%s)", created_user["email"], created_user["id"])
            return {
                "access_token": token,
                "token_type": "bearer",
                "user": created_user,
            }

    def login(self, email: str, password: str) -> dict[str, Any]:
        """Inicio de sesión tradicional (correo y contraseña validados con bcrypt)."""
        with tracer.start_as_current_span("AuthService.login") as span:
            normalized_email = email.strip().lower()
            span.set_attribute("auth.email", normalized_email)
            span.set_attribute("auth.provider", "local")

            user = self._user_repo.find_by_email(normalized_email)
            if not user or not verify_password(password, user["password_hash"]):
                span.set_attribute("auth.success", False)
                record_auth_attempt(action="login_local", success=False)
                logger.warning("Intento de inicio de sesión local fallido para: %s", normalized_email)
                raise UnauthorizedError("Correo electrónico o contraseña incorrectos.")

            token = create_access_token(
                {"sub": user["id"], "email": user["email"], "role": user["role"]}
            )
            span.set_attribute("auth.success", True)
            record_auth_attempt(action="login_local", success=True)
            logger.info("Inicio de sesión local exitoso: %s", user["email"])
            return {
                "access_token": token,
                "token_type": "bearer",
                "user": {
                    "id": user["id"],
                    "email": user["email"],
                    "role": user["role"],
                },
            }

    def login_with_keycloak_code(
        self,
        code: str,
        redirect_uri: str,
        code_verifier: Optional[str] = None,
    ) -> dict[str, Any]:
        """[AUTENTICACIÓN - Keycloak OIDC] Completa el flujo 'Continuar con Keycloak'."""
        with tracer.start_as_current_span("AuthService.login_keycloak") as span:
            span.set_attribute("auth.provider", "keycloak_oidc")
            try:
                kc_tokens = exchange_keycloak_authorization_code(
                    code=code,
                    redirect_uri=redirect_uri,
                    code_verifier=code_verifier,
                )
                access_token = kc_tokens["access_token"]
                payload = decode_access_token(access_token)
            except UnauthorizedError:
                span.set_attribute("auth.success", False)
                record_auth_attempt(action="login_keycloak", success=False)
                raise

            realm_roles = payload.get("realm_access", {}).get("roles", [])
            role = "Administrador" if "admin" in realm_roles else "Usuario"
            user_info = {
                "id": payload["sub"],
                "email": payload.get("email") or payload.get("preferred_username", ""),
                "role": role,
            }
            span.set_attribute("auth.email", user_info["email"])
            span.set_attribute("auth.success", True)
            record_auth_attempt(action="login_keycloak", success=True)
            logger.info("Inicio de sesión federado vía Keycloak exitoso: %s", user_info["email"])
            return {
                "access_token": access_token,
                "token_type": "bearer",
                "user": user_info,
            }
