"""Configuración centralizada del backend de PaperBoost.

[SOLID - S] Single Responsibility Principle (Responsabilidad Única):
Este módulo tiene como única responsabilidad leer y exponer las variables de
entorno de la aplicación (BD, Keycloak OIDC, observabilidad SigNoz), evitando
que la configuración quede dispersa o quemada en los servicios o controladores.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    """Parámetros inmutables de configuración del sistema."""

    app_name: str = "PaperBoost API"
    app_version: str = "1.0.0"

    # Conexión a PostgreSQL (utilizada por la capa de datos)
    database_url: str = os.getenv(
        "DATABASE_URL",
        "postgresql://paperboost:paperboost_secret@localhost:5433/paperboost_db",
    )

    # [AUTENTICACIÓN - Keycloak OIDC] Proveedor de identidad centralizado
    keycloak_enabled: bool = os.getenv("KEYCLOAK_ENABLED", "true").lower() == "true"
    keycloak_url: str = os.getenv("KEYCLOAK_URL", "http://keycloak:8080")
    keycloak_public_url: str = os.getenv("KEYCLOAK_PUBLIC_URL", "http://localhost:8180")
    keycloak_realm: str = os.getenv("KEYCLOAK_REALM", "paperboost")
    keycloak_client_id: str = os.getenv("KEYCLOAK_CLIENT_ID", "paperboost-api")

    # Fallback local HS256 (solo si KEYCLOAK_ENABLED=false)
    jwt_secret_key: str = os.getenv(
        "JWT_SECRET_KEY",
        "paperboost-super-secret-key-cambiar-en-produccion",
    )
    jwt_algorithm: str = os.getenv("JWT_ALGORITHM", "HS256")
    jwt_expire_minutes: int = int(os.getenv("JWT_EXPIRE_MINUTES", "60"))

    # Configuración para observabilidad con SigNoz (OpenTelemetry OTLP)
    otel_service_name: str = os.getenv("OTEL_SERVICE_NAME", "paperboost-backend")
    otel_exporter_otlp_endpoint: str = os.getenv(
        "OTEL_EXPORTER_OTLP_ENDPOINT",
        "http://host.docker.internal:4317",
    )
    otel_enabled: bool = os.getenv("OTEL_ENABLED", "true").lower() == "true"


settings = Settings()
