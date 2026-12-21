import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox
from cliente_ui import ClientePicker
from widgets import (COLORS, card, title_label, primary_btn, secondary_btn,
                     entry_field, section_header, DateEntryWidget)
from tirilla import generar_tirilla, generar_tirilla_multiple


class VentasView(ctk.CTkFrame):
    def __init__(self, parent, db, app):
        super().__init__(parent, fg_color=COLORS["bg_dark"], corner_radius=0)
        self.db             = db
        self.app            = app
        self.editing_id     = None
        self.modo_multiple  = tk.BooleanVar(value=False)
        self.items_multiple = []
        self.editing_item   = None
        self._build()

    # ═══════════════════════════════════════════════════════════
    #  CONSTRUCCIÓN PRINCIPAL
    # ═══════════════════════════════════════════════════════════
    def _build(self):
        self.scroll = ctk.CTkScrollableFrame(
            self, fg_color=COLORS["bg_dark"], corner_radius=0,
            scrollbar_button_color=COLORS["border"])
        self.scroll.pack(fill="both", expand=True)
        self._build_form()

    def _build_form(self):
        for w in self.scroll.winfo_children():
            w.destroy()

        s = self.scroll

        # ── Header ──
        hdr = ctk.CTkFrame(s, fg_color="transparent")
        hdr.pack(fill="x", padx=24, pady=(20, 4))
        title_label(hdr, "💰  Nueva Venta", size=22).pack(side="left")
        self.mode_label = ctk.CTkLabel(hdr, text="",
                                        font=ctk.CTkFont(size=12),
                                        text_color=COLORS["accent4"])
        self.mode_label.pack(side="left", padx=14)

        # ── Selector de modo ──
        modo_card = ctk.CTkFrame(s, fg_color="#123044", corner_radius=12,
                                  border_width=1, border_color="#0ea5a4")
        modo_card.pack(fill="x", padx=24, pady=(0, 8))
        mi = ctk.CTkFrame(modo_card, fg_color="transparent")
        mi.pack(fill="x", padx=16, pady=10)
        ctk.CTkLabel(mi, text="Tipo de venta:",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=COLORS["accent2"]).pack(side="left", padx=(0, 14))
        multi = self.modo_multiple.get()
        ctk.CTkButton(mi, text="📄  Venta Simple",
                      command=lambda: self._set_modo(False),
                      height=34, corner_radius=8, width=180,
                      fg_color=COLORS["accent"] if not multi else COLORS["border"],
                      hover_color="#0b8482",
                      font=ctk.CTkFont(size=12, weight="bold"),
                      text_color="white").pack(side="left", padx=(0, 8))
        ctk.CTkButton(mi, text="📦  Venta Múltiple",
                      command=lambda: self._set_modo(True),
                      height=34, corner_radius=8, width=200,
                      fg_color=COLORS["accent"] if multi else COLORS["border"],
                      hover_color="#0b8482",
                      font=ctk.CTkFont(size=12, weight="bold"),
                      text_color="white").pack(side="left")

        # ── Datos del cliente ──
        section_header(s, "📋  Datos del Cliente")
        cf = card(s)
        cf.pack(fill="x", padx=24, pady=4)

        # Fila 1: Cliente + Teléfono (auto)
        r1 = _row(cf)
        _lbl(r1, "Cliente *", 0)
        self.e_cliente = ClientePicker(r1, self.db, placeholder="Escribe o busca el cliente (nombre, teléfono o ID)", libre=True)
        self.e_cliente.grid(row=0, column=1, sticky="ew", padx=(8, 20))
        _lbl(r1, "Teléfono", 2)
        self.e_telefono = entry_field(r1, placeholder="Se carga con el distribuidor")
        self.e_telefono.grid(row=0, column=3, sticky="ew", padx=(8, 0))

        # Fila 2: Orden + Distribuidor
        r2 = _row(cf)
        _lbl(r2, "Orden Compra", 0)
        self.e_orden = entry_field(r2, placeholder="# de orden o compra")
        self.e_orden.grid(row=0, column=1, sticky="ew", padx=(8, 20))
        _lbl(r2, "Distribuidor", 2)
        proveedores      = self.db.get_proveedores(solo_activos=True)
        prov_names       = ["— Sin distribuidor —"] + [p["nombre"] for p in proveedores]
        self.prov_map    = {p["nombre"]: p["id"]       for p in proveedores}
        self.prov_tel    = {p["nombre"]: p.get("telefono", "") for p in proveedores}
        self.e_proveedor = _combo(r2, prov_names)
        self.e_proveedor.grid(row=0, column=3, sticky="ew", padx=(8, 0))
        # ▶ Auto-fill teléfono al cambiar distribuidor
        self.e_proveedor.configure(command=self._on_distribuidor_change)

        # ── Área según modo ──
        if self.modo_multiple.get():
            self._build_multiple_area(s)
        else:
            self._build_single_area(s)

    # ═══════════════════════════════════════════════════════════
    #  AUTO-FILL DISTRIBUIDOR → TELÉFONO
    # ═══════════════════════════════════════════════════════════
    def _on_distribuidor_change(self, nombre):
        tel = self.prov_tel.get(nombre, "")
        self.e_telefono.delete(0, "end")
        if tel:
            self.e_telefono.insert(0, tel)

    # ═══════════════════════════════════════════════════════════
    #  MODO SIMPLE
    # ═══════════════════════════════════════════════════════════
    def _build_single_area(self, s):
        section_header(s, "📺  Plataforma")
        pf = card(s)
        pf.pack(fill="x", padx=24, pady=4)
        r3 = _row(pf)
        _lbl(r3, "Plataforma *", 0)
        plataformas      = self.db.get_plataformas(solo_activas=True)
        self.plat_map    = {p["nombre"]: p["id"]          for p in plataformas}
        self.plat_precio = {p["nombre"]: p["precio_venta"] for p in plataformas}
        self.e_plataforma = _combo(r3, [p["nombre"] for p in plataformas] or ["—"])
        self.e_plataforma.grid(row=0, column=1, sticky="ew", padx=(8, 0))
        self.e_plataforma.configure(command=self._on_plataforma_change)

        # ── DATOS DE ACCESO — layout compacto ──
        section_header(s, "🔐  Datos de Acceso")
        af = card(s)
        af.pack(fill="x", padx=24, pady=4)

        # Fila A: Correo (más ancho) | Contraseña | PIN (corto) | Perfil (corto)
        ra = ctk.CTkFrame(af, fg_color="transparent")
        ra.pack(fill="x", padx=16, pady=10)
        # columnas: label(0) correo(1) | label(2) pass(3) | label(4) pin(5) | label(6) perfil(7)
        ra.grid_columnconfigure(1, weight=3)   # correo — más ancho
        ra.grid_columnconfigure(3, weight=3)   # contraseña
        ra.grid_columnconfigure(5, weight=1)   # pin — corto
        ra.grid_columnconfigure(7, weight=1)   # perfil — corto

        _lbl2(ra, "Correo/Usuario", 0)
        self.e_correo = entry_field(ra, placeholder="correo@ejemplo.com")
        self.e_correo.grid(row=0, column=1, sticky="ew", padx=(6, 14))

        _lbl2(ra, "Contraseña", 2)
        self.e_password = entry_field(ra, placeholder="Contraseña")
        self.e_password.grid(row=0, column=3, sticky="ew", padx=(6, 14))

        _lbl2(ra, "PIN", 4)
        self.e_pin = entry_field(ra, placeholder="PIN")
        self.e_pin.grid(row=0, column=5, sticky="ew", padx=(6, 14))

        _lbl2(ra, "Perfil", 6)
        self.e_perfil = entry_field(ra, placeholder="Perfil")
        self.e_perfil.grid(row=0, column=7, sticky="ew", padx=(6, 0))

        # ── Precio y Fechas ──
        section_header(s, "💲  Precio y Fechas")
        ff = card(s)
        ff.pack(fill="x", padx=24, pady=4)

        r5 = ctk.CTkFrame(ff, fg_color="transparent")
        r5.pack(fill="x", padx=16, pady=8)
        for c in (1, 3, 5):
            r5.grid_columnconfigure(c, weight=1)

        _lbl(r5, "Precio Venta *", 0)
        self.e_precio = entry_field(r5, placeholder="0.00")
        self.e_precio.grid(row=0, column=1, sticky="ew", padx=(8, 20))

        _lbl(r5, "F. Activación", 2)
        self.e_fecha_act = DateEntryWidget(r5)
        self.e_fecha_act.grid(row=0, column=3, sticky="ew", padx=(8, 20))

        _lbl(r5, "F. Vencimiento", 4)
        self.e_fecha_venc = DateEntryWidget(r5)
        self.e_fecha_venc.grid(row=0, column=5, sticky="ew", padx=(8, 0))

        # Fecha activación = hoy por defecto
        from datetime import date
        self.e_fecha_act.set(date.today().strftime("%Y-%m-%d"))

        # Precio por defecto de la primera plataforma
        if plataformas and not self.editing_id:
            first = plataformas[0]["nombre"]
            p0 = self.plat_precio.get(first, 0)
            if p0:
                self.e_precio.delete(0, "end")
                self.e_precio.insert(0, str(int(p0)))

        r6 = ctk.CTkFrame(ff, fg_color="transparent")
        r6.pack(fill="x", padx=16, pady=(0, 10))
        ctk.CTkLabel(r6, text="🔒 Estado de Pago (interno)",
                     font=ctk.CTkFont(size=13), text_color=COLORS["text_dim"]).pack(side="left")
        self.estado_pago = ctk.CTkSegmentedButton(
            r6, values=["pagada", "pendiente"],
            selected_color=COLORS["accent"], selected_hover_color="#0b8482",
            unselected_color=COLORS["border"],
            font=ctk.CTkFont(size=13), text_color=COLORS["text"])
        self.estado_pago.set("pagada")
        self.estado_pago.pack(side="left", padx=14)

        section_header(s, "📝  Notas")
        nf = card(s)
        nf.pack(fill="x", padx=24, pady=4)
        self.e_notas = ctk.CTkTextbox(nf, height=70, fg_color="#0a1620",
                                       border_color=COLORS["border"], border_width=1,
                                       font=ctk.CTkFont(size=13), text_color="#ffffff",
                                       corner_radius=8)
        self.e_notas.pack(fill="x", padx=16, pady=10)

        bf = ctk.CTkFrame(s, fg_color="transparent")
        bf.pack(fill="x", padx=24, pady=14)
        primary_btn(bf, "💾  Guardar Venta",
                    command=self._guardar_simple).pack(side="left", padx=(0, 8))
        secondary_btn(bf, "✕  Cancelar",
                      command=self._limpiar).pack(side="left")

    # ═══════════════════════════════════════════════════════════
    #  MODO MÚLTIPLE
    # ═══════════════════════════════════════════════════════════
    def _build_multiple_area(self, s):
        if self.editing_item is not None:
            sec_title = f"✏️  Editando Plataforma #{self.editing_item + 1} del Pedido"
        else:
            sec_title = "📺  Agregar Plataforma al Pedido"
        section_header(s, sec_title)

        pf = card(s)
        pf.pack(fill="x", padx=24, pady=4)

        r3 = _row(pf)
        _lbl(r3, "Plataforma *", 0)
        plataformas        = self.db.get_plataformas(solo_activas=True)
        self.plat_map      = {p["nombre"]: p["id"]          for p in plataformas}
        self.plat_precio_m = {p["nombre"]: p["precio_venta"] for p in plataformas}
        self.m_plataforma  = _combo(r3, [p["nombre"] for p in plataformas] or ["—"])
        self.m_plataforma.grid(row=0, column=1, sticky="ew", padx=(8, 20))
        self.m_plataforma.configure(command=self._on_m_plataforma_change)

        # ── Datos de acceso compactos ──
        ra = ctk.CTkFrame(pf, fg_color="transparent")
        ra.pack(fill="x", padx=16, pady=8)
        ra.grid_columnconfigure(1, weight=3)
        ra.grid_columnconfigure(3, weight=3)
        ra.grid_columnconfigure(5, weight=1)
        ra.grid_columnconfigure(7, weight=1)

        _lbl2(ra, "Correo/Usuario", 0)
        self.m_correo = entry_field(ra, placeholder="correo@ejemplo.com")
        self.m_correo.grid(row=0, column=1, sticky="ew", padx=(6, 14))

        _lbl2(ra, "Contraseña", 2)
        self.m_password = entry_field(ra, placeholder="Contraseña")
        self.m_password.grid(row=0, column=3, sticky="ew", padx=(6, 14))

        _lbl2(ra, "PIN", 4)
        self.m_pin = entry_field(ra, placeholder="PIN")
        self.m_pin.grid(row=0, column=5, sticky="ew", padx=(6, 14))

        _lbl2(ra, "Perfil", 6)
        self.m_perfil = entry_field(ra, placeholder="Perfil")
        self.m_perfil.grid(row=0, column=7, sticky="ew", padx=(6, 0))

        r5 = ctk.CTkFrame(pf, fg_color="transparent")
        r5.pack(fill="x", padx=16, pady=8)
        for c in (1, 3, 5):
            r5.grid_columnconfigure(c, weight=1)
        _lbl(r5, "Precio *", 0)
        self.m_precio = entry_field(r5, placeholder="0.00")
        self.m_precio.grid(row=0, column=1, sticky="ew", padx=(8, 20))
        _lbl(r5, "F. Activación", 2)
        self.m_fecha_act = DateEntryWidget(r5)
        self.m_fecha_act.grid(row=0, column=3, sticky="ew", padx=(8, 20))
        _lbl(r5, "F. Vencimiento", 4)
        self.m_fecha_venc = DateEntryWidget(r5)
        self.m_fecha_venc.grid(row=0, column=5, sticky="ew", padx=(8, 0))

        r5b = ctk.CTkFrame(pf, fg_color="transparent")
        r5b.pack(fill="x", padx=16, pady=(0, 8))
        ctk.CTkLabel(r5b, text="🔒 Estado:", font=ctk.CTkFont(size=13),
                     text_color=COLORS["text_dim"]).pack(side="left")
        self.m_estado = ctk.CTkSegmentedButton(
            r5b, values=["pagada", "pendiente"],
            selected_color=COLORS["accent"], selected_hover_color="#0b8482",
            unselected_color=COLORS["border"],
            font=ctk.CTkFont(size=13), text_color=COLORS["text"])
        self.m_estado.set("pagada")
        self.m_estado.pack(side="left", padx=10)
        ctk.CTkLabel(r5b, text="Notas:", font=ctk.CTkFont(size=13),
                     text_color=COLORS["text_dim"]).pack(side="left", padx=(20, 6))
        self.m_notas = entry_field(r5b, placeholder="Opcional")
        self.m_notas.pack(side="left", fill="x", expand=True)

        # Precargar si está editando
        if self.editing_item is not None:
            item = self.items_multiple[self.editing_item]
            self.m_plataforma.set(item.get("plat_nombre", ""))
            _set_e(self.m_correo,   item.get("correo_usuario", ""))
            _set_e(self.m_password, item.get("contrasena", ""))
            _set_e(self.m_pin,      item.get("pin", ""))
            _set_e(self.m_perfil,   item.get("perfil", ""))
            _set_e(self.m_precio,   str(item.get("precio_venta", "")))
            self.m_fecha_act.set(item.get("fecha_activacion", ""))
            self.m_fecha_venc.set(item.get("fecha_vencimiento", ""))
            self.m_estado.set(item.get("estado_pago", "pagada"))
            _set_e(self.m_notas,    item.get("notas", ""))
        else:
            # Fecha activación = hoy + precio por defecto
            from datetime import date
            self.m_fecha_act.set(date.today().strftime("%Y-%m-%d"))
            if plataformas:
                p0 = self.plat_precio_m.get(plataformas[0]["nombre"], 0)
                if p0:
                    self.m_precio.delete(0, "end")
                    self.m_precio.insert(0, str(int(p0)))

        # Botón agregar / guardar edición
        add_f = ctk.CTkFrame(pf, fg_color="transparent")
        add_f.pack(fill="x", padx=16, pady=(0, 12))
        if self.editing_item is not None:
            ctk.CTkButton(add_f, text="💾  Guardar cambios",
                          command=self._guardar_edicion_item,
                          height=38, corner_radius=8,
                          fg_color="#0e6027", hover_color="#0b4d1f",
                          font=ctk.CTkFont(size=13, weight="bold"),
                          text_color="white").pack(side="left", padx=(0, 8))
            secondary_btn(add_f, "✕  Cancelar edición",
                          command=self._cancelar_edicion_item,
                          height=38).pack(side="left")
        else:
            ctk.CTkButton(add_f, text="➕  Agregar esta plataforma al pedido",
                          command=self._agregar_item,
                          height=38, corner_radius=8,
                          fg_color="#4c3fa8", hover_color="#3c3186",
                          font=ctk.CTkFont(size=13, weight="bold"),
                          text_color="white").pack(side="left")
            ctk.CTkLabel(add_f,
                         text="← Rellena y haz clic para agregar. Repite por cada plataforma.",
                         font=ctk.CTkFont(size=11), text_color="#2c4a5c"
                         ).pack(side="left", padx=12)

        # Lista de plataformas
        section_header(s, "🛒  Plataformas en este Pedido")
        self.items_frame = card(s)
        self.items_frame.pack(fill="x", padx=24, pady=4)
        self._refresh_items_list()

        # Notas generales
        section_header(s, "📝  Notas Generales del Pedido")
        nf = card(s)
        nf.pack(fill="x", padx=24, pady=4)
        self.e_notas_gral = ctk.CTkTextbox(
            nf, height=60, fg_color="#0a1620",
            border_color=COLORS["border"], border_width=1,
            font=ctk.CTkFont(size=13), text_color="#ffffff", corner_radius=8)
        self.e_notas_gral.pack(fill="x", padx=16, pady=10)

        bf = ctk.CTkFrame(s, fg_color="transparent")
        bf.pack(fill="x", padx=24, pady=14)
        ctk.CTkButton(bf, text="💾  GUARDAR PEDIDO COMPLETO Y GENERAR TIRILLA",
                      command=self._guardar_multiple,
                      height=44, corner_radius=10,
                      fg_color="#0ea5a4", hover_color="#0b8482",
                      font=ctk.CTkFont(size=14, weight="bold"),
                      text_color="white").pack(side="left", padx=(0, 10))
        secondary_btn(bf, "✕  Cancelar todo",
                      command=self._limpiar).pack(side="left")

    # ═══════════════════════════════════════════════════════════
    #  LISTA DE ITEMS — centrada y alineada
    # ═══════════════════════════════════════════════════════════
    def _refresh_items_list(self):
        for w in self.items_frame.winfo_children():
            w.destroy()

        if not self.items_multiple:
            ctk.CTkLabel(self.items_frame,
                         text="Aún no agregaste ninguna plataforma. Rellena el formulario arriba.",
                         font=ctk.CTkFont(size=12), text_color=COLORS["text_dim"]
                         ).pack(padx=16, pady=16)
            return

        COL_W   = [30, 140, 170, 110, 60, 80, 85, 95, 60, 60]
        HEADERS = ["#","Plataforma","Correo","Contraseña","PIN",
                   "Perfil","Precio","Vence","✏️","🗑"]

        hdr = ctk.CTkFrame(self.items_frame, fg_color=COLORS["bg_sidebar"], corner_radius=8)
        hdr.pack(fill="x", padx=10, pady=(8, 2))
        for col, (txt, w) in enumerate(zip(HEADERS, COL_W)):
            ctk.CTkLabel(hdr, text=txt, width=w, anchor="center",
                         font=ctk.CTkFont(size=11, weight="bold"),
                         text_color=COLORS["text_dim"]
                         ).grid(row=0, column=col, padx=3, pady=6, sticky="ew")
            hdr.grid_columnconfigure(col, minsize=w)

        total = 0
        for i, item in enumerate(self.items_multiple):
            bg  = "#0a1620" if i % 2 == 0 else "#0e1a22"
            row = ctk.CTkFrame(self.items_frame, fg_color=bg, corner_radius=6)
            row.pack(fill="x", padx=10, pady=1)
            total += item.get("precio_venta", 0)

            if self.editing_item == i:
                row.configure(fg_color="#123044",
                              border_color=COLORS["accent"], border_width=1)

            vals = [
                str(i+1),
                item.get("plat_nombre","")[:16],
                item.get("correo_usuario","")[:20],
                item.get("contrasena","")[:14],
                item.get("pin","")[:8],
                item.get("perfil","")[:8],
                f"${item.get('precio_venta',0):,.0f}",
                item.get("fecha_vencimiento","—"),
            ]
            for col, (txt, w) in enumerate(zip(vals, COL_W)):
                ctk.CTkLabel(row, text=txt, width=w, anchor="center",
                             font=ctk.CTkFont(size=12), text_color=COLORS["text"]
                             ).grid(row=0, column=col, padx=3, pady=7, sticky="ew")
                row.grid_columnconfigure(col, minsize=w)

            idx = i
            ctk.CTkButton(row, text="✏️", width=COL_W[8], height=28,
                          corner_radius=6, fg_color=COLORS["accent"],
                          hover_color="#0b8482", font=ctk.CTkFont(size=11),
                          command=lambda ix=idx: self._editar_item(ix)
                          ).grid(row=0, column=8, padx=3, pady=4)
            ctk.CTkButton(row, text="✕", width=COL_W[9], height=28,
                          corner_radius=6, fg_color=COLORS["red"],
                          hover_color="#c7425a", font=ctk.CTkFont(size=11),
                          command=lambda ix=idx: self._quitar_item(ix)
                          ).grid(row=0, column=9, padx=(3, 6), pady=4)

        tf = ctk.CTkFrame(self.items_frame, fg_color="#123044", corner_radius=8)
        tf.pack(fill="x", padx=10, pady=(4, 10))
        ctk.CTkLabel(tf, text=f"  {len(self.items_multiple)} plataforma(s) en el pedido",
                     font=ctk.CTkFont(size=12), text_color=COLORS["text_dim"]
                     ).pack(side="left", padx=12, pady=8)
        ctk.CTkLabel(tf, text=f"TOTAL:  ${total:,.0f}",
                     font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=COLORS["accent3"]
                     ).pack(side="right", padx=16, pady=8)

    # ═══════════════════════════════════════════════════════════
    #  AUTO-FILL PRECIO
    # ═══════════════════════════════════════════════════════════
    def _on_plataforma_change(self, nombre):
        if hasattr(self, "plat_precio") and hasattr(self, "e_precio"):
            p = self.plat_precio.get(nombre, 0)
            if p:
                self.e_precio.delete(0, "end")
                self.e_precio.insert(0, str(int(p)))

    def _on_m_plataforma_change(self, nombre):
        if hasattr(self, "plat_precio_m") and hasattr(self, "m_precio"):
            p = self.plat_precio_m.get(nombre, 0)
            if p:
                self.m_precio.delete(0, "end")
                self.m_precio.insert(0, str(int(p)))

    # ═══════════════════════════════════════════════════════════
    #  LÓGICA DE ITEMS MÚLTIPLES
    # ═══════════════════════════════════════════════════════════
    def _agregar_item(self):
        if not self.e_cliente.get().strip():
            messagebox.showerror("Error", "Primero escribe el nombre del cliente."); return
        plat_nombre = self.m_plataforma.get()
        plat_id     = self.plat_map.get(plat_nombre)
        if not plat_id:
            messagebox.showerror("Error", "Selecciona una plataforma válida."); return
        try:
            precio = float(self.m_precio.get() or 0)
        except ValueError:
            messagebox.showerror("Error", "El precio debe ser un número."); return
        if precio <= 0:
            messagebox.showerror("Error", "El precio debe ser mayor a 0."); return

        self.items_multiple.append({
            "plataforma_id":     plat_id,
            "plat_nombre":       plat_nombre,
            "correo_usuario":    self.m_correo.get().strip(),
            "contrasena":        self.m_password.get().strip(),
            "pin":               self.m_pin.get().strip(),
            "perfil":            self.m_perfil.get().strip(),
            "precio_venta":      precio,
            "fecha_activacion":  self.m_fecha_act.get(),
            "fecha_vencimiento": self.m_fecha_venc.get(),
            "estado_pago":       self.m_estado.get(),
            "notas":             self.m_notas.get().strip(),
        })
        for e in [self.m_correo, self.m_password, self.m_pin,
                  self.m_perfil, self.m_precio, self.m_notas]:
            e.delete(0, "end")
        self.m_fecha_act.set("")
        self.m_fecha_venc.set("")
        self.m_estado.set("pagada")
        self._refresh_items_list()

    def _editar_item(self, idx):
        self.editing_item = idx
        self._build_form()

    def _guardar_edicion_item(self):
        plat_nombre = self.m_plataforma.get()
        plat_id     = self.plat_map.get(plat_nombre)
        if not plat_id:
            messagebox.showerror("Error", "Selecciona una plataforma válida."); return
        try:
            precio = float(self.m_precio.get() or 0)
        except ValueError:
            messagebox.showerror("Error", "El precio debe ser un número."); return
        self.items_multiple[self.editing_item] = {
            "plataforma_id": plat_id, "plat_nombre": plat_nombre,
            "correo_usuario":    self.m_correo.get().strip(),
            "contrasena":        self.m_password.get().strip(),
            "pin":               self.m_pin.get().strip(),
            "perfil":            self.m_perfil.get().strip(),
            "precio_venta":      precio,
            "fecha_activacion":  self.m_fecha_act.get(),
            "fecha_vencimiento": self.m_fecha_venc.get(),
            "estado_pago":       self.m_estado.get(),
            "notas":             self.m_notas.get().strip(),
        }
        self.editing_item = None
        self._build_form()

    def _cancelar_edicion_item(self):
        self.editing_item = None
        self._build_form()

    def _quitar_item(self, idx):
        if self.editing_item == idx:
            self.editing_item = None
        if 0 <= idx < len(self.items_multiple):
            del self.items_multiple[idx]
        self._refresh_items_list()

    # ═══════════════════════════════════════════════════════════
    #  GUARDAR
    # ═══════════════════════════════════════════════════════════
    def _guardar_simple(self):
        data = self._get_single_data()
        if not data: return
        if self.editing_id:
            self.db.update_venta(self.editing_id, data)
            messagebox.showinfo("✅", "Venta actualizada correctamente.")
            self._limpiar()
            self.app.show_view("clientes")
        else:
            vid, factura = self.db.add_venta(data)
            resp = messagebox.askyesno(
                "✅ Venta guardada",
                f"Venta #{factura} registrada.\n\n¿Generar la tirilla digital?")
            if resp:
                venta  = self.db.get_venta_by_id(vid)
                config = self.db.get_config()
                generar_tirilla(venta, config)
            self._limpiar()

    def _guardar_multiple(self):
        cliente  = self.e_cliente.get().strip()
        telefono = self.e_telefono.get().strip()
        orden    = self.e_orden.get().strip()
        prov_n   = self.e_proveedor.get()
        prov_id  = self.prov_map.get(prov_n)
        notas_g  = self.e_notas_gral.get("1.0", "end").strip()

        if not cliente:
            messagebox.showerror("Error", "El nombre del cliente es obligatorio."); return
        if not self.items_multiple:
            messagebox.showerror("Error",
                "No has agregado ninguna plataforma.\n"
                "Rellena el formulario y haz clic en '➕ Agregar'."); return

        vids   = []
        config = self.db.get_config()
        for item in self.items_multiple:
            data = {
                "cliente": cliente, "cliente_id": self.e_cliente.cliente_id,
                "perfil": item.get("perfil",""),
                "telefono": telefono, "plataforma_id": item["plataforma_id"],
                "orden_compra": orden, "correo_usuario": item.get("correo_usuario",""),
                "proveedor_id": prov_id, "contrasena": item.get("contrasena",""),
                "pin": item.get("pin",""), "precio_venta": item.get("precio_venta",0),
                "fecha_activacion": item.get("fecha_activacion",""),
                "fecha_vencimiento": item.get("fecha_vencimiento",""),
                "notas": item.get("notas","") or notas_g,
                "estado_pago": item.get("estado_pago","pagada"),
            }
            vid, _ = self.db.add_venta(data)
            vids.append(vid)

        total = sum(i.get("precio_venta",0) for i in self.items_multiple)
        resp  = messagebox.askyesno(
            "✅ Pedido guardado",
            f"Se registraron {len(vids)} plataformas.\nTotal: ${total:,.0f}\n\n"
            "¿Generar la tirilla múltiple para el cliente?")
        if resp:
            ventas_g = [self.db.get_venta_by_id(v) for v in vids]
            generar_tirilla_multiple(
                ventas=ventas_g, cliente=cliente, telefono=telefono,
                config=config, notas_generales=notas_g,
                tiene_distribuidor=prov_id is not None,
                orden_compra=orden,
            )
        self._limpiar()

    # ═══════════════════════════════════════════════════════════
    #  HELPERS
    # ═══════════════════════════════════════════════════════════
    def _set_modo(self, multiple):
        self.modo_multiple.set(multiple)
        if not multiple:
            self.items_multiple.clear()
            self.editing_item = None
        self._build_form()

    def _get_single_data(self):
        plat_n  = self.e_plataforma.get()
        plat_id = self.plat_map.get(plat_n)
        if not self.e_cliente.get().strip():
            messagebox.showerror("Error", "El nombre del cliente es obligatorio."); return None
        if not plat_id:
            messagebox.showerror("Error", "Selecciona una plataforma válida."); return None
        try:
            precio = float(self.e_precio.get() or 0)
        except ValueError:
            messagebox.showerror("Error", "El precio debe ser un número."); return None
        return {
            "cliente":           self.e_cliente.get().strip(),
            "cliente_id":        self.e_cliente.cliente_id,
            "perfil":            self.e_perfil.get().strip(),
            "telefono":          self.e_telefono.get().strip(),
            "plataforma_id":     plat_id,
            "orden_compra":      self.e_orden.get().strip(),
            "correo_usuario":    self.e_correo.get().strip(),
            "proveedor_id":      self.prov_map.get(self.e_proveedor.get()),
            "contrasena":        self.e_password.get().strip(),
            "pin":               self.e_pin.get().strip(),
            "precio_venta":      precio,
            "fecha_activacion":  self.e_fecha_act.get(),
            "fecha_vencimiento": self.e_fecha_venc.get(),
            "notas":             self.e_notas.get("1.0","end").strip(),
            "estado_pago":       self.estado_pago.get(),
        }

    def _limpiar(self):
        self.editing_id   = None
        self.editing_item = None
        self.items_multiple.clear()
        self.modo_multiple.set(False)
        self._build_form()

    def cargar_venta(self, venta):
        self.modo_multiple.set(False)
        self.editing_id = venta["id"]
        self._build_form()
        self.mode_label.configure(
            text=f"✏️  Editando #{venta.get('numero_factura','?')} — {venta.get('cliente','')}",
            text_color=COLORS["accent4"])

        def _s(e, v): e.delete(0,"end"); e.insert(0, str(v or ""))
        if venta.get("cliente_id"):
            self.e_cliente.set_cliente(venta["cliente_id"])
        else:
            _s(self.e_cliente, venta.get("cliente",""))
        _s(self.e_telefono, venta.get("telefono",""))
        _s(self.e_orden,    venta.get("orden_compra",""))

        plats = self.db.get_plataformas(solo_activas=True)
        for p in plats:
            if p["id"] == venta.get("plataforma_id"):
                self.e_plataforma.set(p["nombre"]); break
        provs = self.db.get_proveedores(solo_activos=True)
        for p in provs:
            if p["id"] == venta.get("proveedor_id"):
                self.e_proveedor.set(p["nombre"]); break

        _s(self.e_correo,   venta.get("correo_usuario",""))
        _s(self.e_password, venta.get("contrasena",""))
        _s(self.e_pin,      venta.get("pin",""))
        _s(self.e_perfil,   venta.get("perfil",""))
        _s(self.e_precio,   venta.get("precio_venta",""))
        self.e_fecha_act.set(venta.get("fecha_activacion",""))
        self.e_fecha_venc.set(venta.get("fecha_vencimiento",""))
        self.e_notas.delete("1.0","end")
        self.e_notas.insert("1.0", venta.get("notas",""))
        self.estado_pago.set(venta.get("estado_pago","pagada"))


