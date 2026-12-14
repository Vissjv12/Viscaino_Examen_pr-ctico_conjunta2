"""mediante seguridad local y kecloak se adiminstran las sesiones, con contraseñas usando bcrypt y JWT encriptado
y junto con ello Keycloak igualmente validando las credenciales ya definidas
Responsabilidad unica: Este apartado se dedica unicamente a la seguridad de la aplicación, incluyendo la criptografía de contraseñas, el intercambio de códigos de autorización OIDC con Keycloak y la validación de tokens JWT.
"""

from __future__ import annotations

import json
import logging
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import bcrypt
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt

from app.core.config import settings
from app.core.exceptions import UnauthorizedError

logger = logging.getLogger("paperboost.security")

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/token", auto_error=False)

_jwks_cache: dict[str, Any] = {"keys": [], "fetched_at": 0.0}
_JWKS_TTL_SECONDS = 300.0


def _keycloak_base_realm_url() -> str:
    return f"{settings.keycloak_url.rstrip('/')}/realms/{settings.keycloak_realm}"


def _fetch_keycloak_jwks(force_refresh: bool = False) -> list[dict[str, Any]]:
    """Descarga y cachea las llaves públicas JWKS del realm de Keycloak."""
    now = time.time()
    if (
        not force_refresh
        and _jwks_cache["keys"]
        and (now - _jwks_cache["fetched_at"]) < _JWKS_TTL_SECONDS
    ):
        return _jwks_cache["keys"]

    certs_url = f"{_keycloak_base_realm_url()}/protocol/openid-connect/certs"
    try:
        with urllib.request.urlopen(certs_url, timeout=8) as resp:
            payload = json.loads(resp.read().decode("utf-8"))
            keys = payload.get("keys", [])
            _jwks_cache["keys"] = keys
            _jwks_cache["fetched_at"] = now
            return keys
    except Exception as exc:
        logger.error("No se pudo obtener JWKS desde Keycloak (%s): %s", certs_url, exc)
        raise UnauthorizedError(
            "No fue posible validar el token con el servidor Keycloak."
        ) from exc


def exchange_keycloak_authorization_code( #aqui se realiza el intercambio del authorization code por un JWT RS256, usando la URL de token de Keycloak y los parámetros necesarios
    code: str, redirect_uri: str, code_verifier: Optional[str] = None
) -> dict[str, Any]:
    """[AUTENTICACIÓN - Keycloak OIDC] Intercambia un authorization code (+ PKCE) por un JWT RS256."""
    token_url = f"{_keycloak_base_realm_url()}/protocol/openid-connect/token"
    payload: dict[str, str] = {
        "grant_type": "authorization_code",
        "client_id": settings.keycloak_client_id,
        "code": code,
        "redirect_uri": redirect_uri,
    }
    if code_verifier:
        payload["code_verifier"] = code_verifier

    req = urllib.request.Request(
        token_url,
        data=urllib.parse.urlencode(payload).encode("utf-8"),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as err:
        detail = err.read().decode("utf-8", errors="ignore")
        logger.warning("Keycloak rechazó el intercambio de código (%s): %s", err.code, detail)
        raise UnauthorizedError(
            "El código de autorización de Keycloak es inválido o expiró. Intenta nuevamente."
        ) from err
    except Exception as exc:
        logger.error("Error de conexión con Keycloak (%s): %s", token_url, exc)
        raise UnauthorizedError(
            "El servidor de autenticación Keycloak no está disponible en este momento."
        ) from exc


def hash_password(plain_password: str) -> str:
    #aqui se genera un hash seguro de la contraseña usando bcrypt y un salt aleatorio
    """Genera un hash seguro con bcrypt y salt aleatorio."""
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(plain_password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verifica una contraseña en texto plano contra su hash bcrypt."""
    return bcrypt.checkpw(
        plain_password.encode("utf-8"), hashed_password.encode("utf-8")
    )


def create_access_token(
    data: dict[str, Any], expires_delta: Optional[timedelta] = None
) -> str:
    """Firma y retorna un JWT HS256 para el inicio de sesión tradicional."""
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.jwt_expire_minutes)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(
        to_encode, settings.jwt_secret_key, algorithm=settings.jwt_algorithm
    )


def decode_access_token(token: str) -> dict[str, Any]:
    """[AUTENTICACIÓN] Verifica automáticamente tokens RS256 (Keycloak JWKS) o HS256 (Local)."""
    try:
        header = jwt.get_unverified_header(token)
        alg = header.get("alg", "")
    except JWTError as exc:
        raise UnauthorizedError("Token de autenticación malformado.") from exc

    # 1) Token emitido por Keycloak (firma asimétrica RS256 validada vía JWKS)
    if alg == "RS256":
        if not settings.keycloak_enabled:
            raise UnauthorizedError("La autenticación mediante Keycloak está deshabilitada.")
        try:
            kid = header.get("kid")
            keys = _fetch_keycloak_jwks()
            rsa_key = next((k for k in keys if k.get("kid") == kid), None)
            if rsa_key is None:
                keys = _fetch_keycloak_jwks(force_refresh=True)
                rsa_key = next((k for k in keys if k.get("kid") == kid), None)
            if rsa_key is None:
                raise UnauthorizedError("Llave pública de Keycloak no encontrada para este token.")

            payload = jwt.decode(
                token,
                rsa_key,
                algorithms=["RS256"],
                options={"verify_aud": False},
            )
            if not payload.get("sub"):
                raise UnauthorizedError("El token de Keycloak no contiene sujeto válido.")
            return payload
        except UnauthorizedError:
            raise
        except JWTError as exc:
            raise UnauthorizedError("Token de Keycloak inválido o expirado.") from exc

    # 2) Token emitido por el login tradicional (HS256)
    if alg == settings.jwt_algorithm:
        try:
            payload = jwt.decode(
                token, settings.jwt_secret_key, algorithms=[settings.jwt_algorithm]
            )
            if not payload.get("sub"):
                raise UnauthorizedError("El token JWT no contiene un sujeto válido.")
            return payload
        except JWTError as exc:
            raise UnauthorizedError("Token de autenticación inválido o expirado.") from exc

    raise UnauthorizedError("Algoritmo de firma de token no soportado.")


def get_current_user(token: Optional[str] = Depends(oauth2_scheme)) -> dict[str, Any]:
    """Dependencia de FastAPI que protege los endpoints privados.

    Aqui se valida el token JWT recibido en el encabezado Authorization y se extrae la información del usuario, incluyendo su rol. Si el token es inválido o no se proporciona, se lanza un error de autorización.
    """
    if not token:
        raise UnauthorizedError(
            "Acceso denegado: se requiere un token Bearer válido en el encabezado Authorization."
        )
    payload = decode_access_token(token)
    realm_roles = payload.get("realm_access", {}).get("roles", [])
    if "admin" in realm_roles:
        role = "Administrador"
    else:
        role = payload.get("role", "Usuario")

    return {
        "id": payload["sub"],
        "email": payload.get("email") or payload.get("preferred_username", ""),
        "role": role,
    }
