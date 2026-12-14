"""Configuración de los 3 pilares de Observabilidad con OpenTelemetry -> SigNoz.
Este es el codigo principal de observabilidad, que se encarga de inicializar y configurar los 3 pilares de observabilidad 
(trazas, métricas y logs) usando OpenTelemetry y exportando la telemetría a SigNoz Self-Hosted vía OTLP/gRPC.

Aqui se definen los contadores e histogramas de negocio, como ventas confirmadas, rollbacks, intentos de autenticación y errores de aplicación.
Tambien se define un filtro de logging para inyectar trace_id y span_id en cada registro de log, permitiendo correlacionar logs con trazas en SigNoz.

"""

from __future__ import annotations

import logging
from typing import Optional

from fastapi import FastAPI
from opentelemetry import metrics, trace
from opentelemetry._logs import set_logger_provider
from opentelemetry.exporter.otlp.proto.grpc._log_exporter import OTLPLogExporter
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.logging import LoggingInstrumentor
from opentelemetry.instrumentation.psycopg import PsycopgInstrumentor
from opentelemetry.sdk._logs import LoggerProvider, LoggingHandler
from opentelemetry.sdk._logs.export import BatchLogRecordProcessor
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor

from app.core.config import settings

logger = logging.getLogger("paperboost.observability")

# ------------------------------------------------------------------------------
# [OBSERVABILIDAD - Traces] Tracer global para spans personalizados de negocio
# ------------------------------------------------------------------------------
tracer = trace.get_tracer("paperboost.business")

# ------------------------------------------------------------------------------
# [OBSERVABILIDAD - Metrics] Instrumentos cuantitativos de negocio (se inicializan
# en `setup_observability` y se exportan periódicamente a SigNoz).
# ------------------------------------------------------------------------------
sales_created_counter: Optional[metrics.Counter] = None
sales_rollback_counter: Optional[metrics.Counter] = None
sales_amount_histogram: Optional[metrics.Histogram] = None
auth_attempts_counter: Optional[metrics.Counter] = None
app_errors_counter: Optional[metrics.Counter] = None


class _TraceContextFilter(logging.Filter):
    """Inyecta trace_id y span_id en cada registro de log para consola y SigNoz."""

    def filter(self, record: logging.LogRecord) -> bool:
        span = trace.get_current_span()
        ctx = span.get_span_context() if span else None
        if ctx and ctx.is_valid:
            record.otel_trace_id = format(ctx.trace_id, "032x")
            record.otel_span_id = format(ctx.span_id, "016x")
        else:
            record.otel_trace_id = "0" * 32
            record.otel_span_id = "0" * 16
        return True


def _configure_console_logging() -> None:
    """Configura el formato de logs locales con correlación de trace_id y span_id."""
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.INFO)

    if not root_logger.handlers:
        handler = logging.StreamHandler()
        root_logger.addHandler(handler)

    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | trace_id=%(otel_trace_id)s | "
        "span_id=%(otel_span_id)s | %(name)s | %(message)s"
    )
    trace_filter = _TraceContextFilter()
    for handler in root_logger.handlers:
        handler.addFilter(trace_filter)
        handler.setFormatter(formatter)


def _init_business_metrics() -> None:
    """Crea los contadores e histogramas de negocio de PaperBoost."""
    global sales_created_counter, sales_rollback_counter
    global sales_amount_histogram, auth_attempts_counter, app_errors_counter

    meter = metrics.get_meter("paperboost.metrics", version=settings.app_version)

    sales_created_counter = meter.create_counter(
        name="paperboost.sales.created",
        description="Cantidad total de ventas confirmadas (COMMIT ACID).",
        unit="1",
    )
    sales_rollback_counter = meter.create_counter(
        name="paperboost.sales.rollbacks",
        description="Cantidad de transacciones de venta revertidas (ROLLBACK ACID).",
        unit="1",
    )
    sales_amount_histogram = meter.create_histogram(
        name="paperboost.sales.amount",
        description="Distribución del monto total de las ventas confirmadas.",
        unit="USD",
    )
    auth_attempts_counter = meter.create_counter(
        name="paperboost.auth.attempts",
        description="Intentos de autenticación (exitosos y fallidos).",
        unit="1",
    )
    app_errors_counter = meter.create_counter(
        name="paperboost.errors.total",
        description="Cantidad total de errores controlados y no controlados por error_code.",
        unit="1",
    )


