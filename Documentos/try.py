import logfire
logfire.configure()

divisiones = [(10, 2), (5, 0), (8, 4)]

with logfire.span('Iniciando proceso de divisiones'):
    for a, b in divisiones:
        try:
            resultado = a / b
            logfire.info('División exitosa: {a} / {b} = {resultado}', a=a, b=b, resultado=resultado)
        except ZeroDivisionError as e:
            logfire.error('Error de división por cero: {a} / {b}', a=a, b=b)
            logfire.exception(e)
        
