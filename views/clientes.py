import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox
from tkinter import ttk
from widgets import COLORS, entry_field, days_remaining
from tirilla import generar_tirilla
from views.dashboard import _dias, _fecha_corta, C_CARD, C_BORDER, C_ROW, C_TEXT, \
    C_TEXT2, C_MUTED, C_OK, C_WARN, C_BAD

FONT = "Segoe UI"


def _f(size=13, bold=False):
    return ctk.CTkFont(family=FONT, size=size, weight="bold" if bold else "normal")


def _combo(parent, values, width, cmd):
    return ctk.CTkComboBox(
        parent, values=values, width=width, height=36, corner_radius=10,
        fg_color=COLORS["input_bg"], border_color=C_BORDER, border_width=1,
        button_color=COLORS["accent"], button_hover_color="#0b8482",
        dropdown_fg_color=C_CARD, dropdown_hover_color=C_BORDER,
        font=_f(13), dropdown_font=_f(13), text_color=C_TEXT, command=cmd)


def _btn(parent, text, cmd, kind="ghost", width=None):
    est = {
        "primary": dict(fg_color=COLORS["accent"], hover_color="#0b8482",
                        text_color="#04110f", border_width=0),
        "ghost":   dict(fg_color="transparent", hover_color=C_BORDER,
                        text_color=C_TEXT, border_width=1, border_color=C_BORDER),
        "danger":  dict(fg_color="transparent", hover_color="#3a1f29",
                        text_color=C_BAD, border_width=1, border_color="#5a2a37"),
    }[kind]
    kw = dict(text=text, command=cmd, height=36, corner_radius=10,
              font=_f(13, True), **est)
    if width:
        kw["width"] = width
    return ctk.CTkButton(parent, **kw)


