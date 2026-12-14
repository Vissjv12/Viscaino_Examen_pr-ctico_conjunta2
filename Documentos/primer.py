import logfire

logfire.configure()

usuario = "Jorydy"
saldo = 1000
costo_producto = 200   

logfire.info(
    'Intento de compra de {usuario}',
    usuario=usuario,
    saldo=saldo,
    costo_producto=costo_producto
)

logfire.trace('Trace')