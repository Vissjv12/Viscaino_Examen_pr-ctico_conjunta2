# Demo de banco sin ACID

Aplicación educativa de escritorio hecha únicamente con la biblioteca estándar de Python y SQLite.

## Ejecutar

Desde esta carpeta:

```powershell
python app.py
```

## Qué observar

1. Al iniciar, Alice y Luis tienen $100 cada uno.
2. Deja activada la casilla **Simular fallo después del débito**.
3. Transfiere $40 de Alice a Luis.
4. Alice queda con $60, Luis sigue con $100 y el saldo total baja a $160.
5. Pulsa **Restablecer cuentas**, desactiva la casilla y repite. La operación termina, pero el código sigue confirmando débito y crédito por separado.

La implementación usa `isolation_level=None` y cierra la conexión después de cada `UPDATE`, por lo que no hay una transacción que garantice atomicidad. Es intencionalmente insegura y solo sirve para visualizar por qué ACID es necesario en un sistema bancario real.
