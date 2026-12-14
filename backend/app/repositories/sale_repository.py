"""Repositorio transaccional PostgreSQL para ventas (núcleo de demostración ACID).

Aquí se concentran las 4 propiedades ACID en operaciones reales de negocio:
  - [ACID - Atomicidad]: Crear venta + insertar ítems + descontar stock ocurren
    en una sola transacción. Ante cualquier error (stock insuficiente o fallo
    simulado), PostgreSQL ejecuta ROLLBACK y no deja cambios parciales.
  - [ACID - Consistencia]: Se validan reglas de negocio y se respaldan con
    constraints CHECK (stock >= 0) y llaves foráneas en PostgreSQL.
  - [ACID - Aislamiento]: Se utiliza bloqueo pesimista `SELECT ... FOR UPDATE`
    ordenado por product_id para serializar ventas concurrentes sobre el mismo
    producto, evitando condiciones de carrera (sobreventa) y deadlocks.
  - [ACID - Durabilidad]: Al ejecutar COMMIT en PostgreSQL con volumen Docker,
    la venta y el nuevo stock permanecen almacenados ante reinicios.
"""

from __future__ import annotations

import logging
import time
import uuid
from typing import Any, Optional

from app.core.database import get_connection
from app.core.exceptions import (
    ConflictError,
    InsufficientStockError,
    NotFoundError,
    SimulatedTransactionError,
)
from app.domain.interfaces import ISaleRepository
from app.domain.pricing import resolve_pricing_strategy

logger = logging.getLogger("paperboost.sales.acid")


