"""Servicio de ventas con transacciones ACID y estrategias de precios SOLID.

Respecto a ACID aqui se asegura que la creación de una venta y la actualización del stock de productos se realicen de manera atómica, consistente, aislada y duradera. Si ocurre algún error durante el proceso, se realiza un rollback para mantener la integridad de los datos.
En cuanto a solid:
Se tiene una sola responsabilidad que son las ventas
en caso de que se quiera cambiar la forma de calcular los precios, se puede cambiar la estrategia de precios sin afectar el resto del código.
Dependencia de abstracción ISaleRepository, lo que permite cambiar la implementación del repositorio sin afectar el servicio de ventas.
"""

from __future__ import annotations

import logging
from typing import Any

from app.core.exceptions import AppException, NotFoundError
from app.core.observability import record_sale_created, record_sale_rollback, tracer
from app.domain.interfaces import ISaleRepository
from app.schemas.sale import SaleCreateRequest
from app.validators.business_validators import SaleValidator

logger = logging.getLogger("paperboost.sales")


class SaleService:
    """Coordina la creación, consulta y cancelación transaccional de ventas."""

    def __init__(self, sale_repository: ISaleRepository) -> None:
        self._sale_repo = sale_repository

    def create_sale(self, payload: SaleCreateRequest) -> dict[str, Any]:
        # Aqui respecto a la observabilidad, se inicia un span de trazabilidad para la operación de creación de venta, que engloba la validación de los items, la preparación del encabezado de la venta y la ejecución de la transacción ACID en el repositorio. Se registran atributos relevantes como el número de items, método de pago, estrategia de precios y si se simula un fallo. En caso de error durante la transacción, se registra un rollback en los trazos y métricas.
        # que engloba la validación, la transacción ACID y los queries SQL hijos.
        with tracer.start_as_current_span("SaleService.create_sale") as span:
            span.set_attribute("sale.items_count", len(payload.items))
            span.set_attribute("sale.payment_method", payload.payment_method)
            span.set_attribute("sale.pricing_strategy", payload.pricing_strategy)
            span.set_attribute("acid.simulate_failure", payload.simulate_failure)

            SaleValidator.validate_items(payload.items)

            sale_header = {
                "payment_method": payload.payment_method,
                "observations": payload.observations.strip(),
                "customer_name": payload.customer_name.strip(),
                "customer_email": payload.customer_email.strip(),
                "pricing_strategy": payload.pricing_strategy,
            }
            items = [
                {"product_id": item.product_id, "quantity": item.quantity}
                for item in payload.items
            ]

            try:
                sale = self._sale_repo.create_sale_atomic(
                    sale_header=sale_header,
                    items=items,
                    simulate_failure=payload.simulate_failure,
                    hold_lock_seconds=payload.hold_lock_seconds,
                )
            except AppException as exc:
                # Aqui se registra un rollback en los trazos y métricas de observabilidad, indicando que la transacción de venta no se completó correctamente debido a un error de negocio o conflicto.
                span.set_attribute("acid.outcome", "rollback")
                span.set_attribute("acid.rollback_reason", exc.error_code)
                record_sale_rollback(reason=exc.error_code)
                raise

            span.set_attribute("acid.outcome", "commit")
            span.set_attribute("sale.id", sale["id"])
            span.set_attribute("sale.total", sale["total"])
            record_sale_created(
                total=sale["total"],
                strategy=sale["pricing_strategy"],
                payment_method=sale["payment_method"],
            )
            logger.info(
                "Venta confirmada (COMMIT ACID): %s | total=%.2f | estrategia=%s | alertas=%d",
                sale["sale_number"],
                sale["total"],
                sale["pricing_strategy"],
                len(sale.get("triggered_alerts", [])),
            )
            return sale

    def list_sales(self, include_cancelled: bool = False) -> list[dict[str, Any]]:
        return self._sale_repo.find_all(include_cancelled=include_cancelled)

    def get_sale(self, sale_id: str) -> dict[str, Any]:
        sale = self._sale_repo.find_by_id(sale_id)
        if not sale:
            raise NotFoundError(f"No se encontró la venta con ID '{sale_id}'.")
        return sale

    def cancel_sale(self, sale_id: str) -> dict[str, Any]:
        cancelled = self._sale_repo.cancel_sale_atomic(sale_id)
        logger.info("Venta cancelada y stock restaurado (COMMIT ACID): %s", sale_id)
        return cancelled
