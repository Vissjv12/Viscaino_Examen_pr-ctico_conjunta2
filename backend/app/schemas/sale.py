"""Esquemas Pydantic para ventas e ítems de venta con soporte para pruebas ACID."""

from __future__ import annotations

from datetime import datetime
from typing import Literal, Optional
from pydantic import BaseModel, Field

from app.schemas.product import ProductResponse


class SaleItemCreateRequest(BaseModel):
    product_id: str = Field(..., description="ID del producto a vender")
    quantity: int = Field(..., gt=0, description="Cantidad de unidades a descontar del stock")


class SaleCreateRequest(BaseModel):
    items: list[SaleItemCreateRequest] = Field(..., min_length=1, description="Lista de productos de la venta")
    payment_method: Literal["cash", "card", "transfer", "other"] = Field(default="cash")
    observations: str = Field(default="", max_length=300)
    customer_name: str = Field(default="", max_length=120)
    customer_email: str = Field(default="", max_length=120)
    pricing_strategy: Literal["standard", "volume_discount"] = Field(
        default="standard",
        description="Estrategia de precios [SOLID - O/L]: 'standard' (15% IVA) o 'volume_discount' (10% desc. >= 10 u.)",
    )
    # Parámetros opcionales exclusivos para demostración controlada de ACID en vivo:
    simulate_failure: bool = Field(
        default=False,
        description="[Demo ACID - Atomicidad] Si es true, provoca un fallo tras descontar stock para verificar ROLLBACK.",
    )
    hold_lock_seconds: float = Field(
        default=0.0,
        ge=0.0,
        le=10.0,
        description="[Demo ACID - Aislamiento] Mantiene el bloqueo SELECT ... FOR UPDATE N segundos para probar concurrencia.",
    )

    model_config = {
        "json_schema_extra": {
            "example": {
                "items": [{"product_id": "PROD-0001", "quantity": 2}],
                "payment_method": "cash",
                "observations": "Venta en mostrador",
                "customer_name": "Cliente General",
                "customer_email": "cliente@correo.com",
                "pricing_strategy": "standard",
                "simulate_failure": False,
                "hold_lock_seconds": 0.0,
            }
        }
    }


class SaleItemResponse(BaseModel):
    id: str
    product: ProductResponse
    quantity: int
    unit_price: float
    subtotal: float


class SaleResponse(BaseModel):
    id: str
    sale_number: str
    items: list[SaleItemResponse]
    subtotal: float
    discount_amount: float = 0.0
    tax_amount: float
    total: float
    payment_method: Literal["cash", "card", "transfer", "other"]
    status: Literal["pending", "completed", "cancelled"]
    pricing_strategy: str = "standard_iva_15"
    created_at: datetime
    observations: str = ""
    customer_name: str = ""
    customer_email: str = ""
    triggered_alerts: list[dict] = Field(default_factory=list)
