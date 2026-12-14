"""Interfaces abstractas (contratos) de la capa de datos.

[SOLID - I] Interface Segregation Principle (Principio de Segregación de Interfaces):
En lugar de tener una única interfaz gigante para productos, segregamos las
operaciones en dos contratos pequeños y especializados:
  - IProductReader: solo operaciones de consulta (usada por ProductQueryService y StockAlertService).
  - IProductWriter: solo operaciones de escritura/modificación (usada por ProductCommandService y SaleService).
Así, los servicios de solo consulta no dependen de métodos de escritura que no usan.

[SOLID - D] Dependency Inversion Principle (Principio de Inversión de Dependencias):
Los módulos de alto nivel (Services) dependen de estas abstracciones (ABC) y NO de
las implementaciones concretas de PostgreSQL. Esto permite cambiar el motor de base
de datos o usar repositorios en memoria para pruebas sin modificar la lógica de negocio.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Optional


class IUserRepository(ABC):
    """Contrato de persistencia para usuarios del sistema."""

    @abstractmethod
    def find_by_email(self, email: str) -> Optional[dict[str, Any]]:
        """Busca un usuario por su correo electrónico."""

    @abstractmethod
    def find_by_id(self, user_id: str) -> Optional[dict[str, Any]]:
        """Busca un usuario por su identificador único."""

    @abstractmethod
    def create_user(
        self,
        user_id: str,
        email: str,
        password_hash: str,
        role: str,
    ) -> dict[str, Any]:
        """Persiste un nuevo usuario con contraseña ya hasheada."""


class IProductReader(ABC):
    """[SOLID - I] Interfaz segregada SOLO para lectura de productos."""

    @abstractmethod
    def find_all(
        self,
        include_inactive: bool = False,
        search: Optional[str] = None,
        category: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        """Retorna la lista de productos aplicando filtros opcionales."""

    @abstractmethod
    def find_by_id(self, product_id: str) -> Optional[dict[str, Any]]:
        """Retorna un producto por su ID o None si no existe."""

    @abstractmethod
    def find_by_sku(self, sku: str) -> Optional[dict[str, Any]]:
        """Retorna un producto por su SKU único o None si no existe."""

    @abstractmethod
    def exists_by_sku(
        self, sku: str, excluding_product_id: Optional[str] = None
    ) -> bool:
        """Verifica si ya existe otro producto registrado con el mismo SKU."""


class IProductWriter(ABC):
    """[SOLID - I] Interfaz segregada SOLO para escritura/mutación de productos."""

    @abstractmethod
    def create(self, product_data: dict[str, Any]) -> dict[str, Any]:
        """Registra un nuevo producto en la base de datos."""

    @abstractmethod
    def update(self, product_id: str, product_data: dict[str, Any]) -> dict[str, Any]:
        """Actualiza los datos de un producto existente."""

    @abstractmethod
    def deactivate(self, product_id: str) -> dict[str, Any]:
        """Realiza la baja lógica (status = 'inactive') de un producto (RQF-023)."""


class ISaleRepository(ABC):
    """Contrato transaccional para registro, consulta y cancelación de ventas."""

    @abstractmethod
    def create_sale_atomic(
        self,
        sale_header: dict[str, Any],
        items: list[dict[str, Any]],
        simulate_failure: bool = False,
        hold_lock_seconds: float = 0.0,
    ) -> dict[str, Any]:
        """Ejecuta una venta completa en una única transacción ACID."""

    @abstractmethod
    def cancel_sale_atomic(self, sale_id: str) -> dict[str, Any]:
        """Cancela una venta y restaura el stock en una única transacción ACID."""

    @abstractmethod
    def find_all(self, include_cancelled: bool = False) -> list[dict[str, Any]]:
        """Lista las ventas registradas junto con sus ítems."""

    @abstractmethod
    def find_by_id(self, sale_id: str) -> Optional[dict[str, Any]]:
        """Busca una venta específica con sus ítems."""


class IStockAlertRepository(ABC):
    """Contrato para la administración de alertas de stock crítico."""

    @abstractmethod
    def find_all(self, only_active: bool = True) -> list[dict[str, Any]]:
        """Lista las configuraciones de alerta de stock."""

    @abstractmethod
    def find_by_product_id(self, product_id: str) -> Optional[dict[str, Any]]:
        """Busca la alerta configurada para un producto específico."""

    @abstractmethod
    def upsert_alert(
        self, alert_id: str, product_id: str, minimum_quantity: int, is_active: bool = True
    ) -> dict[str, Any]:
        """Crea o actualiza la alerta de stock mínimo de un producto."""

    @abstractmethod
    def delete_alert(self, alert_id: str) -> bool:
        """Elimina una alerta configurada."""
