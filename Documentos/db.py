import sqlite3
con = sqlite3.connect('banco.db')
con.execute("DROP TABLE IF EXISTS cuentas") 
con.execute('''CREATE TABLE cuentas (
               nombre TEXT PRIMARY KEY,
               saldo INTEGER)''')
con.execute("INSERT INTO cuentas VALUES ('Alice', 100), ('Luis', 100) ")

con.commit()
con.close()