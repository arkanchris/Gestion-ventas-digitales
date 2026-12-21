import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox
from widgets import COLORS, days_remaining, DateEntryWidget
from cuenta_cobro import generar_cuenta_cobro
from cliente_ui import (boton, combo, encabezado, tabla, tile, habilitar_orden, _f,
                        C_CARD, C_BORDER, C_MUTED, C_TEXT2, C_BAD, C_WARN)
from views.dashboard import _dias, _fecha_corta


class DeudasView(ctk.CTkFrame):
    def __init__(self, parent, db, app):
        super().__init__(parent, fg_color=COLORS["bg_dark"], corner_radius=0)
        self.db  = db
        self.app = app
        self._build()
        self._load()

    def _build(self):
        encabezado(self, "Deudas", "Ventas pendientes de pago por distribuidor",
                   boton(self, "📄  Generar cuenta de cobro", self._generar_cuenta_cobro,
                         "primary", 220))

        # ── Resumen ──
        kp = ctk.CTkFrame(self, fg_color="transparent")
        kp.pack(fill="x", padx=28, pady=(10, 6))
        for i in range(3):
            kp.grid_columnconfigure(i, weight=1, uniform="k")
        self.k_cant = tile(kp, "⚠️", "Ventas pendientes", "0", C_WARN)
        self.k_cant.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.k_total = tile(kp, "💰", "Total por cobrar", "$0", C_BAD)
        self.k_total.grid(row=0, column=1, sticky="ew", padx=6)
        self.k_dist = tile(kp, "🏭", "Distribuidores con deuda", "0", COLORS["accent2"])
        self.k_dist.grid(row=0, column=2, sticky="ew", padx=(6, 0))

        # ── Filtros ──
        fcard = ctk.CTkFrame(self, fg_color=C_CARD, corner_radius=14,
                             border_width=1, border_color=C_BORDER)
        fcard.pack(fill="x", padx=28, pady=(4, 8))
        f1 = ctk.CTkFrame(fcard, fg_color="transparent")
        f1.pack(fill="x", padx=16, pady=(12, 6))

        def lbl(parent, t):
            ctk.CTkLabel(parent, text=t, font=_f(12), text_color=C_MUTED
                         ).pack(side="left", padx=(0, 6))

        lbl(f1, "Distribuidor")
        distribuidores = self.db.get_proveedores()
        self.dist_map = {"Todos": None}
        self.dist_map.update({p["nombre"]: p["id"] for p in distribuidores})
        self.dist_filter = combo(f1, list(self.dist_map.keys()), 200, lambda e: self._load())
        self.dist_filter.set("Todos")
        self.dist_filter.pack(side="left", padx=(0, 16))

        lbl(f1, "Plataforma")
        plataformas = self.db.get_plataformas()
        self.plat_map = {"Todas": None}
        self.plat_map.update({p["nombre"]: p["id"] for p in plataformas})
        self.plat_filter = combo(f1, list(self.plat_map.keys()), 190, lambda e: self._load())
        self.plat_filter.set("Todas")
        self.plat_filter.pack(side="left")

        self.count_label = ctk.CTkLabel(f1, text="", font=_f(12), text_color=C_MUTED)
        self.count_label.pack(side="right")

        f2 = ctk.CTkFrame(fcard, fg_color="transparent")
        f2.pack(fill="x", padx=16, pady=(0, 12))
        lbl(f2, "Desde")
        self.fecha_desde = DateEntryWidget(f2, width=120, height=36, corner_radius=10)
        self.fecha_desde.pack(side="left", padx=(0, 16))
        lbl(f2, "Hasta")
        self.fecha_hasta = DateEntryWidget(f2, width=120, height=36, corner_radius=10)
        self.fecha_hasta.pack(side="left", padx=(0, 16))
        boton(f2, "🔍  Filtrar", self._load, "primary", 110).pack(side="left", padx=(0, 6))
        boton(f2, "✕  Limpiar", self._limpiar_filtros, "ghost", 110).pack(side="left")

        # ── Acciones (abajo) ──
        act = ctk.CTkFrame(self, fg_color=C_CARD, corner_radius=14,
                           border_width=1, border_color=C_BORDER)
        act.pack(side="bottom", fill="x", padx=28, pady=(0, 14))
        ai = ctk.CTkFrame(act, fg_color="transparent")
        ai.pack(fill="x", padx=16, pady=12)
        boton(ai, "✅  Marcar seleccionada como pagada", self._marcar_pagada_una,
              "ghost", 270).pack(side="left", padx=(0, 6))
        boton(ai, "🔄  Actualizar", self._load, "ghost", 130).pack(side="left")
        boton(ai, "💰  Marcar lote como pagado", self._marcar_lote_pagado,
              "primary", 230).pack(side="right")
        ctk.CTkLabel(ai, text="Lote: elige distribuidor (y fechas) y márcalo de un clic",
                     font=_f(12), text_color=C_MUTED).pack(side="right", padx=14)

        # ── Tabla ──
        cols = [("factura", "#", 55, "center"), ("cliente", "CLIENTE", 150, "w"),
                ("telefono", "TELÉFONO", 110, "center"), ("plataforma", "PLATAFORMA", 160, "w"),
                ("distribuidor", "DISTRIBUIDOR", 120, "center"),
                ("f_activacion", "ACTIVACIÓN", 100, "center"), ("f_vence", "VENCE", 100, "center"),
                ("dias", "DÍAS", 80, "center"), ("precio", "PRECIO", 90, "e")]
        tf, self.tree = tabla(self, cols)
        tf.pack(fill="both", expand=True, padx=28, pady=(0, 8))
        self.tree.configure(selectmode="browse")
        habilitar_orden(self.tree, [c[0] for c in cols])
        self.tree.tag_configure("venc", foreground=C_BAD)

    # ═══════════════════════════════════════════════════════════
    #  DATOS
    # ═══════════════════════════════════════════════════════════
    def _get_filtros(self):
        filtros = {"estado_pago": "pendiente"}
        dist_id = self.dist_map.get(self.dist_filter.get())
        if dist_id:
            filtros["proveedor_id"] = dist_id
        plat_id = self.plat_map.get(self.plat_filter.get())
        if plat_id:
            filtros["plataforma_id"] = plat_id
        fd = self.fecha_desde.get().strip()
        fh = self.fecha_hasta.get().strip()
        if fd: filtros["fecha_desde"] = fd
        if fh: filtros["fecha_hasta"] = fh
        return filtros

    def _load(self, *_):
        deudas = self.db.get_ventas(self._get_filtros())
        total  = sum(d["precio_venta"] for d in deudas)
        self.k_cant.valor_label.configure(text=str(len(deudas)))
        self.k_total.valor_label.configure(text="${:,.0f}".format(total))
        self.k_dist.valor_label.configure(
            text=str(len({d.get("proveedor_nombre") for d in deudas if d.get("proveedor_nombre")})))
        self.count_label.configure(text=f"{len(deudas)} registros")

        self.tree.delete(*self.tree.get_children())
        for i, d in enumerate(deudas):
            days = days_remaining(d.get("fecha_vencimiento", ""))
            badge, _ = _dias(days)
            tags = ["evenrow" if i % 2 == 0 else "oddrow"]
            if days is not None and days < 0:
                tags.append("venc")
            self.tree.insert("", "end", iid=str(d["id"]), values=(
                f"#{d.get('numero_factura','—')}",
                d["cliente"],
                d.get("telefono", "") or "—",
                d.get("plataforma_nombre", "—"),
                d.get("proveedor_nombre") or "—",
                _fecha_corta(d.get("fecha_activacion", "")),
                _fecha_corta(d.get("fecha_vencimiento", "")),
                badge,
                f"${d['precio_venta']:,.0f}",
            ), tags=tuple(tags))

    def _limpiar_filtros(self):
        self.dist_filter.set("Todos")
        self.plat_filter.set("Todas")
        self.fecha_desde.set("")
        self.fecha_hasta.set("")
        self._load()

    # ═══════════════════════════════════════════════════════════
    #  MARCAR UNA VENTA
    # ═══════════════════════════════════════════════════════════
    def _marcar_pagada_una(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Sin selección",
                                   "Haz clic en una fila de la tabla para seleccionarla,\n"
                                   "luego presiona el botón.")
            return
        vid   = int(sel[0])
        venta = self.db.get_venta_by_id(vid)
        if not venta: return
        data = dict(venta)
        data["estado_pago"] = "pagada"
        self.db.update_venta(vid, data)
        messagebox.showinfo("✅", "Venta marcada como pagada.")
        self._load()

    # ═══════════════════════════════════════════════════════════
    #  MARCAR LOTE COMPLETO
    # ═══════════════════════════════════════════════════════════
    def _marcar_lote_pagado(self):
        dist_nombre = self.dist_filter.get()
        if dist_nombre == "Todos":
            messagebox.showwarning(
                "Selecciona un Distribuidor",
                "Para marcar un lote como pagado, primero selecciona\n"
                "un distribuidor específico en el filtro 'Distribuidor'.\n\n"
                "Opcionalmente define un rango de fechas y haz clic aquí.")
            return

        deudas = self.db.get_ventas(self._get_filtros())
        if not deudas:
            messagebox.showinfo("Sin deudas",
                f"No hay deudas pendientes para '{dist_nombre}'\n"
                "con los filtros actuales.")
            return

        total    = sum(d["precio_venta"] for d in deudas)
        cantidad = len(deudas)
        fd = self.fecha_desde.get().strip()
        fh = self.fecha_hasta.get().strip()

        if fd and fh:
            periodo = f"del {fd} al {fh}"
        elif fd:
            periodo = f"desde {fd}"
        elif fh:
            periodo = f"hasta {fh}"
        else:
            periodo = "todas las pendientes"

        plats     = list({d.get("plataforma_nombre", "") for d in deudas})
        plats_str = ", ".join(plats[:4])
        if len(plats) > 4:
            plats_str += f" y {len(plats)-4} más"

        confirmacion = messagebox.askyesno(
            "💰  Confirmar Pago por Lote",
            f"¿Marcar como PAGADAS las siguientes deudas?\n\n"
            f"  Distribuidor:  {dist_nombre}\n"
            f"  Período:       {periodo}\n"
            f"  Plataformas:   {plats_str}\n"
            f"  Cantidad:      {cantidad} ventas\n"
            f"  Total pagado:  ${total:,.0f}\n\n"
            f"Esta acción cambia {cantidad} ventas\n"
            f"de PENDIENTE → PAGADA.\n\n"
            f"¿Confirmas que el distribuidor ya pagó?"
        )
        if not confirmacion:
            return

        pagadas = 0
        for deuda in deudas:
            venta = self.db.get_venta_by_id(deuda["id"])
            if venta:
                data = dict(venta)
                data["estado_pago"] = "pagada"
                self.db.update_venta(deuda["id"], data)
                pagadas += 1

        messagebox.showinfo(
            "✅  Lote Marcado como Pagado",
            f"¡Listo! Se marcaron {pagadas} ventas como pagadas\n"
            f"del distribuidor {dist_nombre}.\n\n"
            f"Total registrado: ${total:,.0f}\n\n"
            f"Ya no aparecen en la lista de pendientes."
        )
        self._limpiar_filtros()

    # ═══════════════════════════════════════════════════════════
    #  CUENTA DE COBRO
    # ═══════════════════════════════════════════════════════════
    def _generar_cuenta_cobro(self):
        dist_nombre = self.dist_filter.get()
        if dist_nombre == "Todos":
            messagebox.showwarning(
                "Selecciona un Distribuidor",
                "Selecciona un distribuidor específico en el filtro\n"
                "y luego haz clic en Generar.")
            return

        deudas = self.db.get_ventas(self._get_filtros())
        if not deudas:
            messagebox.showinfo("Sin datos",
                f"No hay deudas pendientes para '{dist_nombre}'.")
            return

        config = self.db.get_config()
        generar_cuenta_cobro(
            distribuidor_nombre=dist_nombre,
            deudas=deudas,
            config=config,
            fecha_desde=self.fecha_desde.get().strip(),
            fecha_hasta=self.fecha_hasta.get().strip(),
        )