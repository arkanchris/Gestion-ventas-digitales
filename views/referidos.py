import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

from cliente_ui import (ESTADO_UI, estado_txt, fecha_corta, habilitar_orden,
                        money, tile, zebra, boton, combo, segmentado, buscador,
                        encabezado, tabla, _f, C_CARD, C_BORDER, C_TEXT, C_TEXT2, C_MUTED)
from db_clientes import TRANSICIONES
from widgets import (COLORS, FONT_BODY, FONT_DISPLAY, FONT_MONO, DateEntryWidget,
                     build_treeview, card, entry_field, primary_btn, secondary_btn,
                     title_label)

TABS = ["Referidos", "Referentes", "Sin referir", "Recompensas", "Historial"]
ESTADOS_FILTRO = ["Todos", "Pendiente", "Elegible", "Entregada", "Cancelada"]


class ReferidosView(ctk.CTkFrame):
    def __init__(self, parent, db, app):
        super().__init__(parent, fg_color=COLORS["bg_dark"], corner_radius=0)
        self.db, self.app = db, app
        self.tab = "Referidos"
        self._ids = {}
        self._build()
        self._refrescar()

    # ---------------------------------------------------------------- UI
    def _build(self):
        encabezado(self, "Referidos", "Seguimiento de clientes referidos y sus recompensas",
                   boton(self, "⚙️  Reglas de recompensa", self._reglas, "ghost", 190))

        self.panel = ctk.CTkFrame(self, fg_color="transparent")
        self.panel.pack(fill="x", padx=28, pady=(10, 4))
        self.resumen = ctk.CTkFrame(self, fg_color=C_CARD, corner_radius=14,
                                    border_width=1, border_color=C_BORDER)
        self.resumen.pack(fill="x", padx=28, pady=(4, 6))
        self.lbl_top = ctk.CTkLabel(self.resumen, text="", anchor="w", font=_f(13), text_color=C_TEXT2)
        self.lbl_top.pack(fill="x", padx=16, pady=(10, 2))
        self.lbl_extra = ctk.CTkLabel(self.resumen, text="", anchor="w", font=_f(12), text_color=C_MUTED)
        self.lbl_extra.pack(fill="x", padx=16, pady=(0, 10))

        bar = ctk.CTkFrame(self, fg_color=C_CARD, corner_radius=14,
                           border_width=1, border_color=C_BORDER)
        bar.pack(fill="x", padx=28, pady=(0, 8))
        inner = ctk.CTkFrame(bar, fg_color="transparent")
        inner.pack(fill="x", padx=14, pady=10)
        self.seg = segmentado(inner, TABS, self._cambiar_tab)
        self.seg.set(self.tab)
        self.seg.pack(side="left", padx=(0, 14))
        self.q = buscador(inner, "🔍  Buscar nombre o ID…", 220, lambda: self._cargar_tabla())
        self.q.pack(side="left", padx=(0, 10))
        self.estado = combo(inner, ESTADOS_FILTRO, 130, lambda v: self._cargar_tabla())
        self.estado.set("Todos")
        self.estado.pack(side="left")
        self.count = ctk.CTkLabel(inner, text="", text_color=C_MUTED, font=_f(12))
        self.count.pack(side="right")

        self.foot = ctk.CTkFrame(self, fg_color="transparent")
        self.foot.pack(side="bottom", fill="x", padx=28, pady=(0, 14))
        self.holder = ctk.CTkFrame(self, fg_color="transparent")
        self.holder.pack(fill="both", expand=True, padx=28, pady=(0, 8))
        self.tree = None
        self.btn_gest = boton(self.foot, "🎁  Gestionar recompensa", self._gestionar, "primary", 210)
        self.btn_ficha = boton(self.foot, "👁  Ver ficha", self._ficha, "ghost", 130)
        self._montar_tabla()

    def _panel(self):
        for w in self.panel.winfo_children():
            w.destroy()
        s = self.db.get_stats_referidos()
        data = [
            ("👥", "Clientes", s["total_clientes"], COLORS["accent2"]),
            ("🔗", "Referidos", s["referidos"], COLORS["accent"]),
            ("📈", "Conversión", "%s%%" % s["conversion"], COLORS["accent4"]),
            ("⏳", "Pendientes", s["pendientes"], COLORS["accent4"]),
            ("✅", "Elegibles", s["elegibles"], COLORS["accent3"]),
            ("🎁", "Entregadas", s["entregadas"], COLORS["accent2"]),
        ]
        for i, (ic, t, v, col) in enumerate(data):
            self.panel.grid_columnconfigure(i, weight=1, uniform="t")
            tile(self.panel, ic, t, v, col).grid(row=0, column=i, sticky="ew",
                                                 padx=(0 if i == 0 else 5, 0 if i == 5 else 5))
        if s["ranking"]:
            top = "   ·   ".join("%d.  %s (%d)" % (i, r["nombre"][:20], r["n"])
                                 for i, r in enumerate(s["ranking"][:3], 1))
        else:
            top = "Aún no hay referidos"
        self.lbl_top.configure(text="🏆  Top referentes:   " + top)
        self.lbl_extra.configure(text="Referentes: %d     ·     Ventas de referidos: %d     ·     "
                                      "Pagado por referidos: %s     ·     Canceladas: %d" % (
            s["referentes"], s["ventas_referidos"], money(s["monto_referidos"]), s["canceladas"]))

    def _montar_tabla(self):
        for w in self.holder.winfo_children():
            w.destroy()
        cols = {
            "Referidos": [("cliente", "REFERIDO", 190, "w"), ("rcod", "ID", 80, "center"),
                          ("ref", "LO REFIRIÓ", 180, "w"), ("fecha", "FECHA", 90, "center"),
                          ("compras", "COMPRAS", 80, "center"), ("pagado", "PAGADO", 100, "center"),
                          ("estado", "RECOMPENSA", 110, "center")],
            "Referentes": [("cliente", "REFERENTE", 200, "w"), ("rcod", "ID", 80, "center"),
                           ("n", "REFERIDOS", 90, "center"), ("compra", "CON COMPRA", 100, "center"),
                           ("pend", "PENDIENTES", 100, "center"), ("eleg", "ELEGIBLES", 100, "center"),
                           ("entr", "ENTREGADAS", 100, "center"), ("ult", "ÚLTIMO", 90, "center")],
            "Sin referir": [("cliente", "CLIENTE", 220, "w"), ("rcod", "ID", 80, "center"),
                            ("tel", "TELÉFONO", 130, "center"), ("compras", "COMPRAS", 90, "center"),
                            ("pagado", "PAGADO", 110, "center")],
            "Recompensas": [("cliente", "REFERENTE", 180, "w"), ("ref", "REFERIDO", 180, "w"),
                            ("estado", "ESTADO", 100, "center"), ("tipo", "TIPO", 150, "center"),
                            ("desc", "DESCRIPCIÓN", 190, "w"), ("fecha", "ENTREGA", 90, "center")],
            "Historial": [("fecha", "FECHA", 140, "center"), ("cliente", "CLIENTE", 190, "w"),
                          ("evento", "EVENTO", 170, "w"), ("detalle", "DETALLE", 330, "w")],
        }[self.tab]
        ids = [c[0] for c in cols]
        frame, self.tree = tabla(self.holder, cols)
        frame.pack(fill="both", expand=True)
        habilitar_orden(self.tree, ids)
        for est, (_, col) in ESTADO_UI.items():
            self.tree.tag_configure(est, foreground=col if est in ("pendiente", "cancelada") else C_TEXT)
        self.tree.configure(selectmode="browse")
        self.tree.bind("<Double-1>", lambda e: self._doble())
        self.tree.bind("<<TreeviewSelect>>", lambda e: None)
        for b in (self.btn_gest, self.btn_ficha):
            b.pack_forget()
        if self.tab in ("Referidos", "Recompensas"):
            self.btn_gest.pack(side="left", padx=(0, 8))
        if self.tab != "Historial":
            self.btn_ficha.pack(side="left")
        self.estado.configure(state="normal" if self.tab in ("Referidos", "Recompensas") else "disabled")

    # ------------------------------------------------------------- datos
    def _cambiar_tab(self, v):
        self.tab = v
        self._montar_tabla()
        self._cargar_tabla()

    def _refrescar(self):
        self._panel()
        self._cargar_tabla()

    def _cargar_tabla(self):
        t = self.tree
        t.delete(*t.get_children())
        self._ids = {}
        q = self.q.get().strip()
        est = self.estado.get().lower()
        est = "" if est == "todos" else est
        filas = []
        if self.tab in ("Referidos", "Recompensas"):
            for r in self.db.get_referidos_detalle(q, est):
                if self.tab == "Referidos":
                    v = (r["referido_nombre"], r["referido_codigo"], r["referente_nombre"],
                         fecha_corta(r["fecha_referido"]), r["n_compras"],
                         money(r["monto_pagado"]), estado_txt(r["estado"]))
                else:
                    v = (r["referente_nombre"], r["referido_nombre"], estado_txt(r["estado"]),
                         r["tipo"] or "—", r["descripcion"] or "—", fecha_corta(r["fecha_entrega"]))
                filas.append((v, r["estado"], ("r", r["recompensa_id"], r["referido_id"])))
        elif self.tab == "Referentes":
            for r in self.db.get_referentes(q):
                filas.append(((r["nombre"], r["codigo"], r["n_referidos"], r["con_compra"],
                               r["pendientes"], r["elegibles"], r["entregadas"],
                               fecha_corta(r["ultimo"])),
                              "elegible" if r["elegibles"] else "", ("c", r["id"], r["id"])))
        elif self.tab == "Sin referir":
            for c in self.db.get_clientes(q, "sin_referir"):
                filas.append(((c["nombre"], c["codigo"], c.get("telefono") or "—",
                               c["n_ventas"], money(c["total_pagado"])), "", ("c", c["id"], c["id"])))
        else:
            for h in self.db.get_historial_referidos(limite=400):
                if q and q.lower() not in ((h["nombre"] or "") + (h["detalle"] or "")).lower():
                    continue
                filas.append((((h["fecha"] or "")[:16], h["nombre"] or "—",
                              (h["evento"] or "").replace("_", " ").capitalize(),
                              h["detalle"] or ""), "", None))
        for i, (v, tag, ref) in enumerate(filas):
            tags = ["evenrow" if i % 2 == 0 else "oddrow"] + ([tag] if tag else [])
            iid = t.insert("", "end", values=v, tags=tuple(tags))
            if ref:
                self._ids[iid] = ref
        self.count.configure(text="%d registros" % len(filas))

    def _sel(self):
        s = self.tree.selection()
        if not s or s[0] not in self._ids:
            messagebox.showinfo("Referidos", "Selecciona una fila de la lista.")
            return None
        return self._ids[s[0]]

    def _doble(self):
        s = self.tree.selection()
        if s and s[0] in self._ids:
            if self._ids[s[0]][0] == "r":
                self._gestionar()
            else:
                self._ficha()

    def _gestionar(self):
        r = self._sel()
        if r and r[0] == "r":
            RecompensaDialog(self, self.db, r[1], on_saved=self._refrescar)

    def _ficha(self):
        r = self._sel()
        if r:
            from views.directorio import ClienteFichaWindow
            ClienteFichaWindow(self, self.db, r[2], on_change=self._refrescar)

    def _reglas(self):
        ReglasDialog(self, self.db, on_saved=self._refrescar)