def setup_observability(app: FastAPI) -> None:
    """Inicializa Traces, Metrics y Logs vía OTLP apuntando a SigNoz Self-Hosted."""
    _configure_console_logging()

    if not settings.otel_enabled:
        _init_business_metrics()
        logger.info("Observabilidad OTLP desactivada (OTEL_ENABLED=false). Solo logs locales activos.")
        return

    resource = Resource.create(
        {
            "service.name": settings.otel_service_name,
            "service.version": settings.app_version,
            "deployment.environment": "local-docker",
        }
    )
    endpoint = settings.otel_exporter_otlp_endpoint

    # 1) [TRACES] Exportador OTLP/gRPC hacia SigNoz
    tracer_provider = TracerProvider(resource=resource)
    span_exporter = OTLPSpanExporter(endpoint=endpoint, insecure=True)
    tracer_provider.add_span_processor(BatchSpanProcessor(span_exporter))
    trace.set_tracer_provider(tracer_provider)

    # 2) [METRICS] Exportación periódica (cada 10s para demo rápida en vivo)
    metric_exporter = OTLPMetricExporter(endpoint=endpoint, insecure=True)
    metric_reader = PeriodicExportingMetricReader(
        exporter=metric_exporter,
        export_interval_millis=10_000,
    )
    meter_provider = MeterProvider(resource=resource, metric_readers=[metric_reader])
    metrics.set_meter_provider(meter_provider)
    _init_business_metrics()

    # 3) [LOGS] Exportador OTLP de logs correlacionados con trace_id
    logger_provider = LoggerProvider(resource=resource)
    set_logger_provider(logger_provider)
    log_exporter = OTLPLogExporter(endpoint=endpoint, insecure=True)
    logger_provider.add_log_record_processor(BatchLogRecordProcessor(log_exporter))
    otel_log_handler = LoggingHandler(level=logging.INFO, logger_provider=logger_provider)
    logging.getLogger().addHandler(otel_log_handler)
    # Evita que los reintentos internos del exportador OTLP generen bucles de logs
    otel_internal_logger = logging.getLogger("opentelemetry")
    otel_internal_logger.setLevel(logging.ERROR)
    otel_internal_logger.propagate = False

    # Instrumentación automática de FastAPI (HTTP), PostgreSQL (psycopg) y Logging
    FastAPIInstrumentor.instrument_app(app)
    PsycopgInstrumentor().instrument()
    LoggingInstrumentor().instrument(set_logging_format=False)

    logger.info(
        "[SigNoz] OpenTelemetry activo -> servicio=%s | endpoint=%s",
        settings.otel_service_name,
        endpoint,
    )


def record_sale_created(total: float, strategy: str, payment_method: str) -> None:
    """Registra métricas de negocio al confirmar una venta."""
    attrs = {"pricing_strategy": strategy, "payment_method": payment_method}
    if sales_created_counter:
        sales_created_counter.add(1, attributes=attrs)
    if sales_amount_histogram:
        sales_amount_histogram.record(total, attributes=attrs)


def record_sale_rollback(reason: str) -> None:
    """Registra métrica cuando una venta ejecuta ROLLBACK ACID."""
    if sales_rollback_counter:
        sales_rollback_counter.add(1, attributes={"reason": reason})


def record_auth_attempt(action: str, success: bool) -> None:
    """Registra métrica de autenticación (login/register exitoso o rechazado)."""
    if auth_attempts_counter:
        auth_attempts_counter.add(
            1, attributes={"action": action, "outcome": "success" if success else "failure"}
        )


def record_app_error(error_code: str, status_code: int) -> None:
    """Registra métrica de error por código de dominio y HTTP status."""
    if app_errors_counter:
        app_errors_counter.add(
            1, attributes={"error_code": error_code, "http_status": str(status_code)}
        )
