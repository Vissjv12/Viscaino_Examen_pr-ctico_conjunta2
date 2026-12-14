"""Manejo centralizado de excepciones del sistema PaperBoost.

[EXCEPCIONES] Manejo de Excepciones:
Define una jerarquía clara de excepciones de dominio y manejadores globales para
FastAPI. Esto garantiza que:
1. Cada error de negocio (stock insuficiente, SKU duplicado, recurso no encontrado,
   credenciales inválidas) retorne un código HTTP semántico y un JSON uniforme.
2. Errores inesperados (500) o fallos de integridad de base de datos se capturen,
   se registren en logs/trazas y NO filtren detalles internos ni stack traces al cliente.
"""

from __future__ import annotations

import logging
from typing import Any, Optional

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
import psycopg
from opentelemetry import trace

from app.core.observability import record_app_error

logger = logging.getLogger("paperboost.exceptions")


class AppException(Exception):
    """Excepción base de dominio de PaperBoost."""

    def __init__(
        self,
        message: str,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        error_code: str = "APP_ERROR",
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.error_code = error_code
        self.details = details or {}


class NotFoundError(AppException):
    """Se lanza cuando un recurso solicitado no existe (HTTP 404)."""

    def __init__(self, message: str, details: Optional[dict[str, Any]] = None) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="RESOURCE_NOT_FOUND",
            details=details,
        )


class ConflictError(AppException):
    """Se lanza ante conflictos de integridad o duplicidad, ej. SKU repetido (HTTP 409)."""

    def __init__(self, message: str, details: Optional[dict[str, Any]] = None) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_409_CONFLICT,
            error_code="CONFLICT_ERROR",
            details=details,
        )


class InsufficientStockError(AppException):
    """Se lanza cuando una venta solicita más unidades que el stock disponible (HTTP 409)."""

    def __init__(self, message: str, details: Optional[dict[str, Any]] = None) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_409_CONFLICT,
            error_code="INSUFFICIENT_STOCK",
            details=details,
        )


class BusinessValidationError(AppException):
    """Se lanza cuando fallan reglas de negocio (HTTP 422)."""

    def __init__(self, message: str, details: Optional[dict[str, Any]] = None) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code="BUSINESS_VALIDATION_ERROR",
            details=details,
        )


class UnauthorizedError(AppException):
    """Se lanza cuando la autenticación falla o falta un token válido (HTTP 401)."""

    def __init__(self, message: str = "No autenticado o token inválido.") -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code="UNAUTHORIZED",
        )


class SimulatedTransactionError(AppException):
    """Excepción controlada usada para demostrar ROLLBACK de Atomicidad ACID en vivo."""

    def __init__(
        self,
        message: str = "Fallo simulado a mitad de la transacción. ROLLBACK ejecutado.",
    ) -> None:
        super().__init__(
            message=message,
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            error_code="SIMULATED_TRANSACTION_FAILURE",
        )


def register_exception_handlers(app: FastAPI) -> None:
    """Registra manejadores globales en la instancia de FastAPI.

    [EXCEPCIONES] Todos los endpoints se benefician de respuestas de error uniformes
    sin duplicar bloques try/except repetitivos en cada router.
    """

    @app.exception_handler(AppException)
    async def handle_app_exception(request: Request, exc: AppException) -> JSONResponse:
        # [OBSERVABILIDAD - SigNoz] Registra métrica de error y evento en el span actual
        record_app_error(exc.error_code, exc.status_code)
        span = trace.get_current_span()
        if span and span.is_recording():
            span.set_attribute("error.code", exc.error_code)
            span.record_exception(exc)

        logger.warning(
            "Excepción de dominio [%s] en %s %s: %s",
            exc.error_code,
            request.method,
            request.url.path,
            exc.message,
        )
        headers = (
            {"WWW-Authenticate": "Bearer"}
            if exc.status_code == status.HTTP_401_UNAUTHORIZED
            else None
        )
        return JSONResponse(
            status_code=exc.status_code,
            headers=headers,
            content={
                "success": False,
                "error_code": exc.error_code,
                "message": exc.message,
                "details": exc.details,
                "path": request.url.path,
            },
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_exception(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        logger.warning(
            "Error de validación de entrada en %s %s: %s",
            request.method,
            request.url.path,
            exc.errors(),
        )
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={
                "success": False,
                "error_code": "REQUEST_VALIDATION_ERROR",
                "message": "Los datos enviados no cumplen el formato requerido.",
                "details": {"errors": exc.errors()},
                "path": request.url.path,
            },
        )

    @app.exception_handler(psycopg.errors.IntegrityError)
    async def handle_db_integrity_error(
        request: Request, exc: psycopg.errors.IntegrityError
    ) -> JSONResponse:
        # [ACID - Consistencia] + [EXCEPCIONES] + [OBSERVABILIDAD - SigNoz]:
        # Si alguna restricción CHECK o UNIQUE de PostgreSQL rechaza una operación,
        # registramos métrica/traza y devolvemos un 409 claro.
        record_app_error("DATABASE_INTEGRITY_ERROR", status.HTTP_409_CONFLICT)
        logger.error(
            "Violación de restricción de integridad en PostgreSQL (%s %s): %s",
            request.method,
            request.url.path,
            str(exc),
        )
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "success": False,
                "error_code": "DATABASE_INTEGRITY_ERROR",
                "message": "La operación viola una regla de integridad de la base de datos.",
                "details": {},
                "path": request.url.path,
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_exception(
        request: Request, exc: Exception
    ) -> JSONResponse:
        record_app_error("INTERNAL_SERVER_ERROR", status.HTTP_500_INTERNAL_SERVER_ERROR)
        logger.exception(
            "Error interno inesperado en %s %s", request.method, request.url.path
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "success": False,
                "error_code": "INTERNAL_SERVER_ERROR",
                "message": "Ocurrió un error interno inesperado en el servidor.",
                "details": {},
                "path": request.url.path,
            },
        )