# ─────────────────────────────────────────────────────────────
class RecompensaDialog(ctk.CTkToplevel):
    def __init__(self, parent, db, rid, on_saved=None):
        super().__init__(parent)
        self.db, self.rid, self.on_saved = db, rid, on_saved
        self.r = db.get_recompensa(rid)
        self.configure(fg_color=COLORS["bg_dark"])
        self.title("Gestionar recompensa")
        self.geometry("520x640")
        self.transient(parent.winfo_toplevel())
        self._build()
        self.after(120, lambda: (self.grab_set(), self.focus_force()))

    def _lbl(self, p, t):
        ctk.CTkLabel(p, text=t, anchor="w", text_color=COLORS["text_dim"],
                     font=ctk.CTkFont(family=FONT_BODY, size=12)).pack(fill="x", pady=(10, 3))

    def _build(self):
        r = self.r
        cfg = self.db.get_ref_config()
        title_label(self, "🎁  Recompensa", size=20).pack(anchor="w", padx=24, pady=(18, 4))
        info = card(self)
        info.pack(fill="x", padx=24, pady=6)
        for t in ("Referente:  %s (%s)" % (r["referente_nombre"], r["referente_codigo"]),
                  "Referido:  %s (%s)" % (r["referido_nombre"], r["referido_codigo"]),
                  "Compras pagadas:  %d   ·   %s   (regla: %d compra(s) y %s)" % (
                      r["n_pagadas"], money(r["monto_pagado"]), cfg["min_ventas"],
                      money(cfg["monto_min"]))):
            ctk.CTkLabel(info, text=t, anchor="w", text_color=COLORS["text"],
                         font=ctk.CTkFont(family=FONT_BODY, size=12)
                         ).pack(fill="x", padx=14, pady=3)
        form = ctk.CTkFrame(self, fg_color="transparent")
        form.pack(fill="both", expand=True, padx=24)

        actual = r["estado"]
        self.entregada = actual == "entregada"
        opciones = [actual] + list(TRANSICIONES[actual])
        self._lbl(form, "Estado")
        self.cb_estado = ctk.CTkComboBox(
            form, values=[estado_txt(o) for o in opciones], height=36, corner_radius=8,
            fg_color=COLORS["input_bg"], border_color=COLORS["border"],
            button_color=COLORS["accent"], text_color=COLORS["text"],
            state="disabled" if self.entregada else "readonly")
        self.cb_estado.set(estado_txt(actual))
        self.cb_estado.pack(fill="x")
        self._lbl(form, "Tipo de recompensa")
        self.cb_tipo = ctk.CTkComboBox(
            form, values=cfg["tipos"], height=36, corner_radius=8,
            fg_color=COLORS["input_bg"], border_color=COLORS["border"],
            button_color=COLORS["accent"], text_color=COLORS["text"])
        self.cb_tipo.set(r["tipo"] or "")
        self.cb_tipo.pack(fill="x")
        self._lbl(form, "Descripción")
        self.e_desc = entry_field(form, placeholder="Ej: 1 mes gratis de Netflix")
        self.e_desc.insert(0, r["descripcion"] or "")
        self.e_desc.pack(fill="x")
        self._lbl(form, "Fecha de entrega")
        self.e_fecha = DateEntryWidget(form)
        self.e_fecha.set(r["fecha_entrega"] or "")
        self.e_fecha.pack(fill="x")
        self._lbl(form, "Observaciones (obligatorio al cancelar)")
        self.e_obs = ctk.CTkTextbox(form, height=70, corner_radius=8, fg_color=COLORS["input_bg"],
                                    border_width=1, border_color=COLORS["border"],
                                    text_color=COLORS["text"])
        self.e_obs.insert("1.0", r["observaciones"] or "")
        self.e_obs.pack(fill="x")
        if self.entregada:
            ctk.CTkLabel(form, text="🔒 Ya fue entregada: solo se pueden editar las observaciones.",
                         text_color=COLORS["accent4"], anchor="w",
                         font=ctk.CTkFont(size=11)).pack(fill="x", pady=(8, 0))
            for w in (self.cb_tipo, self.e_desc):
                w.configure(state="disabled")
            self.e_fecha.entry.configure(state="disabled")

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=24, pady=(6, 16))
        primary_btn(bar, "💾  Guardar", self._guardar, width=140).pack(side="right")
        secondary_btn(bar, "Cancelar", self.destroy, width=110).pack(side="right", padx=8)

    def _guardar(self):
        inv = {estado_txt(k): k for k in ("pendiente", "elegible", "entregada", "cancelada")}
        estado = inv.get(self.cb_estado.get(), self.r["estado"])
        try:
            self.db.actualizar_recompensa(
                self.rid, estado, self.cb_tipo.get(), self.e_desc.get(),
                self.e_fecha.get(), self.e_obs.get("1.0", "end").strip())
        except ValueError as e:
            messagebox.showerror("No se pudo guardar", str(e), parent=self); return
        if self.on_saved:
            self.on_saved()
        self.destroy()


