"""Conexión a PostgreSQL, definición del esquema relacional y datos semilla.

[ACID - Consistencia]:
Las tablas definen restricciones estrictas directamente en PostgreSQL
(PRIMARY KEY, FOREIGN KEY, UNIQUE en SKU y email, CHECK en stock >= 0 y price > 0).
Incluso si un error de código intentara guardar un stock negativo, el motor de
base de datos rechaza la transacción preservando la integridad de los datos.

[ACID - Durabilidad]:
PostgreSQL confirma las transacciones mediante WAL (Write-Ahead Logging) en el
volumen persistente de Docker (`postgres_data`), garantizando que los cambios
confirmados sobrevivan a reinicios o caídas del contenedor.
"""

from __future__ import annotations

import logging
import time
from contextlib import contextmanager
from typing import Iterator

import bcrypt
import psycopg
from psycopg.rows import dict_row

from app.core.config import settings

logger = logging.getLogger("paperboost.database")


@contextmanager
def get_connection() -> Iterator[psycopg.Connection]:
    """Provee una conexión transaccional a PostgreSQL.

    [ACID - Atomicidad]:
    El gestor de contexto `with psycopg.connect(...) as conn:` inicia una
    transacción implícita:
      - Si el bloque termina sin errores, ejecuta COMMIT automáticamente.
      - Si ocurre cualquier excepción dentro del bloque, ejecuta ROLLBACK
        automáticamente deshaciendo TODOS los cambios parciales.
    """
    conn = psycopg.connect(settings.database_url, row_factory=dict_row)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_database(max_retries: int = 15, retry_delay: float = 2.0) -> None:
    """Espera a que PostgreSQL esté listo, crea tablas con constraints y carga datos iniciales."""
    last_error: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            with get_connection() as conn:
                _create_schema(conn)
                _seed_initial_data(conn)
            logger.info("Base de datos PostgreSQL inicializada correctamente.")
            return
        except psycopg.OperationalError as exc:
            last_error = exc
            logger.warning(
                "Esperando a PostgreSQL (intento %d/%d): %s",
                attempt,
                max_retries,
                exc,
            )
            time.sleep(retry_delay)

    raise RuntimeError(
        f"No se pudo conectar a PostgreSQL tras {max_retries} intentos."
    ) from last_error


def _create_schema(conn: psycopg.Connection) -> None:
    """Crea el esquema de tablas con restricciones de integridad [ACID - Consistencia]."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'Emprendedor',
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

        CREATE TABLE IF NOT EXISTS products (
            id TEXT PRIMARY KEY,
            sku TEXT NOT NULL UNIQUE,
            name TEXT NOT NULL,
            price NUMERIC(10, 2) NOT NULL CHECK (price > 0),
            stock INTEGER NOT NULL CHECK (stock >= 0),
            category TEXT NOT NULL,
            location TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'inactive')),
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

        CREATE TABLE IF NOT EXISTS sales (
            id TEXT PRIMARY KEY,
            sale_number TEXT NOT NULL UNIQUE,
            subtotal NUMERIC(10, 2) NOT NULL CHECK (subtotal >= 0),
            discount_amount NUMERIC(10, 2) NOT NULL DEFAULT 0 CHECK (discount_amount >= 0),
            tax_amount NUMERIC(10, 2) NOT NULL CHECK (tax_amount >= 0),
            total NUMERIC(10, 2) NOT NULL CHECK (total >= 0),
            payment_method TEXT NOT NULL CHECK (payment_method IN ('cash', 'card', 'transfer', 'other')),
            status TEXT NOT NULL DEFAULT 'completed' CHECK (status IN ('pending', 'completed', 'cancelled')),
            pricing_strategy TEXT NOT NULL DEFAULT 'standard_iva_15',
            observations TEXT NOT NULL DEFAULT '',
            customer_name TEXT NOT NULL DEFAULT '',
            customer_email TEXT NOT NULL DEFAULT '',
            created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
        );

        CREATE TABLE IF NOT EXISTS sale_items (
            id TEXT PRIMARY KEY,
            sale_id TEXT NOT NULL REFERENCES sales(id) ON DELETE CASCADE,
            product_id TEXT NOT NULL REFERENCES products(id),
            quantity INTEGER NOT NULL CHECK (quantity > 0),
            unit_price NUMERIC(10, 2) NOT NULL CHECK (unit_price > 0)
        );

        CREATE TABLE IF NOT EXISTS stock_alerts (
            id TEXT PRIMARY KEY,
            product_id TEXT NOT NULL UNIQUE REFERENCES products(id) ON DELETE CASCADE,
            minimum_quantity INTEGER NOT NULL CHECK (minimum_quantity >= 0),
            is_active BOOLEAN NOT NULL DEFAULT TRUE
        );
        """
    )


def _seed_initial_data(conn: psycopg.Connection) -> None:
    """Inserta usuario administrador y catálogo base solo si la BD está vacía."""
    user_count = conn.execute("SELECT COUNT(*) AS total FROM users").fetchone()["total"]
    if user_count == 0:
        hashed = bcrypt.hashpw(b"admin123", bcrypt.gensalt()).decode("utf-8")
        conn.execute(
            """
            INSERT INTO users (id, email, password_hash, role)
            VALUES (%s, %s, %s, %s)
            """,
            ("USER-0001", "admin@paperboost.com", hashed, "Administrador"),
        )
        logger.info("Usuario demo creado: admin@paperboost.com / admin123")

    product_count = conn.execute("SELECT COUNT(*) AS total FROM products").fetchone()["total"]
    if product_count == 0:
        initial_products = [
            ("PROD-0001", "PAP-001", "Resma Papel Bond A4", 4.50, 15, "Papelería", "Estante A-1", "active"),
            ("PROD-0002", "CUA-002", "Cuaderno Universitario 100 Hojas", 2.25, 10, "Cuadernos", "Estante A-2", "active"),
            ("PROD-0003", "BOL-003", "Caja Esferos Azul x12", 3.80, 5, "Escritura", "Estante B-1", "active"),
            ("PROD-0004", "CAR-004", "Carpeta Plástica Oficio", 1.20, 20, "Archivo", "Estante B-3", "active"),
        ]
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO products (id, sku, name, price, stock, category, location, status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                """,
                initial_products,
            )

        initial_alerts = [
            ("ALERT-0001", "PROD-0001", 5, True),
            ("ALERT-0002", "PROD-0003", 5, True),
        ]
        with conn.cursor() as cur:
            cur.executemany(
                """
                INSERT INTO stock_alerts (id, product_id, minimum_quantity, is_active)
                VALUES (%s, %s, %s, %s)
                """,
                initial_alerts,
            )
        logger.info("Catálogo inicial de PaperBoost cargado (4 productos, 2 alertas).")
