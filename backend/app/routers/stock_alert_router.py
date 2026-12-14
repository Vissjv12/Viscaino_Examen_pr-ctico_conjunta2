"""Endpoints de alertas de stock crítico (protegidos con JWT)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Response, status

from app.core.security import get_current_user
from app.dependencies import get_stock_alert_service
from app.schemas.stock_alert import StockAlertResponse, StockAlertUpsertRequest
from app.services.stock_alert_service import StockAlertService

router = APIRouter(
    prefix="/api/stock-alerts",
    tags=["Alertas de Stock"],
    dependencies=[Depends(get_current_user)],
)


@router.get(
    "",
    response_model=list[StockAlertResponse],
    summary="Listar alertas de stock configuradas (opcional: solo críticas)",
)
def list_alerts(
    only_critical: bool = Query(default=False),
    alert_service: StockAlertService = Depends(get_stock_alert_service),
) -> list[dict[str, Any]]:
    return alert_service.list_alerts(only_critical=only_critical)


@router.post(
    "",
    response_model=StockAlertResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Crear o actualizar umbral de alerta para un producto",
)
def upsert_alert(
    payload: StockAlertUpsertRequest,
    alert_service: StockAlertService = Depends(get_stock_alert_service),
) -> dict[str, Any]:
    return alert_service.upsert_alert(payload)


@router.delete(
    "/{alert_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Eliminar una alerta de stock",
)
def delete_alert(
    alert_id: str,
    alert_service: StockAlertService = Depends(get_stock_alert_service),
) -> Response:
    alert_service.delete_alert(alert_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
