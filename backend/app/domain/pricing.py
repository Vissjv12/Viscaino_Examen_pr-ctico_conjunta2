"""Estrategias de cálculo de totales, impuestos y descuentos para ventas.
Aqui se encuentra el principio Open/Closed de SOLID, ya que se pueden agregar nuevas estrategias de precios 
sin modificar el código existente de SaleService.

[SOLID - L] Liskov Substitution Principle (Principio de Sustitución de Liskov):
Cualquier subclase de PricingStrategy puede sustituir a la clase base sin romper
el contrato de `calculate(subtotal, total_units)`: siempre recibe valores >= 0,
nunca retorna montos negativos y garantiza que `total == subtotal - discount + tax`.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class PricingBreakdown:
    """Resultado inmutable del cálculo financiero de una venta."""

    subtotal: float
    discount_amount: float
    tax_amount: float
    total: float
    strategy_name: str


class PricingStrategy(ABC):
    """Contrato base para cualquier política de cálculo de ventas."""

    @abstractmethod
    def calculate(self, subtotal: float, total_units: int) -> PricingBreakdown:
        """Calcula subtotal, descuento, impuesto (IVA) y total final."""


class StandardTaxPricingStrategy(PricingStrategy):
    """Estrategia estándar de PaperBoost: 15% IVA sin descuento adicional.

    [SOLID - L] Cumple estrictamente el contrato de PricingStrategy.
    """

    def __init__(self, tax_rate: float = 0.15) -> None:
        self._tax_rate = tax_rate

    def calculate(self, subtotal: float, total_units: int) -> PricingBreakdown:
        clean_subtotal = round(max(subtotal, 0.0), 2)
        tax_amount = round(clean_subtotal * self._tax_rate, 2)
        total = round(clean_subtotal + tax_amount, 2)
        return PricingBreakdown(
            subtotal=clean_subtotal,
            discount_amount=0.0,
            tax_amount=tax_amount,
            total=total,
            strategy_name="standard_iva_15",
        )


class VolumeDiscountPricingStrategy(PricingStrategy):
    """Estrategia extensible: 10% de descuento cuando se venden 10+ unidades + 15% IVA.

    [SOLID - O] Nueva funcionalidad agregada por extensión sin modificar SaleService.
    [SOLID - L] Puede reemplazar a StandardTaxPricingStrategy de forma transparente.
    """

    def __init__(
        self,
        tax_rate: float = 0.15,
        min_units_for_discount: int = 10,
        discount_rate: float = 0.10,
    ) -> None:
        self._tax_rate = tax_rate
        self._min_units = min_units_for_discount
        self._discount_rate = discount_rate

    def calculate(self, subtotal: float, total_units: int) -> PricingBreakdown:
        clean_subtotal = round(max(subtotal, 0.0), 2)
        discount_amount = (
            round(clean_subtotal * self._discount_rate, 2)
            if total_units >= self._min_units
            else 0.0
        )
        taxable_base = round(max(clean_subtotal - discount_amount, 0.0), 2)
        tax_amount = round(taxable_base * self._tax_rate, 2)
        total = round(taxable_base + tax_amount, 2)
        return PricingBreakdown(
            subtotal=clean_subtotal,
            discount_amount=discount_amount,
            tax_amount=tax_amount,
            total=total,
            strategy_name="volume_discount_10",
        )


def resolve_pricing_strategy(strategy_key: str) -> PricingStrategy:
    """Fábrica simple para seleccionar la estrategia según clave de entrada."""
    strategies: dict[str, PricingStrategy] = {
        "standard": StandardTaxPricingStrategy(),
        "volume_discount": VolumeDiscountPricingStrategy(),
    }
    return strategies.get(strategy_key, StandardTaxPricingStrategy())
