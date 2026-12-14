import sqlite3
con = sqlite3.connect('banco.db')
con.execute("UPDATE cuentas SET saldo = 100 WHERE nombre = 'Alice'")
con.execute("UPDATE cuentas SET saldo = 100 WHERE nombre = 'Luis'")
con.commit()
con.close()