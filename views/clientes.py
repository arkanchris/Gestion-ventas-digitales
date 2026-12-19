import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox
from widgets import (COLORS, card, title_label, primary_btn,
                     danger_btn, secondary_btn, entry_field, build_treeview,
                     days_remaining, days_badge)
from tirilla import generar_tirilla


class ClientesView(ctk.CTkFrame):
    def __init__(self, parent, db, app):
        super().__init__(parent, fg_color=COLORS["bg_dark"], corner_radius=0)
        self.db  = db
        self.app = app
        self._build()
        self._load()

    def _build(self):
        # ── Header ──
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=24, pady=(24, 8))
        title_label(hdr, "👥  Clientes y Ventas", size=22).pack(side="left")
        primary_btn(hdr, "+ Nueva Venta",
                    command=lambda: self.app.show_view("ventas")).pack(side="right")

        # ── Filtros ──
        fbar = card(self)
        fbar.pack(fill="x", padx=24, pady=(0, 4))
        inner = ctk.CTkFrame(fbar, fg_color="transparent")
        inner.pack(fill="x", padx=12, pady=10)

        ctk.CTkLabel(inner, text="🔍", font=ctk.CTkFont(size=16),
                     text_color=COLORS["text_dim"]).pack(side="left", padx=(0, 4))
        self.search_var = tk.StringVar()
        entry_field(inner, placeholder="Buscar nombre, teléfono o correo...",
                    width=240, textvariable=self.search_var
                    ).pack(side="left", padx=(0, 10))
        self.search_var.trace("w", lambda *a: self._load())

        ctk.CTkLabel(inner, text="Plataforma:", text_color=COLORS["text_dim"],
                     font=ctk.CTkFont(size=13)).pack(side="left", padx=(0, 4))
        plataformas = self.db.get_plataformas(solo_activas=True)
        self.plat_filter_map = {"Todas": None}
        self.plat_filter_map.update({p["nombre"]: p["id"] for p in plataformas})
        self.plat_filter = ctk.CTkComboBox(
            inner, values=list(self.plat_filter_map.keys()),
            width=150, height=34, corner_radius=8,
            fg_color="#0a1620", border_color=COLORS["border"],
            button_color=COLORS["accent"],
            font=ctk.CTkFont(size=13), text_color=COLORS["text"],
            command=lambda e: self._load())
        self.plat_filter.set("Todas")
        self.plat_filter.pack(side="left", padx=(0, 10))

        ctk.CTkLabel(inner, text="Estado:", text_color=COLORS["text_dim"],
                     font=ctk.CTkFont(size=13)).pack(side="left", padx=(0, 4))
        self.estado_filter = ctk.CTkComboBox(
            inner, values=["Todos", "pagada", "pendiente"],
            width=120, height=34, corner_radius=8,
            fg_color="#0a1620", border_color=COLORS["border"],
            button_color=COLORS["accent"],
            font=ctk.CTkFont(size=13), text_color=COLORS["text"],
            command=lambda e: self._load())
        self.estado_filter.set("Todos")
        self.estado_filter.pack(side="left")

        self.count_label = ctk.CTkLabel(inner, text="",
                                         text_color=COLORS["text_dim"],
                                         font=ctk.CTkFont(size=12))
        self.count_label.pack(side="right", padx=8)

        # ══════════════════════════════════════════════════════
        #  BARRA DE ACCIONES — arriba de la tabla
        # ══════════════════════════════════════════════════════
        act_card = card(self)
        act_card.pack(fill="x", padx=24, pady=(0, 4))
        act = ctk.CTkFrame(act_card, fg_color="transparent")
        act.pack(fill="x", padx=14, pady=8)

        # Selección
        ctk.CTkLabel(act, text="Selecciona:",
                     font=ctk.CTkFont(size=11), text_color="#2c4a5c"
                     ).pack(side="left", padx=(0, 6))

        secondary_btn(act, "☑  Todas",
                      command=self._select_all,
                      height=32, width=90).pack(side="left", padx=(0, 4))

        secondary_btn(act, "☐  Ninguna",
                      command=self._deselect_all,
                      height=32, width=90).pack(side="left", padx=(0, 14))

        # Separador
        ctk.CTkFrame(act, width=1, height=28,
                     fg_color=COLORS["border"]).pack(side="left", padx=(0, 14))

        # Acciones individuales
        primary_btn(act, "✏️  Editar",
                    command=self._editar,
                    height=34, width=110).pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            act, text="🧾  Generar Tirilla",
            command=self._tirilla,
            height=34, corner_radius=8, width=140,
            fg_color="#0e6027", hover_color="#0b4d1f",
            font=ctk.CTkFont(size=12, weight="bold"),
            text_color="white",
        ).pack(side="left", padx=(0, 14))

        # Separador
        ctk.CTkFrame(act, width=1, height=28,
                     fg_color=COLORS["border"]).pack(side="left", padx=(0, 14))

        # Eliminar (individual o múltiple)
        self.btn_eliminar = danger_btn(
            act, "🗑  Eliminar seleccionados",
            command=self._eliminar_seleccionados,
            height=34)
        self.btn_eliminar.pack(side="left")

        # Label de seleccionados
        self.sel_label = ctk.CTkLabel(act, text="",
                                       font=ctk.CTkFont(size=11, weight="bold"),
                                       text_color=COLORS["accent2"])
        self.sel_label.pack(side="right", padx=8)

        # ══════════════════════════════════════════════════════
        #  TABLA con columna de checkbox
        # ══════════════════════════════════════════════════════
        cols = ("sel", "factura", "cliente", "perfil", "telefono",
                "plataforma", "vence", "dias", "estado", "precio", "wa")
        self._wa_col = "#" + str(cols.index("wa") + 1)   # id de columna en Tk
        anchors = {c: "center" for c in cols}
        anchors["cliente"] = "w"
        anchors["perfil"]  = "center"

        table_frame, self.tree = build_treeview(
            self, cols, heights=17, col_anchors=anchors)
        table_frame.pack(fill="both", expand=True, padx=24, pady=(0, 14))

        col_cfg = {
            "sel":        ("☐",          34),
            "factura":    ("#",           48),
            "cliente":    ("Cliente",    128),
            "perfil":     ("Perfil",      80),
            "telefono":   ("Teléfono",   100),
            "plataforma": ("Plataforma", 118),
            "vence":      ("Vence",       88),
            "dias":       ("Días",        74),
            "estado":     ("Estado",      98),
            "precio":     ("Precio",      76),
            "wa":         ("WhatsApp",    92),
        }
        for c, (h, w) in col_cfg.items():
            self.tree.heading(c, text=h, anchor="center")
            self.tree.column(c, width=w, minwidth=30)

        # Click en la fila alterna el checkbox
        self.tree.bind("<ButtonRelease-1>", self._on_click)
        self.tree.bind("<Double-1>",        self._on_double_click)
        self.tree.bind("<Motion>",          self._on_motion)

        # Diccionario de IDs seleccionados: {iid: True/False}
        self._checked = {}
        self._meta    = {}     # {iid: (estado_pago, días)} para colorear filas

    # ═══════════════════════════════════════════════════════════
    #  CARGA DE DATOS
    # ═══════════════════════════════════════════════════════════
    def _load(self):
        filtros = {}
        q = self.search_var.get().strip()
        if q:
            filtros["busqueda"] = q
        plat = self.plat_filter.get()
        if plat != "Todas":
            filtros["plataforma_id"] = self.plat_filter_map.get(plat)
        estado = self.estado_filter.get()
        if estado != "Todos":
            filtros["estado_pago"] = estado

        ventas = self.db.get_ventas(filtros)
        self.count_label.configure(text=f"{len(ventas)} registros")

        # Preservar selección previa
        prev = set(iid for iid, v in self._checked.items() if v)

        self._checked.clear()
        self._meta.clear()
        self.tree.delete(*self.tree.get_children())

        for i, v in enumerate(ventas):
            iid  = str(v["id"])
            days = days_remaining(v.get("fecha_vencimiento", ""))
            badge, _ = days_badge(days)
            estado_txt = "✅ Pagada" if v["estado_pago"] == "pagada" else "⏳ Pendiente"

            # Restaurar selección si estaba marcada
            checked = iid in prev
            self._checked[iid] = checked
            chk_icon = "☑" if checked else "☐"
            self._meta[iid] = (v["estado_pago"], days)

            self.tree.insert("", "end", iid=iid, values=(
                chk_icon,
                f"#{v.get('numero_factura', '—')}",
                v["cliente"],
                v.get("perfil", ""),
                v.get("telefono", ""),
                v.get("plataforma_nombre", "—"),
                v.get("fecha_vencimiento", "—"),
                badge,
                estado_txt,
                f"${v['precio_venta']:,.0f}",
                "💬 Enviar",
            ))
            self.tree.item(iid, tags=self._tags_for(iid))

        # Colores: fila seleccionada / pendiente (ámbar) / vencida (rojo)
        self.tree.tag_configure("checked", background="#123044", foreground="#eaf6fb")
        self.tree.tag_configure("pend",    foreground=COLORS["accent4"])
        self.tree.tag_configure("venc",    foreground=COLORS["red"])
        self._update_sel_label()

    # ═══════════════════════════════════════════════════════════
    #  MANEJO DE CLICS — toggle checkbox
    # ═══════════════════════════════════════════════════════════
    def _tags_for(self, iid):
        """Tags de una fila: seleccionada, o franja alterna + color de estado."""
        if self._checked.get(iid):
            return ("checked",)
        zebra = "evenrow" if self.tree.index(iid) % 2 == 0 else "oddrow"
        estado, days = self._meta.get(iid, ("pagada", None))
        if days is not None and days < 0:
            return (zebra, "venc")
        if estado != "pagada":
            return (zebra, "pend")
        return (zebra,)

    def _on_motion(self, event):
        """Cursor de mano al pasar sobre el botón de WhatsApp."""
        row = self.tree.identify_row(event.y)
        activo = bool(row) and self.tree.identify_column(event.x) == self._wa_col
        self.tree.configure(cursor="hand2" if activo else "")

    def _whatsapp(self, iid):
        """Genera el PDF de la factura, lo copia y abre WhatsApp (sin chat)."""
        # Se importa aquí (y no al inicio) para que, si falta algo, la app
        # abra igual y muestre un mensaje claro en vez de no iniciar.
        try:
            from whatsapp import preparar_envio, ToastEnvio
        except ImportError as e:
            import sys
            if getattr(sys, "frozen", False):
                ayuda = ("Estás usando la versión compilada (.exe).\n"
                         "Instala fpdf2 en el Python de desarrollo\n"
                         "(python -m pip install fpdf2) y vuelve a compilar.")
            else:
                ayuda = ("Abre una terminal (CMD) y ejecuta este comando EXACTO,\n"
                         "que instala la librería en el Python de esta aplicación:\n\n"
                         f'"{sys.executable}" -m pip install fpdf2\n\n'
                         "Luego cierra y abre la aplicación.")
            messagebox.showerror(
                "WhatsApp",
                f"No se pudo cargar el módulo de WhatsApp:\n\n{e}\n\n{ayuda}\n\n"
                "(Si el error dice 'whatsapp' o 'factura_pdf' en vez de 'fpdf',\n"
                "esos archivos deben estar junto a main.py.)")
            return
        venta = self.db.get_venta_by_id(int(iid))
        if not venta:
            return
        try:
            res = preparar_envio(venta, self.db.get_config())
        except Exception as e:
            messagebox.showerror("WhatsApp",
                                 f"No se pudo preparar la factura:\n\n{e}")
            return
        ToastEnvio(self, venta, res)

    def _on_click(self, event):
        """Clic en una celda → toggle del checkbox, salvo en la columna
        de WhatsApp, que abre el chat con la factura."""
        row = self.tree.identify_row(event.y)
        if not row:
            return
        if self.tree.identify_column(event.x) == self._wa_col:
            self._whatsapp(row)
            return
        # Toggle
        current = self._checked.get(row, False)
        self._checked[row] = not current

        # Actualizar icono en columna sel
        vals = list(self.tree.item(row, "values"))
        vals[0] = "☑" if self._checked[row] else "☐"
        self.tree.item(row, values=vals)

        self.tree.item(row, tags=self._tags_for(row))

        self._update_sel_label()

    def _on_double_click(self, event):
        """Doble clic → editar directamente."""
        row = self.tree.identify_row(event.y)
        if row and self.tree.identify_column(event.x) != self._wa_col:
            self._editar_id(int(row))

    def _update_sel_label(self):
        n = sum(1 for v in self._checked.values() if v)
        if n == 0:
            self.sel_label.configure(text="")
            self.btn_eliminar.configure(text="🗑  Eliminar seleccionados")
        elif n == 1:
            self.sel_label.configure(text="1 seleccionado")
            self.btn_eliminar.configure(text="🗑  Eliminar 1")
        else:
            self.sel_label.configure(text=f"{n} seleccionados")
            self.btn_eliminar.configure(text=f"🗑  Eliminar {n}")

    # ═══════════════════════════════════════════════════════════
    #  SELECCIONAR TODO / NINGUNO
    # ═══════════════════════════════════════════════════════════
    def _select_all(self):
        for iid in self.tree.get_children():
            self._checked[iid] = True
            vals = list(self.tree.item(iid, "values"))
            vals[0] = "☑"
            self.tree.item(iid, values=vals, tags=self._tags_for(iid))
        self._update_sel_label()

    def _deselect_all(self):
        for iid in self.tree.get_children():
            self._checked[iid] = False
            vals = list(self.tree.item(iid, "values"))
            vals[0] = "☐"
            self.tree.item(iid, values=vals, tags=self._tags_for(iid))
        self._update_sel_label()

    # ═══════════════════════════════════════════════════════════
    #  ACCIONES
    # ═══════════════════════════════════════════════════════════
    def _get_selected_ids(self):
        return [int(iid) for iid, v in self._checked.items() if v]

    def _editar(self):
        ids = self._get_selected_ids()
        if not ids:
            messagebox.showwarning("Sin selección",
                                   "Haz clic en una fila para seleccionarla.")
            return
        if len(ids) > 1:
            messagebox.showinfo("Editar",
                                "Para editar, selecciona solo una venta a la vez.")
            return
        self._editar_id(ids[0])

    def _editar_id(self, vid):
        venta = self.db.get_venta_by_id(vid)
        if not venta:
            return
        self.app.show_view("ventas")
        for w in self.app.content_frame.winfo_children():
            if hasattr(w, "cargar_venta"):
                w.cargar_venta(venta)
                break

    def _eliminar_seleccionados(self):
        ids = self._get_selected_ids()
        if not ids:
            messagebox.showwarning("Sin selección",
                                   "Haz clic en una o varias filas para seleccionarlas,\n"
                                   "luego presiona Eliminar.")
            return

        n = len(ids)
        if n == 1:
            # Obtener nombre del cliente para el mensaje
            venta = self.db.get_venta_by_id(ids[0])
            nombre = venta["cliente"] if venta else "esta venta"
            confirmar = messagebox.askyesno(
                "Confirmar eliminación",
                f"¿Eliminar la venta de '{nombre}'?\n\n"
                "Esta acción no se puede deshacer.")
        else:
            # Listar los clientes seleccionados
            nombres = []
            for vid in ids[:8]:
                v = self.db.get_venta_by_id(vid)
                if v:
                    nombres.append(f"  • #{v.get('numero_factura','?')} — {v['cliente']}")
            lista = "\n".join(nombres)
            if n > 8:
                lista += f"\n  ... y {n - 8} más"

            confirmar = messagebox.askyesno(
                "⚠️  Confirmar eliminación múltiple",
                f"¿Eliminar {n} ventas?\n\n"
                f"{lista}\n\n"
                "Esta acción NO se puede deshacer.")

        if not confirmar:
            return

        eliminadas = 0
        for vid in ids:
            self.db.delete_venta(vid)
            eliminadas += 1

        messagebox.showinfo("✅ Eliminadas",
                            f"Se eliminaron {eliminadas} venta(s) correctamente.")
        self._checked.clear()
        self._load()

    def _tirilla(self):
        ids = self._get_selected_ids()
        if not ids:
            messagebox.showwarning("Sin selección",
                                   "Haz clic en una fila para seleccionarla.")
            return
        if len(ids) > 1:
            messagebox.showinfo("Tirilla",
                                "Para generar la tirilla, selecciona solo una venta.")
            return
        venta  = self.db.get_venta_by_id(ids[0])
        if not venta:
            return
        config = self.db.get_config()
        generar_tirilla(venta, config)