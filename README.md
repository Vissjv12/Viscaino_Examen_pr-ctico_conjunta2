# PaperBoost — Sistema de Gestión de Inventario y Ventas

Proyecto final Parcial 2 — **Arquitectura de Software / Aplicaciones Distribuidas**.

PaperBoost es un sistema cliente-servidor contenerizado diseñado para la administración sencilla de inventario, alertas de stock crítico y registro transaccional de ventas en pequeños negocios. Su arquitectura prioriza la demostración clara, documentada y verificable en vivo de los seis requisitos técnicos obligatorios: **SOLID**, **ACID**, **Manejo de Excepciones**, **Observabilidad (SigNoz)**, **Autenticación (Keycloak OIDC + JWT RS256)** y **Docker**.

---

## 1. Problemática que resuelve

Los pequeños negocios y papelerías suelen controlar su inventario de forma manual o en aplicaciones locales sin control transaccional, lo que provoca:
* Descuadres de stock cuando ocurren fallos a mitad de una venta o ventas simultáneas.
* Productos duplicados o con precios/stocks inconsistentes.
* Falta de control de acceso y ausencia de trazabilidad sobre errores o tiempos de respuesta.

**PaperBoost** resuelve esto mediante una API REST en **FastAPI + PostgreSQL** con transacciones ACID estrictas, protegida con **JWT**, instrumentada con **OpenTelemetry hacia SigNoz Self-Hosted**, y acompañada de una **UI Web en Docker/Nginx** (más el cliente móvil **Flutter** adaptado en `frontend/lib/`).

---

## 2. Requisitos Funcionales

| ID | Requisito Funcional | Endpoint / Componente |
| :--- | :--- | :--- |
| **RQF-001** | Permitir al administrador iniciar sesión con correo/contraseña local **o** mediante el botón federado **"Continuar con Keycloak"** (OAuth2 / OIDC + PKCE). | `POST /api/auth/login`, `POST /api/auth/keycloak/callback` |
| **RQF-002** | Proteger credenciales con `bcrypt` (login local) y validar tanto JWT locales (`HS256`) como tokens emitidos por **Keycloak (`RS256` vía JWKS)**. | `GET /api/auth/me` + `Depends(get_current_user)` |
| **RQF-007** | Registrar nuevos productos en el inventario. | `POST /api/products` |
| **RQF-008** | Validar campos obligatorios, precios/stock válidos y unicidad de SKU. | `ProductValidator` + `UNIQUE(sku)` |
| **RQF-011 / 012** | Consultar, buscar y filtrar el listado de productos del inventario. | `GET /api/products` |
| **RQF-013** | Modificar la información de un producto registrado. | `PUT /api/products/{product_id}` |
| **RQF-023 / 024** | Dar de baja lógica a un producto previa confirmación. | `DELETE /api/products/{product_id}` |
| **RQF-030** | Registrar ventas multi-ítem descontando stock de forma atómica y con bloqueo concurrente (ACID), aplicando estrategias de precio/descuento extensibles (SOLID). | `POST /api/sales` |
| **RQF-031** | Cancelar una venta restaurando el stock de todos sus ítems de forma atómica. | `POST /api/sales/{sale_id}/cancel` |
| **RQF-032** | Configurar y consultar alertas de stock crítico. | `GET/POST/DELETE /api/stock-alerts` |

---

## 3. Estructura del Proyecto y Mapa de Conceptos Técnicos

