import sqlite3
con = sqlite3.connect('banco.db')
con2 = sqlite3.connect('banco.db')

con.execute("UPDATE cuentas SET saldo = saldo - 40 WHERE nombre = 'Alice'")
try:
    con2.execute("UPDATE cuentas SET saldo = saldo - 30 WHERE nombre = 'Alice'")
except Exception as e:
    con2.rollback()
    print("Error:", e)
con.commit()

con2.execute("UPDATE cuentas SET saldo = saldo - 30 WHERE nombre = 'Alice'")
con2.commit()

#cajero2 = con2.execute("SELECT saldo FROM cuentas WHERE nombre = 'Alice'").fetchone()[0]

#con.execute("UPDATE cuentas SET saldo = ? WHERE nombre = 'Alice'", (cajero1 - 40,))
#con.commit()
#con2.execute("UPDATE cuentas SET saldo = ? WHERE nombre = 'Alice'", (cajero2 - 30,))
#con2.commit()

#print("Error:", con.execute("SELECT * FROM cuentas").fetchall())

con.close()
con2.close()