"""Endpoints transaccionales de ventas (protegidos con JWT).

[ACID] Cada POST /api/sales y POST /api/sales/{sale_id}/cancel ejecuta una
transacción ACID completa en PostgreSQL (Atomicidad, Consistencia, Aislamiento
con SELECT ... FOR UPDATE y Durabilidad).
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, status

from app.core.security import get_current_user
from app.dependencies import get_sale_service
from app.schemas.sale import SaleCreateRequest, SaleResponse
from app.services.sale_service import SaleService

router = APIRouter(
    prefix="/api/sales",
    tags=["Ventas (Transacciones ACID)"],
    dependencies=[Depends(get_current_user)],
)


@router.get(
    "",
    response_model=list[SaleResponse],
    summary="Listar ventas registradas",
)
def list_sales(
    include_cancelled: bool = Query(default=True),
    sale_service: SaleService = Depends(get_sale_service),
) -> list[dict[str, Any]]:
    return sale_service.list_sales(include_cancelled=include_cancelled)


@router.get(
    "/{sale_id}",
    response_model=SaleResponse,
    summary="Consultar detalle de una venta",
)
def get_sale(
    sale_id: str,
    sale_service: SaleService = Depends(get_sale_service),
) -> dict[str, Any]:
    return sale_service.get_sale(sale_id)


@router.post(
    "",
    response_model=SaleResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Registrar venta atómica con descuento de stock (ACID)",
)
def create_sale(
    payload: SaleCreateRequest,
    sale_service: SaleService = Depends(get_sale_service),
) -> dict[str, Any]:
    return sale_service.create_sale(payload)


@router.post(
    "/{sale_id}/cancel",
    response_model=SaleResponse,
    summary="Cancelar venta y restaurar stock atómicamente (ACID)",
)
def cancel_sale(
    sale_id: str,
    sale_service: SaleService = Depends(get_sale_service),
) -> dict[str, Any]:
    return sale_service.cancel_sale(sale_id)
