import time
import logfire

logfire.configure()

with logfire.span('Iniciando'):

    with logfire.span('Cargando datos'):
        time.sleep(1)
        logfire.info('Datos cargados')

    with logfire.span('Procesando datos'):
        time.sleep(1)
        logfire.info('Datos procesados')

    logfire.info('Proceso finalizado')