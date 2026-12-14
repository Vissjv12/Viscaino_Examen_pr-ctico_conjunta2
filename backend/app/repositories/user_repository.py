"""Repositorio PostgreSQL para usuarios.

[SOLID - S] Única responsabilidad: persistencia y consulta de usuarios en PostgreSQL.
[SOLID - D] Implementa la abstracción IUserRepository.
"""

from __future__ import annotations

from typing import Any, Optional

from app.core.database import get_connection
from app.domain.interfaces import IUserRepository


class PostgresUserRepository(IUserRepository):
    """Implementación concreta de IUserRepository sobre PostgreSQL."""

    def find_by_email(self, email: str) -> Optional[dict[str, Any]]:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT id, email, password_hash, role FROM users WHERE LOWER(email) = LOWER(%s)",
                (email,),
            ).fetchone()
            return dict(row) if row else None

    def find_by_id(self, user_id: str) -> Optional[dict[str, Any]]:
        with get_connection() as conn:
            row = conn.execute(
                "SELECT id, email, password_hash, role FROM users WHERE id = %s",
                (user_id,),
            ).fetchone()
            return dict(row) if row else None

    def create_user(
        self,
        user_id: str,
        email: str,
        password_hash: str,
        role: str,
    ) -> dict[str, Any]:
        with get_connection() as conn:
            row = conn.execute(
                """
                INSERT INTO users (id, email, password_hash, role)
                VALUES (%s, %s, %s, %s)
                RETURNING id, email, role
                """,
                (user_id, email, password_hash, role),
            ).fetchone()
            return dict(row)
