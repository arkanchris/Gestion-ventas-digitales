import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

from cliente_ui import (ClienteFormWindow, estado_txt, fecha_corta,
                        habilitar_orden, money, zebra, boton, segmentado, buscador,
                        encabezado, tabla, _f, C_CARD, C_BORDER, C_MUTED)
from widgets import (COLORS, FONT_BODY, FONT_DISPLAY, FONT_MONO, build_treeview,
                     card, danger_btn, entry_field, pill_badge, primary_btn,
                     secondary_btn, title_label)

FILTROS = {"Todos": "todos", "Referidos": "referidos",
           "Referentes": "referentes", "Sin referir": "sin_referir"}
COLS = ("codigo", "nombre", "telefono", "referido_por", "n_ref", "n_ventas", "total")


class DirectorioView(ctk.CTkFrame):
    """Módulo Clientes: registro independiente con ID único."""

    def __init__(self, parent, db, app):
        super().__init__(parent, fg_color=COLORS["bg_dark"], corner_radius=0)
        self.db, self.app = db, app
        self._ids = {}
        self._build()
        self._load()

    def _build(self):
        encabezado(self, "Clientes", "Registro de clientes, referidos e historial",
                   boton(self, "＋  Nuevo cliente", self._nuevo, "primary", 160))

        fbar = ctk.CTkFrame(self, fg_color=C_CARD, corner_radius=14,
                            border_width=1, border_color=C_BORDER)
        fbar.pack(fill="x", padx=28, pady=(10, 8))
        inner = ctk.CTkFrame(fbar, fg_color="transparent")
        inner.pack(fill="x", padx=14, pady=10)
        self.q = buscador(inner, "🔍  Buscar por nombre, teléfono o ID…", 300, lambda: self._load())
        self.q.pack(side="left", padx=(0, 14))
        self.seg = segmentado(inner, list(FILTROS), lambda v: self._load())
        self.seg.set("Todos")
        self.seg.pack(side="left")
        self.count = ctk.CTkLabel(inner, text="", text_color=C_MUTED, font=_f(12))
        self.count.pack(side="right")

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(side="bottom", fill="x", padx=28, pady=(0, 14))
        frame, self.tree = tabla(self, [
            ("codigo", "ID", 90, "center"), ("nombre", "CLIENTE", 220, "w"),
            ("telefono", "TELÉFONO", 120, "center"), ("referido_por", "REFERIDO POR", 190, "w"),
            ("n_ref", "REFERIDOS", 90, "center"), ("n_ventas", "COMPRAS", 90, "center"),
            ("total", "PAGADO", 110, "e")])
        frame.pack(fill="both", expand=True, padx=28, pady=(0, 8))
        habilitar_orden(self.tree, COLS)
        self.tree.configure(selectmode="browse")
        self.tree.tag_configure("referente", foreground=COLORS["accent3"])
        self.tree.bind("<Double-1>", lambda e: self._ficha())

        boton(bar, "👁  Ver ficha", self._ficha, "ghost", 130).pack(side="left", padx=(0, 8))
        boton(bar, "✏️  Editar", self._editar, "ghost", 120).pack(side="left", padx=(0, 8))
        boton(bar, "🗑  Eliminar", self._eliminar, "danger", 120).pack(side="left")
        ctk.CTkLabel(bar, text="Clic en un encabezado para ordenar  ·  doble clic para ver la ficha",
                     text_color=C_MUTED, font=_f(12)).pack(side="right")

    def _load(self):
        self.tree.delete(*self.tree.get_children())
        self._ids = {}
        rows = self.db.get_clientes(self.q.get().strip(), FILTROS.get(self.seg.get(), "todos"))
        for i, c in enumerate(rows):
            tags = ["evenrow" if i % 2 == 0 else "oddrow"]
            if c["n_referidos"]:
                tags.append("referente")
            iid = self.tree.insert("", "end", values=(
                c["codigo"], c["nombre"], c.get("telefono") or "—",
                c.get("referente_nombre") or "—", c["n_referidos"], c["n_ventas"],
                money(c["total_pagado"])), tags=tuple(tags))
            self._ids[iid] = c["id"]
        self.count.configure(text="%d clientes" % len(rows))

    def _sel(self):
        s = self.tree.selection()
        if not s:
            messagebox.showinfo("Clientes", "Selecciona un cliente de la lista.")
            return None
        return self._ids.get(s[0])

    def _nuevo(self):
        ClienteFormWindow(self, self.db, on_saved=self._load)

    def _editar(self):
        cid = self._sel()
        if cid:
            ClienteFormWindow(self, self.db, cid, on_saved=self._load)

    def _ficha(self):
        cid = self._sel()
        if cid:
            ClienteFichaWindow(self, self.db, cid, on_change=self._load)

    def _eliminar(self):
        cid = self._sel()
        if not cid:
            return
        c = self.db.get_cliente(cid)
        if not messagebox.askyesno("Eliminar cliente",
                                   "¿Eliminar a %s (%s)?" % (c["nombre"], c["codigo"])):
            return
        try:
            self.db.eliminar_cliente(cid)
        except ValueError as e:
            messagebox.showerror("No se puede eliminar", str(e)); return
        self._load()


