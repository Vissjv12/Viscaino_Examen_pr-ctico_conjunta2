import logfire
import time
import json

logfire.configure(queue_name='pagos')


#@logfire.instrument('Procesar pago {pago_id}')
def procesar_pago(pago_id: str, monto: float):
    time.sleep(1)
    logfire.info('Pago aprobado', pedido_id-pedido_id, monto=monto)
    