class ReglasDialog(ctk.CTkToplevel):
    def __init__(self, parent, db, on_saved=None):
        super().__init__(parent)
        self.db, self.on_saved = db, on_saved
        self.configure(fg_color=COLORS["bg_dark"])
        self.title("Reglas de recompensa")
        self.geometry("500x460")
        self.transient(parent.winfo_toplevel())
        cfg = db.get_ref_config()
        title_label(self, "⚙️  Reglas de recompensa", size=20).pack(anchor="w", padx=24, pady=(18, 2))
        ctk.CTkLabel(self, anchor="w", justify="left", wraplength=450, text_color=COLORS["text_dim"],
                     text="Un referido pasa a «Elegible» cuando cumple estas condiciones con ventas PAGADAS. "
                          "Las compras extra no generan una nueva recompensa."
                     ).pack(fill="x", padx=24)
        f = ctk.CTkFrame(self, fg_color="transparent")
        f.pack(fill="x", padx=24)
        def lbl(t):
            ctk.CTkLabel(f, text=t, anchor="w", text_color=COLORS["text_dim"],
                         font=ctk.CTkFont(size=12)).pack(fill="x", pady=(12, 3))
        lbl("Compras pagadas mínimas del referido")
        self.e_n = entry_field(f); self.e_n.insert(0, str(cfg["min_ventas"])); self.e_n.pack(fill="x")
        lbl("Monto pagado mínimo ($)")
        self.e_m = entry_field(f); self.e_m.insert(0, str(int(cfg["monto_min"]))); self.e_m.pack(fill="x")
        lbl("Tipos de recompensa (separados por coma)")
        self.e_t = entry_field(f); self.e_t.insert(0, ", ".join(cfg["tipos"])); self.e_t.pack(fill="x")
        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=24, pady=20, side="bottom")
        primary_btn(bar, "💾  Guardar", self._guardar, width=140).pack(side="right")
        secondary_btn(bar, "Cancelar", self.destroy, width=110).pack(side="right", padx=8)
        self.after(120, lambda: (self.grab_set(), self.focus_force()))

    def _guardar(self):
        try:
            self.db.set_ref_config(int(self.e_n.get()), float(self.e_m.get().replace(",", "") or 0),
                                   self.e_t.get().split(","))
        except ValueError as e:
            messagebox.showerror("Revisa los datos", str(e) if "debe" in str(e) or "mínim" in str(e)
                                 else "Usa números válidos.", parent=self); return
        if self.on_saved:
            self.on_saved()
        self.destroy()