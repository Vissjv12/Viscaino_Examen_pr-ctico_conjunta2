"""Contenedor de inyección de dependencias para FastAPI.

[SOLID - D] Dependency Inversion Principle:
Este es el ÚNICO punto donde se instancian las clases concretas de PostgreSQL
(`Postgres*Repository`) y se inyectan como abstracciones (`I*Repository`,
`IProductReader`, `IProductWriter`) a los servicios de negocio.
"""

from __future__ import annotations

from app.repositories.product_repository import PostgresProductRepository
from app.repositories.sale_repository import PostgresSaleRepository
from app.repositories.stock_alert_repository import PostgresStockAlertRepository
from app.repositories.user_repository import PostgresUserRepository
from app.services.auth_service import AuthService
from app.services.product_service import ProductCommandService, ProductQueryService
from app.services.sale_service import SaleService
from app.services.stock_alert_service import StockAlertService


def get_auth_service() -> AuthService:
    return AuthService(user_repository=PostgresUserRepository())


def get_product_query_service() -> ProductQueryService:
    # [SOLID - I] Se pasa el repositorio como IProductReader (solo lectura).
    return ProductQueryService(product_reader=PostgresProductRepository())


def get_product_command_service() -> ProductCommandService:
    repo = PostgresProductRepository()
    return ProductCommandService(product_reader=repo, product_writer=repo)


def get_sale_service() -> SaleService:
    return SaleService(sale_repository=PostgresSaleRepository())


def get_stock_alert_service() -> StockAlertService:
    return StockAlertService(
        alert_repository=PostgresStockAlertRepository(),
        product_reader=PostgresProductRepository(),
    )
