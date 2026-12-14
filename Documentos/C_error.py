import sqlite3
con = sqlite3.connect('banco.db')
con.execute("DROP TABLE IF EXISTS cuentas")
con.execute('''CREATE TABLE cuentas (
               nombre TEXT PRIMARY KEY,
               saldo INTEGER CHECK(saldo >= 0))''')
try:
    con.execute("UPDATE cuentas SET saldo = -500 WHERE nombre = 'Alice'")
    con.execute("UPDATE cuentas SET saldo = saldo + 500 WHERE nombre = 'Luis'")
    con.commit()
    #print("ERROR (saldo negativo permitido):", con.execute("SELECT * FROM cuentas").fetchall())
except sqlite3.IntegrityError as e:
    con.rollback()
    print("Error:", e)
    con.execute("ERROR (saldo negativo no permitido):", con.execute("SELECT * FROM cuentas").fetchall())
    con.close()