class PostgresSaleRepository(ISaleRepository):
    """Implementación transaccional de ISaleRepository sobre PostgreSQL."""

    def create_sale_atomic(
        self,
        sale_header: dict[str, Any],
        items: list[dict[str, Any]],
        simulate_failure: bool = False,
        hold_lock_seconds: float = 0.0,
    ) -> dict[str, Any]:
        """Ejecuta el registro de venta completo dentro de una única transacción ACID."""
        # Ordenamos por product_id para adquirir bloqueos en orden determinístico y evitar deadlocks.
        sorted_items = sorted(items, key=lambda x: x["product_id"])
        pricing_strategy = resolve_pricing_strategy(
            sale_header.get("pricing_strategy", "standard")
        )

        # [ACID - Atomicidad]: Todo el bloque `with get_connection() as conn:` es UNA transacción.
        with get_connection() as conn:
            locked_products: dict[str, dict[str, Any]] = {}
            subtotal = 0.0
            total_units = 0

            # 1) [ACID - Aislamiento]: Bloqueo pesimista a nivel de fila (SELECT ... FOR UPDATE).
            #    Si dos transacciones intentan vender el mismo producto al mismo tiempo,
            #    la segunda espera hasta que la primera haga COMMIT o ROLLBACK.
            for item in sorted_items:
                row = conn.execute(
                    """
                    SELECT id, sku, name, price, stock, category, location, status
                    FROM products
                    WHERE id = %s
                    FOR UPDATE
                    """,
                    (item["product_id"],),
                ).fetchone()

                if not row:
                    raise NotFoundError(
                        f"El producto '{item['product_id']}' no existe.",
                        details={"product_id": item["product_id"]},
                    )
                if row["status"] != "active":
                    raise ConflictError(
                        f"El producto '{row['name']}' está inactivo y no puede venderse.",
                        details={"product_id": row["id"]},
                    )
                if int(row["stock"]) < int(item["quantity"]):
                    raise InsufficientStockError(
                        f"Stock insuficiente para '{row['name']}': disponible {row['stock']}, solicitado {item['quantity']}.",
                        details={
                            "product_id": row["id"],
                            "available_stock": int(row["stock"]),
                            "requested_quantity": int(item["quantity"]),
                        },
                    )

                locked_products[row["id"]] = dict(row)
                subtotal += float(row["price"]) * int(item["quantity"])
                total_units += int(item["quantity"])

            # Pausa opcional SOLO para la demostración en vivo de Aislamiento concurrente
            if hold_lock_seconds > 0:
                logger.info(
                    "[ACID - Aislamiento] Manteniendo bloqueo FOR UPDATE durante %.2fs...",
                    hold_lock_seconds,
                )
                time.sleep(hold_lock_seconds)

            # 2) Cálculo financiero usando [SOLID - O/L] PricingStrategy
            breakdown = pricing_strategy.calculate(subtotal=subtotal, total_units=total_units)

            # 3) Generar número correlativo de venta
            seq_row = conn.execute("SELECT COUNT(*) + 1 AS next_num FROM sales").fetchone()
            sale_number = f"VTA-{int(seq_row['next_num']):06d}-{uuid.uuid4().hex[:4].upper()}"
            sale_id = f"SALE-{uuid.uuid4().hex[:8].upper()}"

            # 4) Insertar cabecera de venta
            sale_row = conn.execute(
                """
                INSERT INTO sales (
                    id, sale_number, subtotal, discount_amount, tax_amount, total,
                    payment_method, status, pricing_strategy, observations,
                    customer_name, customer_email
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s, 'completed', %s, %s, %s, %s)
                RETURNING *
                """,
                (
                    sale_id,
                    sale_number,
                    breakdown.subtotal,
                    breakdown.discount_amount,
                    breakdown.tax_amount,
                    breakdown.total,
                    sale_header["payment_method"],
                    breakdown.strategy_name,
                    sale_header.get("observations", ""),
                    sale_header.get("customer_name", ""),
                    sale_header.get("customer_email", ""),
                ),
            ).fetchone()

            # 5) Insertar ítems y descontar stock de cada producto
            created_items: list[dict[str, Any]] = []
            triggered_alerts: list[dict[str, Any]] = []

            for item in sorted_items:
                prod = locked_products[item["product_id"]]
                qty = int(item["quantity"])
                unit_price = float(prod["price"])
                item_id = f"ITEM-{uuid.uuid4().hex[:8].upper()}"

                conn.execute(
                    """
                    INSERT INTO sale_items (id, sale_id, product_id, quantity, unit_price)
                    VALUES (%s, %s, %s, %s, %s)
                    """,
                    (item_id, sale_id, prod["id"], qty, unit_price),
                )

                updated_prod = conn.execute(
                    """
                    UPDATE products
                    SET stock = stock - %s
                    WHERE id = %s
                    RETURNING id, sku, name, price, stock, category, location, status
                    """,
                    (qty, prod["id"]),
                ).fetchone()

                # Evaluar alerta de stock crítico para este producto
                alert_row = conn.execute(
                    """
                    SELECT id, minimum_quantity, is_active
                    FROM stock_alerts
                    WHERE product_id = %s AND is_active = TRUE
                    """,
                    (prod["id"],),
                ).fetchone()
                if alert_row and int(updated_prod["stock"]) <= int(alert_row["minimum_quantity"]):
                    triggered_alerts.append(
                        {
                            "alert_id": alert_row["id"],
                            "product_id": prod["id"],
                            "product_name": prod["name"],
                            "current_stock": int(updated_prod["stock"]),
                            "minimum_quantity": int(alert_row["minimum_quantity"]),
                        }
                    )

                created_items.append(
                    {
                        "id": item_id,
                        "product": {
                            "id": updated_prod["id"],
                            "sku": updated_prod["sku"],
                            "name": updated_prod["name"],
                            "price": float(updated_prod["price"]),
                            "stock": int(updated_prod["stock"]),
                            "category": updated_prod["category"],
                            "location": updated_prod["location"],
                            "status": updated_prod["status"],
                        },
                        "quantity": qty,
                        "unit_price": unit_price,
                        "subtotal": round(qty * unit_price, 2),
                    }
                )

            # 6) [ACID - Atomicidad] Escenario de demostración controlada:
            #    Si `simulate_failure=True`, lanzamos excepción DESPUÉS de haber
            #    insertado la venta y descontado el stock. El `with get_connection()`
            #    ejecutará ROLLBACK y revertirá TODO (stock intacto, venta inexistente).
            if simulate_failure:
                logger.warning(
                    "[ACID - Atomicidad] Fallo simulado activado para %s. Ejecutando ROLLBACK...",
                    sale_id,
                )
                raise SimulatedTransactionError()

            # Al salir del bloque `with` sin excepciones se ejecuta COMMIT [ACID - Durabilidad].
            return self._format_sale(dict(sale_row), created_items, triggered_alerts)

    def cancel_sale_atomic(self, sale_id: str) -> dict[str, Any]:
        """Cancela una venta y restaura el stock de todos sus ítems de forma atómica."""
        with get_connection() as conn:
            sale_row = conn.execute(
                "SELECT * FROM sales WHERE id = %s FOR UPDATE", (sale_id,)
            ).fetchone()
            if not sale_row:
                raise NotFoundError(f"La venta '{sale_id}' no existe.")
            if sale_row["status"] == "cancelled":
                raise ConflictError(f"La venta '{sale_id}' ya se encuentra cancelada.")

            items = conn.execute(
                "SELECT product_id, quantity FROM sale_items WHERE sale_id = %s ORDER BY product_id",
                (sale_id,),
            ).fetchall()

            for item in items:
                conn.execute(
                    "UPDATE products SET stock = stock + %s WHERE id = %s",
                    (int(item["quantity"]), item["product_id"]),
                )

            updated_sale = conn.execute(
                "UPDATE sales SET status = 'cancelled' WHERE id = %s RETURNING *",
                (sale_id,),
            ).fetchone()

            sale_items = self._load_sale_items(conn, sale_id)
            return self._format_sale(dict(updated_sale), sale_items, [])

    def find_all(self, include_cancelled: bool = False) -> list[dict[str, Any]]:
        with get_connection() as conn:
            if include_cancelled:
                rows = conn.execute("SELECT * FROM sales ORDER BY created_at DESC").fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM sales WHERE status <> 'cancelled' ORDER BY created_at DESC"
                ).fetchall()

            return [
                self._format_sale(dict(r), self._load_sale_items(conn, r["id"]), [])
                for r in rows
            ]

    def find_by_id(self, sale_id: str) -> Optional[dict[str, Any]]:
        with get_connection() as conn:
            row = conn.execute("SELECT * FROM sales WHERE id = %s", (sale_id,)).fetchone()
            if not row:
                return None
            return self._format_sale(dict(row), self._load_sale_items(conn, sale_id), [])

    def _load_sale_items(self, conn: Any, sale_id: str) -> list[dict[str, Any]]:
        rows = conn.execute(
            """
            SELECT si.id AS item_id, si.quantity, si.unit_price,
                   p.id, p.sku, p.name, p.price, p.stock, p.category, p.location, p.status
            FROM sale_items si
            JOIN products p ON p.id = si.product_id
            WHERE si.sale_id = %s
            ORDER BY si.id ASC
            """,
            (sale_id,),
        ).fetchall()
        result: list[dict[str, Any]] = []
        for r in rows:
            qty = int(r["quantity"])
            unit_price = float(r["unit_price"])
            result.append(
                {
                    "id": r["item_id"],
                    "product": {
                        "id": r["id"],
                        "sku": r["sku"],
                        "name": r["name"],
                        "price": float(r["price"]),
                        "stock": int(r["stock"]),
                        "category": r["category"],
                        "location": r["location"],
                        "status": r["status"],
                    },
                    "quantity": qty,
                    "unit_price": unit_price,
                    "subtotal": round(qty * unit_price, 2),
                }
            )
        return result

    @staticmethod
    def _format_sale(
        sale_row: dict[str, Any],
        items: list[dict[str, Any]],
        triggered_alerts: list[dict[str, Any]],
    ) -> dict[str, Any]:
        return {
            "id": sale_row["id"],
            "sale_number": sale_row["sale_number"],
            "items": items,
            "subtotal": float(sale_row["subtotal"]),
            "discount_amount": float(sale_row["discount_amount"]),
            "tax_amount": float(sale_row["tax_amount"]),
            "total": float(sale_row["total"]),
            "payment_method": sale_row["payment_method"],
            "status": sale_row["status"],
            "pricing_strategy": sale_row["pricing_strategy"],
            "created_at": sale_row["created_at"],
            "observations": sale_row["observations"],
            "customer_name": sale_row["customer_name"],
            "customer_email": sale_row["customer_email"],
            "triggered_alerts": triggered_alerts,
        }
