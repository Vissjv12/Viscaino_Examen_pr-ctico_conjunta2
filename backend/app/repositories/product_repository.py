"""Repositorio PostgreSQL para productos de inventario.

[SOLID - I] Implementa las interfaces segregadas IProductReader e IProductWriter.
[SOLID - L] Puede sustituir a cualquier implementación de IProductReader / IProductWriter.
[SOLID - D] Los servicios nunca importan esta clase directamente; reciben la interfaz.
"""

from __future__ import annotations

from typing import Any, Optional

from app.core.database import get_connection
from app.domain.interfaces import IProductReader, IProductWriter


def _serialize_product(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "sku": row["sku"],
        "name": row["name"],
        "price": float(row["price"]),
        "stock": int(row["stock"]),
        "category": row["category"],
        "location": row["location"],
        "status": row["status"],
    }


class PostgresProductRepository(IProductReader, IProductWriter):
    """Implementación PostgreSQL del repositorio de productos."""

    def find_all(
        self,
        include_inactive: bool = False,
        search: Optional[str] = None,
        category: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []

        if not include_inactive:
            clauses.append("status = 'active'")
        if search:
            clauses.append("(LOWER(name) LIKE %s OR LOWER(sku) LIKE %s)")
            pattern = f"%{search.strip().lower()}%"
            params.extend([pattern, pattern])
        if category:
            clauses.append("LOWER(category) = LOWER(%s)")
            params.append(category.strip())

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        query = (
            "SELECT id, sku, name, price, stock, category, location, status "
            f"FROM products {where_sql} ORDER BY id ASC"
        )
        with get_connection() as conn:
            rows = conn.execute(query, params).fetchall()
            return [_serialize_product(dict(r)) for r in rows]

    def find_by_id(self, product_id: str) -> Optional[dict[str, Any]]:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT id, sku, name, price, stock, category, location, status "
                "FROM products WHERE id = %s",
                (product_id,),
            ).fetchone()
            return _serialize_product(dict(row)) if row else None

    def find_by_sku(self, sku: str) -> Optional[dict[str, Any]]:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT id, sku, name, price, stock, category, location, status "
                "FROM products WHERE UPPER(sku) = UPPER(%s)",
                (sku,),
            ).fetchone()
            return _serialize_product(dict(row)) if row else None

    def exists_by_sku(
        self, sku: str, excluding_product_id: Optional[str] = None
    ) -> bool:
        with get_connection() as conn:
            if excluding_product_id:
                row = conn.execute(
                    "SELECT 1 FROM products WHERE UPPER(sku) = UPPER(%s) AND id <> %s LIMIT 1",
                    (sku, excluding_product_id),
                ).fetchone()
            else:
                row = conn.execute(
                    "SELECT 1 FROM products WHERE UPPER(sku) = UPPER(%s) LIMIT 1",
                    (sku,),
                ).fetchone()
            return row is not None

    def create(self, product_data: dict[str, Any]) -> dict[str, Any]:
        with get_connection() as conn:
            row = conn.execute(
                """
                INSERT INTO products (id, sku, name, price, stock, category, location, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id, sku, name, price, stock, category, location, status
                """,
                (
                    product_data["id"],
                    product_data["sku"],
                    product_data["name"],
                    product_data["price"],
                    product_data["stock"],
                    product_data["category"],
                    product_data["location"],
                    product_data.get("status", "active"),
                ),
            ).fetchone()
            return _serialize_product(dict(row))

    def update(self, product_id: str, product_data: dict[str, Any]) -> dict[str, Any]:
        with get_connection() as conn:
            row = conn.execute(
                """
                UPDATE products
                SET sku = %s,
                    name = %s,
                    price = %s,
                    stock = %s,
                    category = %s,
                    location = %s,
                    status = %s
                WHERE id = %s
                RETURNING id, sku, name, price, stock, category, location, status
                """,
                (
                    product_data["sku"],
                    product_data["name"],
                    product_data["price"],
                    product_data["stock"],
                    product_data["category"],
                    product_data["location"],
                    product_data["status"],
                    product_id,
                ),
            ).fetchone()
            return _serialize_product(dict(row))

    def deactivate(self, product_id: str) -> dict[str, Any]:
        with get_connection() as conn:
            row = conn.execute(
                """
                UPDATE products
                SET status = 'inactive'
                WHERE id = %s
                RETURNING id, sku, name, price, stock, category, location, status
                """,
                (product_id,),
            ).fetchone()
            return _serialize_product(dict(row))
