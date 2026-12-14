"""Servicios de productos separados en Consulta y Mantenimiento.

Tambien se cumple responsabilidad única (SRP) 
  - ProductQueryService solo atiende consultas del inventario (RQF-011, RQF-012).
  - ProductCommandService solo atiende registro, edición y baja lógica (RQF-007, 008, 013, 023).

Para cumplir el principio de segregación de interfaces (ISP), se definen dos interfaces separadas:
  - ProductQueryService recibe únicamente `IProductReader`; jamás tiene acceso
    a operaciones de escritura o eliminación.

En cuanto a Dependency Inversion (D), ambos servicios dependen de abstracciones (`IProductReader`, `IProductWriter`)
    inyectadas mediante el constructor.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any, Optional

from app.core.exceptions import ConflictError, NotFoundError
from app.domain.interfaces import IProductReader, IProductWriter
from app.schemas.product import ProductCreateRequest, ProductUpdateRequest
from app.validators.business_validators import ProductValidator

logger = logging.getLogger("paperboost.products")


class ProductQueryService:
    """Servicio exclusivo de lectura/consulta de inventario."""

    def __init__(self, product_reader: IProductReader) -> None:
        self._reader = product_reader

    def list_products(
        self,
        include_inactive: bool = False,
        search: Optional[str] = None,
        category: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        return self._reader.find_all(
            include_inactive=include_inactive,
            search=search,
            category=category,
        )

    def get_product_by_id(self, product_id: str) -> dict[str, Any]:
        product = self._reader.find_by_id(product_id)
        if not product:
            raise NotFoundError(
                f"No se encontró el producto con ID '{product_id}'.",
                details={"product_id": product_id},
            )
        return product


class ProductCommandService:
    """Servicio exclusivo de escritura (crear, editar, baja lógica)."""

    def __init__(
        self, product_reader: IProductReader, product_writer: IProductWriter
    ) -> None:
        self._reader = product_reader
        self._writer = product_writer

    def create_product(self, payload: ProductCreateRequest) -> dict[str, Any]:
        sku = ProductValidator.normalize_and_validate_sku(payload.sku)
        ProductValidator.validate_price_and_stock(payload.price, payload.stock)

        if self._reader.exists_by_sku(sku):
            raise ConflictError(
                f"Ya existe un producto registrado con el SKU '{sku}'.",
                details={"sku": sku},
            )

        product_data = {
            "id": f"PROD-{uuid.uuid4().hex[:8].upper()}",
            "sku": sku,
            "name": payload.name.strip(),
            "price": round(payload.price, 2),
            "stock": payload.stock,
            "category": payload.category.strip(),
            "location": payload.location.strip(),
            "status": "active",
        }
        created = self._writer.create(product_data)
        logger.info("Producto creado: %s (SKU: %s)", created["id"], created["sku"])
        return created

    def update_product(
        self, product_id: str, payload: ProductUpdateRequest
    ) -> dict[str, Any]:
        current = self._reader.find_by_id(product_id)
        if not current:
            raise NotFoundError(
                f"No se encontró el producto con ID '{product_id}'.",
                details={"product_id": product_id},
            )

        new_sku = (
            ProductValidator.normalize_and_validate_sku(payload.sku)
            if payload.sku is not None
            else current["sku"]
        )
        new_price = payload.price if payload.price is not None else current["price"]
        new_stock = payload.stock if payload.stock is not None else current["stock"]
        ProductValidator.validate_price_and_stock(new_price, new_stock)

        if self._reader.exists_by_sku(new_sku, excluding_product_id=product_id):
            raise ConflictError(
                f"El SKU '{new_sku}' ya pertenece a otro producto.",
                details={"sku": new_sku},
            )

        updated_data = {
            "sku": new_sku,
            "name": payload.name.strip() if payload.name is not None else current["name"],
            "price": round(new_price, 2),
            "stock": new_stock,
            "category": (
                payload.category.strip()
                if payload.category is not None
                else current["category"]
            ),
            "location": (
                payload.location.strip()
                if payload.location is not None
                else current["location"]
            ),
            "status": payload.status if payload.status is not None else current["status"],
        }
        updated = self._writer.update(product_id, updated_data)
        logger.info("Producto actualizado: %s (stock=%d)", updated["id"], updated["stock"])
        return updated

    def deactivate_product(self, product_id: str) -> dict[str, Any]:
        current = self._reader.find_by_id(product_id)
        if not current:
            raise NotFoundError(
                f"No se encontró el producto con ID '{product_id}'.",
                details={"product_id": product_id},
            )
        if current["status"] == "inactive":
            raise ConflictError(
                f"El producto '{product_id}' ya se encuentra dado de baja."
            )

        deactivated = self._writer.deactivate(product_id)
        logger.info("Baja lógica aplicada al producto: %s", product_id)
        return deactivated
