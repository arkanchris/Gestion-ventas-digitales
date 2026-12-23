import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox
from cliente_ui import (ClientePicker, boton, segmentado, _f,
                        C_CARD, C_BORDER, C_ROW, C_TEXT, C_TEXT2, C_MUTED, C_OK, C_BAD)
from widgets import COLORS, icon_chip, DateEntryWidget, entry_field as _entry_field
from tirilla import generar_tirilla, generar_tirilla_multiple


def entry_field(parent, placeholder="", **kw):
    """Caja de texto con el estilo del resto del sistema."""
    kw.setdefault("height", 40)
    kw.setdefault("corner_radius", 10)
    kw.setdefault("font", _f(13))
    return _entry_field(parent, placeholder=placeholder, **kw)


def _panel(parent, titulo, icono, color, sub=None):
    """Tarjeta con título. Devuelve el área interior (rejilla de 4 columnas)."""
    c = ctk.CTkFrame(parent, fg_color=C_CARD, corner_radius=16,
                     border_width=1, border_color=C_BORDER)
    c.pack(fill="x", padx=28, pady=(0, 12))
    h = ctk.CTkFrame(c, fg_color="transparent")
    h.pack(fill="x", padx=20, pady=(16, 4))
    icon_chip(h, icono, color, size=34).pack(side="left", padx=(0, 12))
    t = ctk.CTkFrame(h, fg_color="transparent")
    t.pack(side="left")
    ctk.CTkLabel(t, text=titulo, font=_f(16, True), text_color=C_TEXT, anchor="w").pack(anchor="w")
    if sub:
        ctk.CTkLabel(t, text=sub, font=_f(12), text_color=C_MUTED, anchor="w").pack(anchor="w")
    body = ctk.CTkFrame(c, fg_color="transparent")
    body.pack(fill="x", padx=14, pady=(2, 14))
    for i in range(4):
        body.grid_columnconfigure(i, weight=1, uniform="col")
    return body


