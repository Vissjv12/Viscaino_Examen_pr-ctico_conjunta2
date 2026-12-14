import time
import logfire

logfire.configure()

@logfire.instrument('Ejecutar función principal')
def my_function():
    time.sleep(1)
    logfire.info('Proceso de compra ejecutado')
@logfire.instrument('Ejecutar función secundaria')
def my_other_function():
    time.sleep(1)
    logfire.info('Proceso de pago ejecutado')

@logfire.instrument('Iniciar proceso')
def iniciar_proceso():
    my_function()
    my_other_function()
    logfire.info('Proceso finalizado')

iniciar_proceso()