import sqlite3
con = sqlite3.connect('banco.db')
#print(con.execute("SELECT * FROM cuentas").fetchall())

try:
    con.execute("UPDATE cuentas SET saldo = saldo - 100 WHERE nombre = 'Alice'")
    raise RuntimeError("Apagon")
    con.execute("UPDATE cuentas SET saldo = saldo + 100 WHERE nombre = 'Luis'")
    con.commit()
except Exception as e:
    con.rollback()
    print("Error: ", e)
    print("Error (se perdieron 50$):", con.execute("SELECT * FROM cuentas").fetchall())
    con.close()