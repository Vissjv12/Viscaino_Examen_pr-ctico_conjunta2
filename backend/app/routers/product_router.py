"""Endpoints CRUD de inventario de productos (protegidos con JWT).

[SOLID - S] Los routers únicamente traducen peticiones HTTP y delegan al servicio.
[SOLID - I / D] Las rutas GET inyectan `ProductQueryService` (solo lectura) y las
rutas POST/PUT/DELETE inyectan `ProductCommandService` (escritura).
"""

from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, Query, status

from app.core.security import get_current_user
from app.dependencies import get_product_command_service, get_product_query_service
from app.schemas.product import (
    ProductCreateRequest,
    ProductResponse,
    ProductUpdateRequest,
)
from app.services.product_service import ProductCommandService, ProductQueryService

router = APIRouter(
    prefix="/api/products",
    tags=["Productos (Inventario)"],
    dependencies=[Depends(get_current_user)],  # [AUTENTICACIÓN] Todas las rutas requieren JWT
)


@router.get(
    "",
    response_model=list[ProductResponse],
    summary="Listar productos del inventario (RQF-011 / RQF-012)",
)
def list_products(
    include_inactive: bool = Query(default=False),
    search: Optional[str] = Query(default=None, description="Filtrar por nombre o SKU"),
    category: Optional[str] = Query(default=None, description="Filtrar por categoría"),
    query_service: ProductQueryService = Depends(get_product_query_service),
) -> list[dict[str, Any]]:
    return query_service.list_products(
        include_inactive=include_inactive,
        search=search,
        category=category,
    )


@router.get(
    "/{product_id}",
    response_model=ProductResponse,
    summary="Obtener un producto por su ID",
)
def get_product(
    product_id: str,
    query_service: ProductQueryService = Depends(get_product_query_service),
) -> dict[str, Any]:
    return query_service.get_product_by_id(product_id)


@router.post(
    "",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar nuevo producto (RQF-007 / RQF-008)",
)
def create_product(
    payload: ProductCreateRequest,
    command_service: ProductCommandService = Depends(get_product_command_service),
) -> dict[str, Any]:
    return command_service.create_product(payload)


@router.put(
    "/{product_id}",
    response_model=ProductResponse,
    summary="Actualizar datos de un producto existente (RQF-013)",
)
def update_product(
    product_id: str,
    payload: ProductUpdateRequest,
    command_service: ProductCommandService = Depends(get_product_command_service),
) -> dict[str, Any]:
    return command_service.update_product(product_id, payload)


@router.delete(
    "/{product_id}",
    response_model=ProductResponse,
    summary="Dar de baja lógica a un producto (RQF-023)",
)
def deactivate_product(
    product_id: str,
    command_service: ProductCommandService = Depends(get_product_command_service),
) -> dict[str, Any]:
    return command_service.deactivate_product(product_id)