class ClientesView(ctk.CTkFrame):
    def __init__(self, parent, db, app):
        super().__init__(parent, fg_color=COLORS["bg_dark"], corner_radius=0)
        self.db  = db
        self.app = app
        self._build()
        self._load()

    def _kpi(self, parent, titulo, color, col):
        c = ctk.CTkFrame(parent, fg_color=C_CARD, corner_radius=14, height=74,
                         border_width=1, border_color=C_BORDER)
        c.pack_propagate(False)
        c.grid(row=0, column=col, sticky="nsew", padx=(0 if col == 0 else 6, 0 if col == 3 else 6))
        ctk.CTkFrame(c, width=4, fg_color=color, corner_radius=2).pack(
            side="left", fill="y", padx=(10, 0), pady=12)
        t = ctk.CTkFrame(c, fg_color="transparent")
        t.pack(side="left", padx=14, pady=10)
        ctk.CTkLabel(t, text=titulo, font=_f(12), text_color=C_MUTED, anchor="w").pack(anchor="w")
        v = ctk.CTkLabel(t, text="0", font=_f(22, True), text_color=C_TEXT, anchor="w")
        v.pack(anchor="w")
        return v

    def _build(self):
        # ── Encabezado ──
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=28, pady=(24, 4))
        izq = ctk.CTkFrame(hdr, fg_color="transparent")
        izq.pack(side="left")
        ctk.CTkLabel(izq, text="Ventas", font=_f(28, True), text_color=C_TEXT,
                     anchor="w").pack(anchor="w")
        ctk.CTkLabel(izq, text="Historial de ventas, cobros y vencimientos",
                     font=_f(14), text_color=C_TEXT2, anchor="w").pack(anchor="w")
        _btn(hdr, "＋  Nueva venta", lambda: self.app.show_view("ventas"),
             "primary", 150).pack(side="right", pady=6)

        # ── Resumen rápido ──
        kp = ctk.CTkFrame(self, fg_color="transparent")
        kp.pack(fill="x", padx=28, pady=(10, 6))
        for i in range(4):
            kp.grid_columnconfigure(i, weight=1, uniform="k")
        self.k_total = self._kpi(kp, "Ventas listadas", COLORS["accent2"], 0)
        self.k_pend  = self._kpi(kp, "Pendientes de pago", C_WARN, 1)
        self.k_venc  = self._kpi(kp, "Vencidas", C_BAD, 2)
        self.k_valor = self._kpi(kp, "Valor listado", C_OK, 3)

        # ── Barra de herramientas (filtros + acciones) ──
        bar = ctk.CTkFrame(self, fg_color=C_CARD, corner_radius=14,
                           border_width=1, border_color=C_BORDER)
        bar.pack(fill="x", padx=28, pady=(4, 8))

        fila1 = ctk.CTkFrame(bar, fg_color="transparent")
        fila1.pack(fill="x", padx=16, pady=(12, 6))
        # (sin textvariable: así el texto de ayuda se muestra correctamente)
        self.search_entry = entry_field(
            fila1, placeholder="🔍  Buscar nombre, teléfono o correo…",
            width=290, height=36, corner_radius=10, font=_f(13))
        self.search_entry.pack(side="left", padx=(0, 14))
        self.search_entry.bind("<KeyRelease>", lambda e: self._load())
        entry = self.search_entry

        class _Var:                      # mismo uso que antes: .get() / .set()
            def get(self_): return entry.get()
            def set(self_, v):
                entry.delete(0, "end"); entry.insert(0, v)
        self.search_var = _Var()

        ctk.CTkLabel(fila1, text="Plataforma", font=_f(12), text_color=C_MUTED
                     ).pack(side="left", padx=(0, 6))
        plataformas = self.db.get_plataformas(solo_activas=True)
        self.plat_filter_map = {"Todas": None}
        self.plat_filter_map.update({p["nombre"]: p["id"] for p in plataformas})
        self.plat_filter = _combo(fila1, list(self.plat_filter_map.keys()), 170,
                                  lambda e: self._load())
        self.plat_filter.set("Todas")
        self.plat_filter.pack(side="left", padx=(0, 14))

        ctk.CTkLabel(fila1, text="Estado", font=_f(12), text_color=C_MUTED
                     ).pack(side="left", padx=(0, 6))
        self.estado_filter = _combo(fila1, ["Todos", "pagada", "pendiente"], 130,
                                    lambda e: self._load())
        self.estado_filter.set("Todos")
        self.estado_filter.pack(side="left")

        self.count_label = ctk.CTkLabel(fila1, text="", text_color=C_MUTED, font=_f(12))
        self.count_label.pack(side="right")

        ctk.CTkFrame(bar, height=1, fg_color=C_BORDER).pack(fill="x", padx=16)

        fila2 = ctk.CTkFrame(bar, fg_color="transparent")
        fila2.pack(fill="x", padx=16, pady=(8, 12))
        _btn(fila2, "☑  Todas", self._select_all, "ghost", 100).pack(side="left", padx=(0, 6))
        _btn(fila2, "☐  Ninguna", self._deselect_all, "ghost", 110).pack(side="left", padx=(0, 16))
        _btn(fila2, "✏️  Editar", self._editar, "primary", 110).pack(side="left", padx=(0, 6))
        _btn(fila2, "🧾  Generar tirilla", self._tirilla, "ghost", 160).pack(side="left", padx=(0, 16))
        self.btn_eliminar = _btn(fila2, "🗑  Eliminar seleccionados",
                                 self._eliminar_seleccionados, "danger")
        self.btn_eliminar.pack(side="left")
        self.sel_label = ctk.CTkLabel(fila2, text="", font=_f(13, True),
                                      text_color=COLORS["accent3"])
        self.sel_label.pack(side="right", padx=4)

        # ── Pie con ayuda ──
        ctk.CTkLabel(self, text="Clic en una fila para seleccionarla  ·  doble clic para editar  ·  "
                                "💬 Enviar abre WhatsApp con la factura",
                     font=_f(12), text_color=C_MUTED).pack(side="bottom", pady=(0, 10))

        # ── Tabla ──
        cols = ("sel", "factura", "cliente", "perfil", "telefono",
                "plataforma", "vence", "dias", "estado", "precio", "wa")
        self._wa_col = "#" + str(cols.index("wa") + 1)   # id de columna en Tk
        anchors = {c: "center" for c in cols}
        anchors.update({"cliente": "w", "plataforma": "w", "precio": "e"})

        st = ttk.Style()
        st.theme_use("clam")
        st.configure("Ventas.Treeview", background=C_CARD, foreground=C_TEXT,
                     fieldbackground=C_CARD, rowheight=46, font=(FONT, 11),
                     borderwidth=0, bordercolor=C_CARD, lightcolor=C_CARD, darkcolor=C_CARD)
        st.configure("Ventas.Treeview.Heading", font=(FONT, 10, "bold"),
                     background=C_ROW, foreground=C_MUTED, borderwidth=0,
                     relief="flat", padding=(6, 10))
        st.map("Ventas.Treeview", background=[("selected", "#123044")],
               foreground=[("selected", C_TEXT)])
        st.map("Ventas.Treeview.Heading", background=[("active", C_ROW)])
        st.layout("Ventas.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])

        table_frame = ctk.CTkFrame(self, fg_color=C_CARD, corner_radius=14,
                                   border_width=1, border_color=C_BORDER)
        table_frame.pack(fill="both", expand=True, padx=28, pady=(0, 8))
        self.tree = ttk.Treeview(table_frame, columns=cols, show="headings",
                                 style="Ventas.Treeview", height=6, selectmode="none")
        vsb = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y", padx=(0, 4), pady=6)
        self.tree.pack(fill="both", expand=True, padx=6, pady=6)
        self.tree.configure(takefocus=0)
        self.tree.tag_configure("evenrow", background=C_CARD)
        self.tree.tag_configure("oddrow", background="#142530")

        col_cfg = {
            "sel":        ("☐",          36),
            "factura":    ("#",           50),
            "cliente":    ("CLIENTE",    140),
            "perfil":     ("PERFIL",      90),
            "telefono":   ("TELÉFONO",   104),
            "plataforma": ("PLATAFORMA", 160),
            "vence":      ("VENCE",       96),
            "dias":       ("DÍAS",        70),
            "estado":     ("ESTADO",     100),
            "precio":     ("PRECIO",      84),
            "wa":         ("WHATSAPP",    96),
        }
        for c, (h, w) in col_cfg.items():
            self.tree.heading(c, text=h, anchor=anchors[c])
            self.tree.column(c, width=w, minwidth=30, anchor=anchors[c])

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
        self.k_total.configure(text=str(len(ventas)))
        self.k_pend.configure(text=str(sum(1 for v in ventas if v["estado_pago"] != "pagada")))
        self.k_venc.configure(text=str(sum(
            1 for v in ventas
            if (days_remaining(v.get("fecha_vencimiento", "")) or 0) < 0)))
        self.k_valor.configure(text="${:,.0f}".format(sum(v["precio_venta"] or 0 for v in ventas)))

        # Preservar selección previa
        prev = set(iid for iid, v in self._checked.items() if v)

        self._checked.clear()
        self._meta.clear()
        self.tree.delete(*self.tree.get_children())

        for i, v in enumerate(ventas):
            iid  = str(v["id"])
            days = days_remaining(v.get("fecha_vencimiento", ""))
            badge, _ = _dias(days)
            estado_txt = "Pagada" if v["estado_pago"] == "pagada" else "Pendiente"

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
                _fecha_corta(v.get("fecha_vencimiento", "")),
                badge,
                estado_txt,
                f"${v['precio_venta']:,.0f}",
                "💬 Enviar",
            ))
            self.tree.item(iid, tags=self._tags_for(iid))

        # Colores: fila seleccionada / pendiente (ámbar) / vencida (rojo)
        self.tree.tag_configure("checked", background="#123044", foreground=C_TEXT)
        self.tree.tag_configure("pend",    foreground=C_WARN)
        self.tree.tag_configure("venc",    foreground=C_BAD)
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