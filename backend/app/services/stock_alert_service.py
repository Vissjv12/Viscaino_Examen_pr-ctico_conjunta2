"""Servicio de alertas de stock crítico.

[SOLID - I] Solo depende de IProductReader (no necesita escribir productos).
[SOLID - D] Depende de las interfaces IStockAlertRepository e IProductReader.
"""

from __future__ import annotations

import uuid
from typing import Any

from app.core.exceptions import NotFoundError
from app.domain.interfaces import IProductReader, IStockAlertRepository
from app.schemas.stock_alert import StockAlertUpsertRequest


class StockAlertService:
    """Gestiona umbrales de stock mínimo y consulta alertas críticas activas."""

    def __init__(
        self,
        alert_repository: IStockAlertRepository,
        product_reader: IProductReader,
    ) -> None:
        self._alert_repo = alert_repository
        self._product_reader = product_reader

    def list_alerts(self, only_critical: bool = False) -> list[dict[str, Any]]:
        alerts = self._alert_repo.find_all(only_active=True)
        if only_critical:
            return [a for a in alerts if a["is_critical"]]
        return alerts

    def upsert_alert(self, payload: StockAlertUpsertRequest) -> dict[str, Any]:
        product = self._product_reader.find_by_id(payload.product_id)
        if not product:
            raise NotFoundError(
                f"No se puede crear alerta: el producto '{payload.product_id}' no existe."
            )

        existing = self._alert_repo.find_by_product_id(payload.product_id)
        alert_id = existing["id"] if existing else f"ALERT-{uuid.uuid4().hex[:8].upper()}"
        return self._alert_repo.upsert_alert(
            alert_id=alert_id,
            product_id=payload.product_id,
            minimum_quantity=payload.minimum_quantity,
            is_active=payload.is_active,
        )

    def delete_alert(self, alert_id: str) -> None:
        deleted = self._alert_repo.delete_alert(alert_id)
        if not deleted:
            raise NotFoundError(f"No se encontró la alerta '{alert_id}'.")
