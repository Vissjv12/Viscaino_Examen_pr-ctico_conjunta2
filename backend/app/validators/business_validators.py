"""Validadores puros de reglas de negocio.

[SOLID - S] Single Responsibility Principle:
Separa las reglas de validación de dominio (formato de SKU, no repetición de
productos en una misma venta, límites de cantidad) de la lógica de coordinación
de los servicios y del acceso a base de datos.
"""

from __future__ import annotations

import re

from app.core.exceptions import BusinessValidationError
from app.schemas.sale import SaleItemCreateRequest

_SKU_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9\-_]{1,49}$")


class ProductValidator:
    """Valida reglas de negocio para creación y actualización de productos (RQF-008)."""

    @staticmethod
    def normalize_and_validate_sku(sku: str) -> str:
        normalized = sku.strip().upper()
        if not _SKU_PATTERN.match(normalized):
            raise BusinessValidationError(
                "El SKU debe tener entre 2 y 50 caracteres alfanuméricos (se permite '-' y '_').",
                details={"sku": sku},
            )
        return normalized

    @staticmethod
    def validate_price_and_stock(price: float, stock: int) -> None:
        if price <= 0:
            raise BusinessValidationError(
                "El precio unitario debe ser estrictamente mayor a 0.",
                details={"price": price},
            )
        if stock < 0:
            raise BusinessValidationError(
                "El stock disponible no puede ser negativo.",
                details={"stock": stock},
            )


class SaleValidator:
    """Valida reglas de negocio de una venta antes de iniciar la transacción SQL."""

    @staticmethod
    def validate_items(items: list[SaleItemCreateRequest]) -> None:
        if not items:
            raise BusinessValidationError("La venta debe incluir al menos un producto.")

        seen_ids: set[str] = set()
        for item in items:
            if item.quantity <= 0:
                raise BusinessValidationError(
                    "La cantidad de cada ítem debe ser mayor a cero.",
                    details={"product_id": item.product_id, "quantity": item.quantity},
                )
            if item.product_id in seen_ids:
                raise BusinessValidationError(
                    f"El producto '{item.product_id}' está repetido en los ítems de la venta. "
                    "Agrupa las cantidades en una sola línea.",
                    details={"product_id": item.product_id},
                )
            seen_ids.add(item.product_id)
