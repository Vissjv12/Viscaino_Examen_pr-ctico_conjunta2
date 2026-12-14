"""Esquemas Pydantic para productos de PaperBoost (RQF-007, 008, 011, 013, 023)."""

from __future__ import annotations

from typing import Literal, Optional
from pydantic import BaseModel, Field


class ProductCreateRequest(BaseModel):
    sku: str = Field(..., min_length=2, max_length=50, description="Código SKU único del producto")
    name: str = Field(..., min_length=2, max_length=120, description="Nombre comercial del producto")
    price: float = Field(..., gt=0, description="Precio unitario mayor a 0")
    stock: int = Field(..., ge=0, description="Stock inicial mayor o igual a 0")
    category: str = Field(..., min_length=2, max_length=80, description="Categoría del producto")
    location: str = Field(..., min_length=1, max_length=80, description="Ubicación física en bodega/estante")

    model_config = {
        "json_schema_extra": {
            "example": {
                "sku": "PAP-001",
                "name": "Resma Papel Bond A4",
                "price": 4.50,
                "stock": 25,
                "category": "Papelería",
                "location": "Estante A-1",
            }
        }
    }


class ProductUpdateRequest(BaseModel):
    sku: Optional[str] = Field(None, min_length=2, max_length=50)
    name: Optional[str] = Field(None, min_length=2, max_length=120)
    price: Optional[float] = Field(None, gt=0)
    stock: Optional[int] = Field(None, ge=0)
    category: Optional[str] = Field(None, min_length=2, max_length=80)
    location: Optional[str] = Field(None, min_length=1, max_length=80)
    status: Optional[Literal["active", "inactive"]] = None


class ProductResponse(BaseModel):
    id: str
    sku: str
    name: str
    price: float
    stock: int
    category: str
    location: str
    status: Literal["active", "inactive"]
