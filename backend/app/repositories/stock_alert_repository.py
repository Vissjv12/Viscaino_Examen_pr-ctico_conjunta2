"""Repositorio PostgreSQL para alertas de stock crítico.

[SOLID - S] Única responsabilidad: persistencia y consulta de alertas de stock.
[SOLID - D] Implementa IStockAlertRepository.
"""

from __future__ import annotations

from typing import Any, Optional

from app.core.database import get_connection
from app.domain.interfaces import IStockAlertRepository


class PostgresStockAlertRepository(IStockAlertRepository):
    """Implementación PostgreSQL de IStockAlertRepository."""

    def find_all(self, only_active: bool = True) -> list[dict[str, Any]]:
        where_clause = "WHERE sa.is_active = TRUE" if only_active else ""
        query = f"""
            SELECT sa.id, sa.product_id, sa.minimum_quantity, sa.is_active,
                   p.stock AS current_stock, p.name AS product_name
            FROM stock_alerts sa
            JOIN products p ON p.id = sa.product_id
            {where_clause}
            ORDER BY sa.id ASC
        """
        with get_connection() as conn:
            rows = conn.execute(query).fetchall()
            return [
                {
                    "id": r["id"],
                    "product_id": r["product_id"],
                    "minimum_quantity": int(r["minimum_quantity"]),
                    "is_active": bool(r["is_active"]),
                    "current_stock": int(r["current_stock"]),
                    "product_name": r["product_name"],
                    "is_critical": bool(r["is_active"])
                    and int(r["current_stock"]) <= int(r["minimum_quantity"]),
                }
                for r in rows
            ]

    def find_by_product_id(self, product_id: str) -> Optional[dict[str, Any]]:
        with get_connection() as conn:
            row = conn.execute(
                """
                SELECT sa.id, sa.product_id, sa.minimum_quantity, sa.is_active,
                       p.stock AS current_stock, p.name AS product_name
                FROM stock_alerts sa
                JOIN products p ON p.id = sa.product_id
                WHERE sa.product_id = %s
                """,
                (product_id,),
            ).fetchone()
            if not row:
                return None
            return {
                "id": row["id"],
                "product_id": row["product_id"],
                "minimum_quantity": int(row["minimum_quantity"]),
                "is_active": bool(row["is_active"]),
                "current_stock": int(row["current_stock"]),
                "product_name": row["product_name"],
                "is_critical": bool(row["is_active"])
                and int(row["current_stock"]) <= int(row["minimum_quantity"]),
            }

    def upsert_alert(
        self,
        alert_id: str,
        product_id: str,
        minimum_quantity: int,
        is_active: bool = True,
    ) -> dict[str, Any]:
        with get_connection() as conn:
            conn.execute(
                """
                INSERT INTO stock_alerts (id, product_id, minimum_quantity, is_active)
                VALUES (%s, %s, %s, %s)
                ON CONFLICT (product_id) DO UPDATE
                SET minimum_quantity = EXCLUDED.minimum_quantity,
                    is_active = EXCLUDED.is_active
                """,
                (alert_id, product_id, minimum_quantity, is_active),
            )
        return self.find_by_product_id(product_id) or {}

    def delete_alert(self, alert_id: str) -> bool:
        with get_connection() as conn:
            cur = conn.execute("DELETE FROM stock_alerts WHERE id = %s", (alert_id,))
            return cur.rowcount > 0
