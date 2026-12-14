"""Punto de entrada principal de la API REST de PaperBoost.

Configura:
  - Inicialización automática de PostgreSQL al arrancar (lifespan).
  - CORS para permitir peticiones desde la UI Flutter Web / móvil.
  - Manejadores globales de excepciones ([EXCEPCIONES]).
  - Registro de routers (Auth, Productos, Ventas ACID, Alertas de Stock).
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.core.database import init_database
from app.core.exceptions import register_exception_handlers
from app.core.observability import setup_observability
from app.routers import auth_router, product_router, sale_router, stock_alert_router


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Inicializa el esquema y datos semilla de PostgreSQL al levantar el contenedor."""
    init_database()
    yield


app = FastAPI(
    title=settings.app_name,
    description=(
        "Backend REST de PaperBoost para gestión de inventario, ventas transaccionales "
        "y alertas de stock. Implementa principios SOLID, propiedades ACID en PostgreSQL, "
        "autenticación JWT, manejo centralizado de excepciones y observabilidad con SigNoz."
    ),
    version=settings.app_version,
    lifespan=lifespan,
)

# [OBSERVABILIDAD - SigNoz] Inicializa Traces, Metrics y Logs vía OpenTelemetry OTLP
setup_observability(app)

# CORS habilitado para el cliente Flutter Web y desarrollo local
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# [EXCEPCIONES] Registro centralizado de handlers globales
register_exception_handlers(app)

# Registro de routers por dominio
app.include_router(auth_router.router)
app.include_router(product_router.router)
app.include_router(sale_router.router)
app.include_router(stock_alert_router.router)


@app.get("/health", tags=["Sistema"], summary="Verificar estado de salud de la API")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": settings.app_name, "version": settings.app_version}
