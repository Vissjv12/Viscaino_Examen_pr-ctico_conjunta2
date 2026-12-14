"""Script de pruebas automatizadas end-to-end para PaperBoost API.

Demuestra en vivo todos los escenarios técnicos obligatorios del examen:
  1. Autenticación (rechazo 401 sin token, login exitoso, acceso protegido).
  2. Manejo de excepciones y Consistencia ACID (SKU duplicado 409, recurso 404).
  3. Atomicidad ACID (ROLLBACK ante fallo simulado -> stock intacto).
  4. Estrategia SOLID O/L (venta con descuento por volumen + cancelación atómica).
  5. Aislamiento ACID (2 compras concurrentes sobre stock limitado con SELECT ... FOR UPDATE).
"""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

BASE_URL = os.getenv("PAPERBOOST_API_URL", "http://127.0.0.1:8091")


def request_json(
    method: str,
    path: str,
    body: dict | None = None,
    token: str | None = None,
) -> tuple[int, dict | list | None]:
    url = f"{BASE_URL}{path}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            raw = resp.read().decode("utf-8")
            return resp.status, json.loads(raw) if raw else None
    except urllib.error.HTTPError as err:
        raw = err.read().decode("utf-8")
        return err.code, json.loads(raw) if raw else None


def main() -> None:
    print(f"=== PRUEBAS END-TO-END PAPERBOOST API ({BASE_URL}) ===\n")

    # 1. Healthcheck (con reintento automático si el contenedor acaba de arrancar)
    code, data = 0, None
    for attempt in range(1, 11):
        try:
            code, data = request_json("GET", "/health")
            if code == 200:
                break
        except Exception:
            if attempt == 10:
                raise
            time.sleep(1.5)
    assert code == 200, f"Healthcheck falló: {code} {data}"
    print(f"[OK] 1. Healthcheck -> {code} {data}")

    # 2. Autenticación: rechazo sin token (401)
    code, data = request_json("GET", "/api/products")
    assert code == 401, f"Se esperaba 401 sin token, llegó {code}"
    print(f"[OK] 2. [AUTENTICACIÓN] Rechazo sin token -> {code} ({data['error_code']})")

    # 3. Autenticación: login exitoso -> JWT
    code, data = request_json(
        "POST",
        "/api/auth/login",
        {"email": "admin@paperboost.com", "password": "admin123"},
    )
    assert code == 200 and "access_token" in data, f"Login falló: {code} {data}"
    token = data["access_token"]
    print(f"[OK] 3. [AUTENTICACIÓN] Login exitoso -> {code} | usuario={data['user']['email']}")

    # 4. Acceso protegido con JWT válido
    code, products = request_json("GET", "/api/products", token=token)
    assert code == 200 and len(products) >= 4, f"Listado falló: {code}"
    print(f"[OK] 4. [AUTENTICACIÓN] Acceso protegido a /api/products -> {code} ({len(products)} productos)")

    # 5. Manejo de excepciones + Consistencia (SKU duplicado 409 y 404)
    code, dup = request_json(
        "POST",
        "/api/products",
        {
            "sku": "PAP-001",
            "name": "Producto Duplicado",
            "price": 5.0,
            "stock": 5,
            "category": "Papelería",
            "location": "A-1",
        },
        token=token,
    )
    assert code == 409 and dup["error_code"] == "CONFLICT_ERROR", f"Esperado 409, llegó {code} {dup}"
    print(f"[OK] 5. [EXCEPCIONES + ACID Consistencia] SKU duplicado rechazado -> {code} ({dup['message']})")

    code, nf = request_json("GET", "/api/products/PROD-INEXISTENTE", token=token)
    assert code == 404 and nf["error_code"] == "RESOURCE_NOT_FOUND"
    print(f"[OK] 6. [EXCEPCIONES] Producto inexistente -> {code} ({nf['error_code']})")

    # 6. ACID - Atomicidad (ROLLBACK ante fallo simulado)
    _, prod_before = request_json("GET", "/api/products/PROD-0001", token=token)
    stock_before = prod_before["stock"]
    code, fail_resp = request_json(
        "POST",
        "/api/sales",
        {
            "items": [{"product_id": "PROD-0001", "quantity": 3}],
            "payment_method": "cash",
            "simulate_failure": True,
        },
        token=token,
    )
    assert code == 500 and fail_resp["error_code"] == "SIMULATED_TRANSACTION_FAILURE"
    _, prod_after = request_json("GET", "/api/products/PROD-0001", token=token)
    assert prod_after["stock"] == stock_before, "El stock cambió pese al ROLLBACK!"
    print(
        f"[OK] 7. [ACID - Atomicidad] Fallo simulado -> {code} | "
        f"Stock PROD-0001 antes={stock_before}, después={prod_after['stock']} (ROLLBACK verificado)"
    )

    # 7. ACID - Aislamiento (2 compras concurrentes de 4 u. cuando PROD-0003 tiene stock=5)
    _, prod3 = request_json("GET", "/api/products/PROD-0003", token=token)
    initial_stock_p3 = prod3["stock"]
    assert initial_stock_p3 >= 4, "PROD-0003 requiere al menos 4 unidades para prueba de aislamiento"
    qty_concurrent = initial_stock_p3 - 1  # Dos compras simultáneas superan el stock disponible

    def attempt_concurrent_sale(buyer: str) -> tuple[str, int, dict]:
        status_code, resp = request_json(
            "POST",
            "/api/sales",
            {
                "items": [{"product_id": "PROD-0003", "quantity": qty_concurrent}],
                "payment_method": "card",
                "customer_name": buyer,
                "hold_lock_seconds": 1.0,
            },
            token=token,
        )
        return buyer, status_code, resp

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(attempt_concurrent_sale, "Comprador A")
        f2 = pool.submit(attempt_concurrent_sale, "Comprador B")
        results = [f1.result(), f2.result()]

    statuses = sorted([r[1] for r in results])
    assert statuses == [201, 409], f"Aislamiento falló: estados={statuses} | {results}"
    winner = next(r for r in results if r[1] == 201)
    loser = next(r for r in results if r[1] == 409)
    _, prod3_after = request_json("GET", "/api/products/PROD-0003", token=token)
    assert prod3_after["stock"] == initial_stock_p3 - qty_concurrent
    print(
        f"[OK] 8. [ACID - Aislamiento] Concurrencia sobre PROD-0003 (stock={initial_stock_p3}, "
        f"2 compras de {qty_concurrent} u.):\n"
        f"        -> {winner[0]}: 201 Created (COMMIT)\n"
        f"        -> {loser[0]}: 409 Conflict ({loser[2]['error_code']})\n"
        f"        -> Stock final={prod3_after['stock']} (cero sobreventa)"
    )

    # Restaurar stock cancelando la venta ganadora (prueba también cancelación ACID)
    code, cancel_resp = request_json(
        "POST", f"/api/sales/{winner[2]['id']}/cancel", token=token
    )
    assert code == 200 and cancel_resp["status"] == "cancelled"
    _, prod3_restored = request_json("GET", "/api/products/PROD-0003", token=token)
    assert prod3_restored["stock"] == initial_stock_p3
    print(
        f"[OK] 9. [ACID - Cancelación atómica] Venta cancelada -> "
        f"Stock PROD-0003 restaurado a {prod3_restored['stock']}"
    )

    # 8. SOLID O/L - Venta con estrategia extensible `volume_discount` (>= 10 unidades -> 10% desc.)
    code, vol_sale = request_json(
        "POST",
        "/api/sales",
        {
            "items": [{"product_id": "PROD-0004", "quantity": 10}],
            "payment_method": "transfer",
            "pricing_strategy": "volume_discount",
            "customer_name": "Demo SOLID O/L",
        },
        token=token,
    )
    assert code == 201 and vol_sale["discount_amount"] > 0, f"Estrategia descuento falló: {code} {vol_sale}"
    print(
        f"[OK] 10. [SOLID - O/L] Estrategia 'volume_discount' aplicada -> "
        f"subtotal={vol_sale['subtotal']}, descuento={vol_sale['discount_amount']}, total={vol_sale['total']}"
    )
    # Restaurar stock de PROD-0004
    request_json("POST", f"/api/sales/{vol_sale['id']}/cancel", token=token)

    print("\n=== TODAS LAS PRUEBAS PASARON EXITOSAMENTE ===")


if __name__ == "__main__":
    try:
        main()
    except AssertionError as exc:
        print(f"\n[ERROR] Prueba fallida: {exc}", file=sys.stderr)
        sys.exit(1)
