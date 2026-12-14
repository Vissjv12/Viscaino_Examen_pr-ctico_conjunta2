import logfire
import time
import json

logfire.configure(service_name='pedidos')

@logfire.instrument('Crear pedido {pedido_id}')
def crear_pedido(pedido_id: str, monto: float):
      logfire.info('Creando pedido {pedido_id} con monto {monto}', pedido_id=pedido_id, monto=monto)
      time.sleep(1)
      logfire.info('Pedido {pedido_id} creado', pedido_id=pedido_id)

      contexto_traza = get_context()

      mensaje = {
            'pedido_id': pedido_id,
            'monto': monto,
            'contexto_traza': contexto_traza
        }
      with open('pedido.json', 'w', encoding='utf-8') as archivo:
            json.dump(mensaje, archivo, ensure_ascii=False, indent=4)
      logfire.info('Mensaje de pedido enviado a la cola', pedido_id=pedido_id)
crear_pedido('12345', 250.0)