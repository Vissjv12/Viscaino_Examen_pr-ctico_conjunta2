"""Esquemas Pydantic para alertas de stock crítico."""

from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class StockAlertUpsertRequest(BaseModel):
    product_id: str = Field(..., description="ID del producto monitoreado")
    minimum_quantity: int = Field(..., ge=0, description="Umbral mínimo para disparar alerta")
    is_active: bool = Field(default=True)


class StockAlertResponse(BaseModel):
    id: str
    product_id: str
    minimum_quantity: int
    is_active: bool
    current_stock: Optional[int] = None
    product_name: Optional[str] = None
    is_critical: bool = False