class ClienteFichaWindow(ctk.CTkToplevel):
    def __init__(self, parent, db, cid, on_change=None):
        super().__init__(parent)
        self.db, self.cid, self.on_change = db, cid, on_change
        self.configure(fg_color=COLORS["bg_dark"])
        self.geometry("760x700")
        self.minsize(640, 520)
        self.transient(parent.winfo_toplevel())
        self._build()
        self.after(120, lambda: (self.focus_force()))

    def _seccion(self, parent, txt):
        ctk.CTkLabel(parent, text=txt.upper(), anchor="w", text_color=COLORS["text_dim"],
                     font=ctk.CTkFont(family=FONT_DISPLAY, size=10, weight="bold")
                     ).pack(fill="x", padx=4, pady=(14, 4))

    def _fila(self, parent, textos, color=COLORS["text"]):
        r = ctk.CTkFrame(parent, fg_color=COLORS["bg_card"], corner_radius=8)
        r.pack(fill="x", pady=2)
        for i, t in enumerate(textos):
            ctk.CTkLabel(r, text=t, anchor="w", text_color=color,
                         font=ctk.CTkFont(family=FONT_BODY, size=12)
                         ).pack(side="left", padx=(12 if i == 0 else 6, 6), pady=7,
                                expand=(i == 0), fill="x" if i == 0 else None)
        return r

    def _build(self):
        f = self.db.get_ficha_cliente(self.cid)
        c = f["cliente"]
        self.title("Ficha — %s" % c["nombre"])
        sc = ctk.CTkScrollableFrame(self, fg_color="transparent")
        sc.pack(fill="both", expand=True, padx=16, pady=12)

        top = card(sc)
        top.pack(fill="x", pady=(0, 4))
        ti = ctk.CTkFrame(top, fg_color="transparent")
        ti.pack(fill="x", padx=18, pady=14)
        title_label(ti, c["nombre"], size=22).pack(anchor="w")
        ctk.CTkLabel(ti, text=c["codigo"], text_color=COLORS["accent3"],
                     font=ctk.CTkFont(family=FONT_MONO, size=13, weight="bold")).pack(anchor="w")
        det = "  ·  ".join(x for x in (c.get("telefono"), c.get("correo")) if x) or "Sin datos de contacto"
        ctk.CTkLabel(ti, text=det, text_color=COLORS["text_dim"],
                     font=ctk.CTkFont(family=FONT_BODY, size=12)).pack(anchor="w", pady=(4, 0))
        if c.get("notas"):
            ctk.CTkLabel(ti, text="📝 " + c["notas"], text_color=COLORS["text_dim"],
                         font=ctk.CTkFont(family=FONT_BODY, size=12)).pack(anchor="w", pady=(2, 0))
        if c.get("referente_nombre"):
            p = f["recompensa_propia"]
            lin = ctk.CTkFrame(ti, fg_color="transparent")
            lin.pack(anchor="w", pady=(8, 0))
            ctk.CTkLabel(lin, text="Referido por %s (%s) desde %s  " % (
                c["referente_nombre"], c["referente_codigo"], fecha_corta(c.get("fecha_referido"))),
                text_color=COLORS["accent2"], font=ctk.CTkFont(family=FONT_BODY, size=12)
            ).pack(side="left")
            if p:
                from cliente_ui import ESTADO_UI
                pill_badge(lin, estado_txt(p["estado"]), ESTADO_UI[p["estado"]][1]).pack(side="left")

        self._seccion(sc, "Compras (%d)" % len(f["ventas"]))
        if not f["ventas"]:
            self._fila(sc, ["Sin compras registradas"], COLORS["text_dim"])
        for v in f["ventas"]:
            self._fila(sc, ["#%s  %s" % (v["numero_factura"] or "—", v["plataforma"] or "—"),
                            money(v["precio_venta"]), v["estado_pago"],
                            "vence " + fecha_corta(v["fecha_vencimiento"])],
                       COLORS["text"] if v["estado_pago"] == "pagada" else COLORS["accent4"])

        self._seccion(sc, "Clientes que refirió (%d)" % len(f["referidos"]))
        if not f["referidos"]:
            self._fila(sc, ["Todavía no ha referido a nadie"], COLORS["text_dim"])
        for r in f["referidos"]:
            self._fila(sc, ["%s  (%s)" % (r["referido_nombre"], r["referido_codigo"]),
                            "%d compras" % r["n_compras"], estado_txt(r["estado"]),
                            r["tipo"] or ""])

        self._seccion(sc, "Historial")
        if not f["historial"]:
            self._fila(sc, ["Sin eventos"], COLORS["text_dim"])
        for h in f["historial"][:40]:
            self._fila(sc, [fecha_corta(h["fecha"]) + "   " + (h["detalle"] or h["evento"])],
                       COLORS["text_dim"])

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=16, pady=(0, 14))
        secondary_btn(bar, "Cerrar", self.destroy, width=100).pack(side="right")
        primary_btn(bar, "✏️  Editar", self._editar, width=120).pack(side="right", padx=8)

    def _editar(self):
        ClienteFormWindow(self, self.db, self.cid, on_saved=self._refrescar)

    def _refrescar(self):
        if self.on_change:
            self.on_change()
        self.destroy()