# ── UI helpers ────────────────────────────────────────────────
def _row(parent, cols=4):
    f = ctk.CTkFrame(parent, fg_color="transparent")
    f.pack(fill="x", padx=16, pady=8)
    for c in range(1, cols * 2, 2):
        f.grid_columnconfigure(c, weight=1)
    return f

def _lbl(parent, text, col, width=115):
    ctk.CTkLabel(parent, text=text, anchor="w", width=width,
                 font=ctk.CTkFont(size=13),
                 text_color=COLORS["text_dim"]).grid(row=0, column=col, sticky="w")

def _lbl2(parent, text, col, width=90):
    """Label más compacto para la fila de datos de acceso."""
    ctk.CTkLabel(parent, text=text, anchor="w", width=width,
                 font=ctk.CTkFont(size=12),
                 text_color=COLORS["text_dim"]).grid(row=0, column=col, sticky="w", padx=(4,0))

def _combo(parent, values):
    return ctk.CTkComboBox(
        parent, values=values, height=38, corner_radius=8,
        fg_color="#0a1620", border_color=COLORS["border"],
        button_color=COLORS["accent"],
        font=ctk.CTkFont(size=13), text_color="#ffffff")

def _set_e(entry, value):
    entry.delete(0, "end")
    entry.insert(0, str(value or ""))