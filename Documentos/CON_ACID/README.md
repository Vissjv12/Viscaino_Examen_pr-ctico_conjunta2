# Demo de banco con ACID

Aplicacion educativa de escritorio hecha con la biblioteca estandar de Python y SQLite.

## Ejecutar

Desde esta carpeta:

```powershell
python app.py
```

## Que observar

1. Al iniciar, Alice y Luis tienen $100 cada uno.
2. Deja activada la casilla **Simular fallo despues del debito**.
3. Transfiere $40 de Alice a Luis.
4. El fallo ocurre dentro de la transaccion. SQLite ejecuta `ROLLBACK`, por lo que Alice y Luis conservan $100 y el saldo total sigue siendo $200.
5. Pulsa **Restablecer cuentas**, desactiva la casilla y repite. El registro muestra `COMMIT` cuando debito y credito terminan correctamente.

La transferencia utiliza un unico contexto `with sqlite3.connect(...) as con:`. Las dos operaciones `UPDATE` se confirman juntas, o se revierten juntas si ocurre una excepcion. La tabla tambien impone `CHECK(saldo >= 0)` como una restriccion de integridad.