def _campo(body, texto, fabrica, row, col, span=1, req=False):
    """Etiqueta arriba + control abajo. `fabrica(parent)` crea el control."""
    f = ctk.CTkFrame(body, fg_color="transparent")
    f.grid(row=row, column=col, columnspan=span, sticky="ew", padx=6, pady=6)
    ctk.CTkLabel(f, text=texto + (" *" if req else ""), anchor="w", font=_f(12, True),
                 text_color=C_TEXT2).pack(fill="x", pady=(0, 4))
    w = fabrica(f)
    w.pack(fill="x")
    return w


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

        # ── Encabezado ──
        hdr = ctk.CTkFrame(s, fg_color="transparent")
        hdr.pack(fill="x", padx=28, pady=(24, 10))
        izq = ctk.CTkFrame(hdr, fg_color="transparent")
        izq.pack(side="left")
        ctk.CTkLabel(izq, text="Nueva venta", font=_f(28, True), text_color=C_TEXT,
                     anchor="w").pack(anchor="w")
        ctk.CTkLabel(izq, text="Registra una venta y genera su tirilla", font=_f(14),
                     text_color=C_TEXT2, anchor="w").pack(anchor="w")
        self.mode_label = ctk.CTkLabel(hdr, text="", font=_f(13, True),
                                       text_color=COLORS["accent4"])
        self.mode_label.pack(side="left", padx=20)

        # Selector de modo (pastillas)
        multi = self.modo_multiple.get()
        sel = ctk.CTkFrame(hdr, fg_color=C_CARD, corner_radius=12,
                           border_width=1, border_color=C_BORDER)
        sel.pack(side="right")
        for txt, es_multi in (("📄  Venta simple", False), ("📦  Venta múltiple", True)):
            activo = (multi == es_multi)
            ctk.CTkButton(
                sel, text=txt, command=lambda m=es_multi: self._set_modo(m),
                height=36, width=160, corner_radius=9, font=_f(13, True),
                fg_color=COLORS["accent"] if activo else "transparent",
                hover_color="#0b8482" if activo else C_BORDER,
                text_color="#04110f" if activo else C_TEXT2
            ).pack(side="left", padx=4, pady=4)

        # ── Datos del cliente ──
        b = _panel(s, "Datos del cliente", "👤", COLORS["accent2"],
                   "Busca un cliente existente o escribe uno nuevo")
        self.e_cliente = _campo(b, "Cliente", lambda p: ClientePicker(
            p, self.db, placeholder="Escribe o busca (nombre, teléfono o ID)", libre=True),
            0, 0, 2, req=True)
        self.e_telefono = _campo(b, "Teléfono", lambda p: entry_field(
            p, placeholder="Se carga con el distribuidor"), 0, 2, 2)
        self.e_orden = _campo(b, "Orden de compra", lambda p: entry_field(
            p, placeholder="# de orden o compra"), 1, 0, 2)
        proveedores      = self.db.get_proveedores(solo_activos=True)
        prov_names       = ["— Sin distribuidor —"] + [p["nombre"] for p in proveedores]
        self.prov_map    = {p["nombre"]: p["id"]       for p in proveedores}
        self.prov_tel    = {p["nombre"]: p.get("telefono", "") for p in proveedores}
        self.e_proveedor = _campo(b, "Distribuidor", lambda p: _combo(p, prov_names), 1, 2, 2)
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

    def _notas_box(self, parent, alto=76):
        return ctk.CTkTextbox(parent, height=alto, fg_color=COLORS["input_bg"],
                              border_color=C_BORDER, border_width=1, font=_f(13),
                              text_color=C_TEXT, corner_radius=10)

    # ═══════════════════════════════════════════════════════════
    #  MODO SIMPLE
    # ═══════════════════════════════════════════════════════════
    def _build_single_area(self, s):
        plataformas       = self.db.get_plataformas(solo_activas=True)
        self.plat_map     = {p["nombre"]: p["id"]          for p in plataformas}
        self.plat_precio  = {p["nombre"]: p["precio_venta"] for p in plataformas}

        b = _panel(s, "Plataforma y acceso", "📺", COLORS["accent"],
                   "Qué se vende y los datos de la cuenta")
        self.e_plataforma = _campo(b, "Plataforma", lambda p: _combo(
            p, [x["nombre"] for x in plataformas] or ["—"]), 0, 0, 2, req=True)
        self.e_plataforma.configure(command=self._on_plataforma_change)
        self.e_perfil = _campo(b, "Perfil", lambda p: entry_field(p, placeholder="Perfil"), 0, 2)
        self.e_pin = _campo(b, "PIN", lambda p: entry_field(p, placeholder="PIN"), 0, 3)
        self.e_correo = _campo(b, "Correo / usuario", lambda p: entry_field(
            p, placeholder="correo@ejemplo.com"), 1, 0, 2)
        self.e_password = _campo(b, "Contraseña", lambda p: entry_field(
            p, placeholder="Contraseña"), 1, 2, 2)

        b = _panel(s, "Precio y fechas", "💲", COLORS["accent4"],
                   "El estado de pago es interno (no sale en la tirilla)")
        self.e_precio = _campo(b, "Precio de venta", lambda p: entry_field(
            p, placeholder="0.00"), 0, 0, req=True)
        self.e_fecha_act = _campo(b, "Fecha de activación", lambda p: DateEntryWidget(
            p, height=40, corner_radius=10), 0, 1)
        self.e_fecha_venc = _campo(b, "Fecha de vencimiento", lambda p: DateEntryWidget(
            p, height=40, corner_radius=10), 0, 2)
        self.estado_pago = _campo(b, "🔒 Estado de pago", lambda p: segmentado(
            p, ["pagada", "pendiente"], None), 0, 3)
        self.estado_pago.set("pagada")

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

        b = _panel(s, "Notas", "📝", COLORS["accent2"], "Opcional")
        self.e_notas = _campo(b, "Observaciones", lambda p: self._notas_box(p), 0, 0, 4)

        bf = ctk.CTkFrame(s, fg_color="transparent")
        bf.pack(fill="x", padx=28, pady=(4, 28))
        boton(bf, "💾  Guardar venta", self._guardar_simple, "primary", 190).pack(side="left", padx=(0, 8))
        boton(bf, "✕  Cancelar", self._limpiar, "ghost", 130).pack(side="left")

    # ═══════════════════════════════════════════════════════════
    #  MODO MÚLTIPLE
    # ═══════════════════════════════════════════════════════════
    def _build_multiple_area(self, s):
        if self.editing_item is not None:
            sec_title = f"Editando plataforma #{self.editing_item + 1} del pedido"
        else:
            sec_title = "Agregar plataforma al pedido"

        plataformas        = self.db.get_plataformas(solo_activas=True)
        self.plat_map      = {p["nombre"]: p["id"]          for p in plataformas}
        self.plat_precio_m = {p["nombre"]: p["precio_venta"] for p in plataformas}

        b = _panel(s, sec_title, "📺", COLORS["accent"],
                   "Rellena una plataforma y agrégala. Repite por cada una.")
        self.m_plataforma = _campo(b, "Plataforma", lambda p: _combo(
            p, [x["nombre"] for x in plataformas] or ["—"]), 0, 0, 2, req=True)
        self.m_plataforma.configure(command=self._on_m_plataforma_change)
        self.m_perfil = _campo(b, "Perfil", lambda p: entry_field(p, placeholder="Perfil"), 0, 2)
        self.m_pin = _campo(b, "PIN", lambda p: entry_field(p, placeholder="PIN"), 0, 3)
        self.m_correo = _campo(b, "Correo / usuario", lambda p: entry_field(
            p, placeholder="correo@ejemplo.com"), 1, 0, 2)
        self.m_password = _campo(b, "Contraseña", lambda p: entry_field(
            p, placeholder="Contraseña"), 1, 2, 2)
        self.m_precio = _campo(b, "Precio", lambda p: entry_field(p, placeholder="0.00"),
                               2, 0, req=True)
        self.m_fecha_act = _campo(b, "Fecha de activación", lambda p: DateEntryWidget(
            p, height=40, corner_radius=10), 2, 1)
        self.m_fecha_venc = _campo(b, "Fecha de vencimiento", lambda p: DateEntryWidget(
            p, height=40, corner_radius=10), 2, 2)
        self.m_estado = _campo(b, "🔒 Estado de pago", lambda p: segmentado(
            p, ["pagada", "pendiente"], None), 2, 3)
        self.m_estado.set("pagada")
        self.m_notas = _campo(b, "Notas de esta plataforma", lambda p: entry_field(
            p, placeholder="Opcional"), 3, 0, 4)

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
        add_f = ctk.CTkFrame(b, fg_color="transparent")
        add_f.grid(row=4, column=0, columnspan=4, sticky="w", padx=6, pady=(8, 4))
        if self.editing_item is not None:
            boton(add_f, "💾  Guardar cambios", self._guardar_edicion_item,
                  "primary", 180).pack(side="left", padx=(0, 8))
            boton(add_f, "✕  Cancelar edición", self._cancelar_edicion_item,
                  "ghost", 170).pack(side="left")
        else:
            boton(add_f, "➕  Agregar esta plataforma al pedido", self._agregar_item,
                  "primary", 290).pack(side="left")

        # Lista de plataformas
        lb = _panel(s, "Plataformas en este pedido", "🛒", COLORS["accent2"])
        self.items_frame = ctk.CTkFrame(lb, fg_color="transparent")
        self.items_frame.grid(row=0, column=0, columnspan=4, sticky="ew", padx=6)
        self._refresh_items_list()

        # Notas generales
        nb = _panel(s, "Notas generales del pedido", "📝", COLORS["accent4"], "Opcional")
        self.e_notas_gral = _campo(nb, "Observaciones", lambda p: self._notas_box(p, 64),
                                   0, 0, 4)

        bf = ctk.CTkFrame(s, fg_color="transparent")
        bf.pack(fill="x", padx=28, pady=(4, 28))
        boton(bf, "💾  Guardar pedido y generar tirilla", self._guardar_multiple,
              "primary", 330).pack(side="left", padx=(0, 8))
        boton(bf, "✕  Cancelar todo", self._limpiar, "ghost", 150).pack(side="left")

    # ═══════════════════════════════════════════════════════════
    #  LISTA DE ITEMS
    # ═══════════════════════════════════════════════════════════
    def _refresh_items_list(self):
        for w in self.items_frame.winfo_children():
            w.destroy()

        if not self.items_multiple:
            ctk.CTkLabel(self.items_frame,
                         text="Aún no agregaste ninguna plataforma. Rellena el formulario de arriba.",
                         font=_f(13), text_color=C_MUTED).pack(padx=16, pady=18)
            return

        # (encabezado, ancho mínimo)
        COLS = [("#", 34), ("PLATAFORMA", 150), ("CORREO", 170), ("CONTRASEÑA", 110),
                ("PIN", 60), ("PERFIL", 80), ("PRECIO", 90), ("VENCE", 100), ("", 96)]
        tabla = ctk.CTkFrame(self.items_frame, fg_color="transparent")
        tabla.pack(fill="x")
        for c, (txt, w) in enumerate(COLS):
            tabla.grid_columnconfigure(c, weight=1, minsize=w)
            ctk.CTkLabel(tabla, text=txt, font=_f(11, True), text_color=C_MUTED,
                         anchor="w").grid(row=0, column=c, sticky="ew", padx=8, pady=(4, 8))
        ctk.CTkFrame(tabla, height=1, fg_color=C_BORDER).grid(
            row=1, column=0, columnspan=len(COLS), sticky="ew")

        total = 0
        r = 2
        for i, item in enumerate(self.items_multiple):
            total += item.get("precio_venta", 0)
            vals = [
                str(i + 1),
                item.get("plat_nombre", "")[:18],
                item.get("correo_usuario", "")[:24],
                item.get("contrasena", "")[:14],
                item.get("pin", "")[:8],
                item.get("perfil", "")[:10],
                f"${item.get('precio_venta', 0):,.0f}",
                item.get("fecha_vencimiento", "") or "—",
            ]
            editando = (self.editing_item == i)
            for c, txt in enumerate(vals):
                ctk.CTkLabel(tabla, text=txt, font=_f(13, c in (1, 6)),
                             text_color=COLORS["accent3"] if editando else C_TEXT,
                             anchor="w").grid(row=r, column=c, sticky="ew", padx=8, pady=10)
            acc = ctk.CTkFrame(tabla, fg_color="transparent")
            acc.grid(row=r, column=len(vals), sticky="e", padx=4)
            ctk.CTkButton(acc, text="✏️", width=40, height=30, corner_radius=8,
                          fg_color=COLORS["accent"], hover_color="#0b8482", font=_f(12),
                          command=lambda ix=i: self._editar_item(ix)).pack(side="left", padx=2)
            ctk.CTkButton(acc, text="✕", width=40, height=30, corner_radius=8,
                          fg_color="transparent", border_width=1, border_color="#5a2a37",
                          hover_color="#3a1f29", text_color=C_BAD, font=_f(12, True),
                          command=lambda ix=i: self._quitar_item(ix)).pack(side="left", padx=2)
            ctk.CTkFrame(tabla, height=1, fg_color=C_BORDER).grid(
                row=r + 1, column=0, columnspan=len(COLS), sticky="ew")
            r += 2

        tf = ctk.CTkFrame(self.items_frame, fg_color=C_ROW, corner_radius=10)
        tf.pack(fill="x", pady=(10, 4))
        ctk.CTkLabel(tf, text=f"{len(self.items_multiple)} plataforma(s) en el pedido",
                     font=_f(13), text_color=C_TEXT2).pack(side="left", padx=16, pady=12)
        ctk.CTkLabel(tf, text=f"TOTAL   ${total:,.0f}", font=_f(18, True),
                     text_color=COLORS["accent3"]).pack(side="right", padx=18, pady=12)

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
def _combo(parent, values):
    return ctk.CTkComboBox(
        parent, values=values, height=40, corner_radius=10,
        fg_color=COLORS["input_bg"], border_color=C_BORDER, border_width=1,
        button_color=COLORS["accent"], button_hover_color="#0b8482",
        dropdown_fg_color=C_CARD, dropdown_hover_color=C_BORDER,
        font=_f(13), dropdown_font=_f(13), text_color=C_TEXT)

def _set_e(entry, value):
    entry.delete(0, "end")
    entry.insert(0, str(value or ""))