```text
.
├── docker-compose.yml                 # [DOCKER] Orquestación: PostgreSQL + Keycloak + FastAPI + Nginx UI
├── .env.example                       # Plantilla de puertos no estándar, Keycloak y SigNoz
├── keycloak/
│   └── realm-paperboost.json          # [AUTENTICACIÓN - Keycloak] Realm, cliente y usuario demo auto-importados
├── scripts/
│   └── test_system_acid.py            # Suite automatizada de pruebas (Auth, Excepciones, ACID, SOLID)
├── backend/
│   ├── Dockerfile                     # [DOCKER] Imagen Python 3.11-slim
│   ├── requirements.txt               # FastAPI, psycopg, bcrypt, python-jose, OpenTelemetry OTLP
│   └── app/
│       ├── main.py                    # Punto de entrada, CORS, lifespan, observabilidad y handlers
│       ├── dependencies.py            # [SOLID - D] Inyección de dependencias (FastAPI Depends)
│       ├── core/
│       │   ├── config.py              # [SOLID - S] Configuración centralizada por variables de entorno
│       │   ├── database.py            # [ACID - Consistencia/Durabilidad/Atomicidad] Esquema, CHECKs y seed
│       │   ├── exceptions.py          # [EXCEPCIONES] Jerarquía de dominio + handlers globales FastAPI
│       │   ├── observability.py       # [OBSERVABILIDAD - SigNoz] Logs, Metrics y Traces vía OTLP
│       │   └── security.py            # [AUTENTICACIÓN] bcrypt + JWT HS256 + OAuth2PasswordBearer
│       ├── domain/
│       │   ├── interfaces.py          # [SOLID - I, D] IProductReader, IProductWriter y repositorios ABC
│       │   └── pricing.py             # [SOLID - O, L] PricingStrategy, StandardTax, VolumeDiscount
│       ├── validators/
│       │   └── business_validators.py # [SOLID - S] Reglas puras de validación de SKU y ventas
│       ├── repositories/
│       │   ├── user_repository.py     # Implementación PostgreSQL de IUserRepository
│       │   ├── product_repository.py  # Implementación PostgreSQL de IProductReader + IProductWriter
│       │   ├── sale_repository.py     # [ACID - A, C, I, D] Transacción atómica + SELECT ... FOR UPDATE
│       │   └── stock_alert_repository.py
│       ├── services/
│       │   ├── auth_service.py        # [SOLID - S, D] + Spans/Métricas de autenticación
│       │   ├── product_service.py     # [SOLID - S, I, D] ProductQueryService vs ProductCommandService
│       │   ├── sale_service.py        # [SOLID - S, O, L, D] + Spans/Métricas de ventas y rollbacks
│       │   └── stock_alert_service.py
│       ├── schemas/                   # Modelos Pydantic de entrada/salida
│       └── routers/                   # Endpoints HTTP protegidos con JWT
└── frontend/
    ├── Dockerfile                     # [DOCKER] Imagen ultraligera Nginx (~20 MB) con proxy /api
    ├── nginx.conf                     # Reverse proxy `/api/*` -> `backend:8000`
    ├── web_ui/index.html              # UI Web lista para levantar en segundos en Docker
    └── lib/                           # Código Flutter móvil/web adaptado a HTTP + JWT
```

---

## 4. Instrucciones de Ejecución

### Requisitos previos
* **Docker Desktop** instalado y en ejecución.
* **SigNoz Self-Hosted** ejecutándose localmente (por defecto escucha OTLP gRPC en `localhost:4317`).
* *(Opcional)* Python 3.11+ para ejecutar el script de pruebas automatizadas.

### Paso 1: Configurar variables de entorno
Copia `.env.example` a `.env` (si no existe ya) y verifica los puertos no estándar:
```powershell
Copy-Item .env.example .env
```
Puertos configurados por defecto para evitar conflictos locales:
* **Frontend Web UI**: `http://localhost:3085`
* **Backend API / Swagger UI**: `http://localhost:8091/docs`
* **Keycloak Admin Console**: `http://localhost:8180` *(usuario/clave consola: `admin` / `admin`; realm `paperboost` auto-importado)*
* **PostgreSQL**: `localhost:5433`
* **SigNoz OTLP (host)**: `http://host.docker.internal:4317` *(si tu SigNoz local usa otro puerto, edita `OTEL_EXPORTER_OTLP_ENDPOINT` en `.env`)*.

### Paso 2: Levantar el sistema con Docker
```powershell
docker compose up -d --build
docker compose ps
```

### Paso 3: Acceder al sistema
* **Interfaz Web (PaperBoost UI)**: `http://localhost:3085`
* **Swagger UI (API Docs)**: `http://localhost:8091/docs`
* **Credenciales demo precargadas**: `admin@paperboost.com` / `admin123`

### Paso 4: Ejecutar pruebas automatizadas (Auth, Excepciones, ACID y SOLID)
```powershell
python scripts/test_system_acid.py
```

### Paso 5: Demostrar Durabilidad ACID en vivo
1. Registra un producto o una venta desde la UI (`http://localhost:3085`).
2. Reinicia el contenedor de base de datos:
   ```powershell
   docker compose restart db
   ```
3. Actualiza la UI y comprueba que los registros confirmados permanecen intactos gracias al volumen persistente `postgres_data`.

---

## 5. Guion sugerido para la defensa (15 minutos)

1. **Presentación (2 min)**: Problemática de PaperBoost y lista de requisitos funcionales (Sección 2).
2. **Levantamiento en vivo con Docker (2 min)**: Mostrar `docker-compose.yml` y `Dockerfile`, ejecutar `docker compose up -d --build` y `docker compose ps`.
3. **Demostración funcional (6 min)**:
   * **Autenticación (Keycloak)**: Mostrar la consola de Keycloak (`localhost:8180`, realm `paperboost`), iniciar sesión en la UI (`localhost:3085`) con `admin@paperboost.com` / `admin123`, y demostrar el rechazo `401 Unauthorized` sin token en Swagger (`localhost:8091/docs`) o mediante `python scripts/test_system_acid.py`.
   * **ACID + Excepciones**:
     * *Consistencia / Excepciones*: Intentar registrar un producto con SKU repetido `PAP-001` en la UI → error `409 Conflict` controlado.
     * *Atomicidad y Aislamiento*: Ejecutar `python scripts/test_system_acid.py` (o Swagger con `simulate_failure: true`) para demostrar el `ROLLBACK` total y 2 compras concurrentes sobre `PROD-0003` (`SELECT ... FOR UPDATE`: 1 `201 Created`, 1 `409 Insufficient Stock`, cero sobreventa).
     * *Durabilidad*: Ejecutar `docker compose restart db` y recargar la UI.
   * **Observabilidad (SigNoz)**: Abrir tu dashboard local de **SigNoz** filtrando por `paperboost-backend` y mostrar:
     * **Traces**: flujo completo `POST /api/sales` → `SaleService.create_sale` → queries SQL en PostgreSQL.
     * **Metrics**: `paperboost.sales.created`, `paperboost.sales.rollbacks`, `paperboost.auth.attempts`, `paperboost.errors.total`.
     * **Logs**: eventos estructurados con `trace_id` y `span_id`.
4. **Explicación del código fuente (5 min)**:
   * Recorrer los comentarios etiquetados `# [SOLID - S/O/L/I/D]`, `# [ACID - ...]`, `# [EXCEPCIONES]`, `# [AUTENTICACIÓN]` y `# [OBSERVABILIDAD - SigNoz]` en `backend/app/`.
