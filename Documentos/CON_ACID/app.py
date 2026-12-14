"""Demo educativa de un banco con transacciones ACID.

La transferencia agrupa el debito y el credito en una unica transaccion.
Si ocurre un fallo, SQLite ejecuta ROLLBACK y conserva los saldos anteriores.
No usar este ejemplo para datos reales.
"""

from __future__ import annotations

import sqlite3
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk


BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "banco_con_acid.db"


class BancoConAcid:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Banco demo - CON ACID")
        self.root.geometry("760x540")
        self.root.minsize(700, 500)

        self.origen = tk.StringVar(value="Alice")
        self.destino = tk.StringVar(value="Luis")
        self.monto = tk.StringVar(value="40")
        self.simular_fallo = tk.BooleanVar(value=True)
        self.estado = tk.StringVar(value="Listo. Debito y credito se ejecutan en una sola transaccion.")

        self.inicializar_bd()
        self.crear_ui()
        self.actualizar_cuentas()

    def conectar(self) -> sqlite3.Connection:
        # El isolation_level por defecto permite que el bloque with controle
        # la transaccion: commit si todo termina bien, rollback si hay error.
        return sqlite3.connect(DB_PATH)

    def inicializar_bd(self) -> None:
        with sqlite3.connect(DB_PATH) as con:
            con.execute(
                "CREATE TABLE IF NOT EXISTS cuentas "
                "(nombre TEXT PRIMARY KEY, saldo INTEGER NOT NULL CHECK(saldo >= 0))"
            )
            cantidad = con.execute("SELECT COUNT(*) FROM cuentas").fetchone()[0]
            if cantidad == 0:
                con.executemany(
                    "INSERT INTO cuentas(nombre, saldo) VALUES (?, ?)",
                    [("Alice", 100), ("Luis", 100)],
                )

    def crear_ui(self) -> None:
        contenedor = ttk.Frame(self.root, padding=18)
        contenedor.pack(fill="both", expand=True)

        ttk.Label(contenedor, text="Banco basico con ACID", font=("Segoe UI", 20, "bold")).pack(anchor="w")
        ttk.Label(
            contenedor,
            text="La transferencia usa una sola transaccion. Un fallo provoca ROLLBACK y no deja cambios parciales.",
            foreground="#555555",
        ).pack(anchor="w", pady=(2, 16))

        tabla_frame = ttk.LabelFrame(contenedor, text="Cuentas", padding=10)
        tabla_frame.pack(fill="x")
        self.tabla = ttk.Treeview(tabla_frame, columns=("cuenta", "saldo"), show="headings", height=4)
        self.tabla.heading("cuenta", text="Cuenta")
        self.tabla.heading("saldo", text="Saldo")
        self.tabla.column("cuenta", width=220)
        self.tabla.column("saldo", width=160, anchor="e")
        self.tabla.pack(fill="x")

        self.total_label = ttk.Label(tabla_frame, text="Saldo total: -", font=("Segoe UI", 11, "bold"))
        self.total_label.pack(anchor="e", pady=(8, 0))

        formulario = ttk.LabelFrame(contenedor, text="Transferencia", padding=10)
        formulario.pack(fill="x", pady=14)
        ttk.Label(formulario, text="Desde").grid(row=0, column=0, padx=5, pady=5, sticky="w")
        ttk.Combobox(formulario, textvariable=self.origen, values=("Alice", "Luis"), state="readonly", width=12).grid(row=0, column=1, padx=5)
        ttk.Label(formulario, text="Hacia").grid(row=0, column=2, padx=5, pady=5, sticky="w")
        ttk.Combobox(formulario, textvariable=self.destino, values=("Alice", "Luis"), state="readonly", width=12).grid(row=0, column=3, padx=5)
        ttk.Label(formulario, text="Monto").grid(row=0, column=4, padx=5, sticky="w")
        ttk.Entry(formulario, textvariable=self.monto, width=10).grid(row=0, column=5, padx=5)
        ttk.Checkbutton(formulario, text="Simular fallo despues del debito", variable=self.simular_fallo).grid(row=1, column=0, columnspan=4, pady=(8, 0), sticky="w")
        ttk.Button(formulario, text="Transferir con ACID", command=self.transferir).grid(row=1, column=4, columnspan=2, pady=(8, 0), sticky="e")

        acciones = ttk.Frame(contenedor)
        acciones.pack(fill="x")
        ttk.Button(acciones, text="Restablecer cuentas", command=self.restablecer).pack(side="left")
        ttk.Button(acciones, text="Actualizar", command=self.actualizar_cuentas).pack(side="left", padx=8)
        ttk.Label(acciones, textvariable=self.estado, foreground="#145a32", wraplength=520).pack(side="left", padx=12)

        registro_frame = ttk.LabelFrame(contenedor, text="Registro de la ultima operacion", padding=10)
        registro_frame.pack(fill="both", expand=True, pady=(14, 0))
        self.registro = tk.Text(registro_frame, height=7, state="disabled", background="#f7f7f7")
        self.registro.pack(fill="both", expand=True)

    def leer_cuentas(self) -> list[tuple[str, int]]:
        with sqlite3.connect(DB_PATH) as con:
            return con.execute("SELECT nombre, saldo FROM cuentas ORDER BY nombre").fetchall()

    def actualizar_cuentas(self) -> None:
        cuentas = self.leer_cuentas()
        for item in self.tabla.get_children():
            self.tabla.delete(item)
        for nombre, saldo in cuentas:
            self.tabla.insert("", "end", values=(nombre, f"$ {saldo:,.2f}"))
        total = sum(saldo for _, saldo in cuentas)
        self.total_label.config(text=f"Saldo total: $ {total:,.2f}")

    def escribir_registro(self, texto: str) -> None:
        self.registro.config(state="normal")
        self.registro.delete("1.0", "end")
        self.registro.insert("1.0", texto)
        self.registro.config(state="disabled")

    def transferir(self) -> None:
        origen, destino = self.origen.get(), self.destino.get()
        if origen == destino:
            messagebox.showwarning("Datos invalidos", "Selecciona dos cuentas diferentes.")
            return
        try:
            monto = int(self.monto.get())
            if monto <= 0:
                raise ValueError
        except ValueError:
            messagebox.showwarning("Datos invalidos", "El monto debe ser un entero positivo.")
            return

        lineas = ["Transaccion iniciada", f"1. Debito: {origen} -$ {monto:,.2f}"]
        try:
            # La skill de atomicidad se aplica aqui: las dos escrituras estan
            # dentro del mismo contexto transaccional.
            with self.conectar() as con:
                saldo = con.execute(
                    "SELECT saldo FROM cuentas WHERE nombre = ?", (origen,)
                ).fetchone()[0]
                if saldo < monto:
                    raise ValueError(f"{origen} no tiene fondos suficientes")

                con.execute(
                    "UPDATE cuentas SET saldo = saldo - ? WHERE nombre = ?",
                    (monto, origen),
                )

                if self.simular_fallo.get():
                    raise RuntimeError("Fallo simulado antes del credito")

                con.execute(
                    "UPDATE cuentas SET saldo = saldo + ? WHERE nombre = ?",
                    (monto, destino),
                )
                lineas.append(f"2. Credito: {destino} +$ {monto:,.2f}")
                # Al salir del with sin excepciones se ejecuta COMMIT.
        except RuntimeError as error:
            lineas.append(f"2. {error}")
            lineas.append("3. ROLLBACK: se deshizo tambien el debito.")
            self.estado.set("Fallo controlado: ROLLBACK aplicado. Saldos intactos.")
            self.escribir_registro("\n".join(lineas))
            self.actualizar_cuentas()
            return
        except ValueError as error:
            messagebox.showwarning("Transferencia cancelada", str(error))
            return
        except sqlite3.Error as error:
            lineas.append(f"2. Error de base de datos: {error}")
            lineas.append("3. ROLLBACK: no hubo cambios parciales.")
            self.estado.set("Error de base de datos: ROLLBACK aplicado.")
            self.escribir_registro("\n".join(lineas))
            self.actualizar_cuentas()
            return

        lineas.append("3. COMMIT: debito y credito se guardaron juntos.")
        self.estado.set("Transferencia completada con ACID.")
        self.escribir_registro("\n".join(lineas))
        self.actualizar_cuentas()

    def restablecer(self) -> None:
        with sqlite3.connect(DB_PATH) as con:
            con.execute("UPDATE cuentas SET saldo = 100")
        self.estado.set("Cuentas restablecidas a $100 cada una.")
        self.escribir_registro("Base de datos reiniciada. Saldo total esperado: $200.")
        self.actualizar_cuentas()


if __name__ == "__main__":
    ventana = tk.Tk()
    BancoConAcid(ventana)
    ventana.mainloop()
