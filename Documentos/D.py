import sqlite3


con = sqlite3.connect(":memory:")

con.execute("CREATE TABLE cuentas (nombre TEXT PRIMARY KEY, saldo INTEGER)")
con.execute("INSERT INTO cuentas VALUES ('Alice', 100), ('Luis', 100)")
con.execute("UPDATE cuentas SET saldo = saldo + 400 WHERE nombre = 'Alice'")
con.commit()
print("Saldo de Alice:", con.execute("SELECT saldo FROM cuentas").fetchone())
con.close()

con2 = sqlite3.connect(":memory:")

try:
    print("Saldo de Alice:", con2.execute("SELECT saldo FROM cuentas").fetchone())
except Exception as e:
    print("Error:", e)
con.close()
