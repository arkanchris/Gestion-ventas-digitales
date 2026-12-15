import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox
from widgets import (COLORS, card, title_label, primary_btn, secondary_btn,
                     danger_btn, entry_field, DateEntryWidget, days_remaining,
                     icon_chip, pill_badge, _tint,
                     FONT_DISPLAY, FONT_BODY, FONT_MONO)
from datetime import date


def _cut(texto, n):
    """Recorta un texto largo con puntos suspensivos."""
    texto = str(texto or "—")
    return texto if len(texto) <= n else texto[:n - 1] + "…"


# ══════════════════════════════════════════════════════════════
#  VISTA PRINCIPAL
# ══════════════════════════════════════════════════════════════
class ReservasView(ctk.CTkFrame):
    def __init__(self, parent, db, app):
        super().__init__(parent, fg_color=COLORS["bg_dark"], corner_radius=0)
        self.db           = db
        self.app          = app
        self.selected_cid = None
        self._editing_perfil_id = None
        self._cuenta_ref        = None
        self._form_open         = False
        self._build()
        self._load_cuentas()

    def _build(self):
        hdr = ctk.CTkFrame(self, fg_color="transparent")
        hdr.pack(fill="x", padx=24, pady=(18, 4))
        title_label(hdr, "📒  Libro de Cuentas", size=22).pack(side="left")
        primary_btn(hdr, "➕  Nueva Cuenta",
                    command=self._abrir_form_nueva).pack(side="right")

        self.main = ctk.CTkFrame(self, fg_color="transparent")
        self.main.pack(fill="both", expand=True, padx=24, pady=(4, 16))
        self.main.grid_columnconfigure(0, weight=1, minsize=270)
        self.main.grid_columnconfigure(1, weight=3, minsize=520)
        self.main.grid_rowconfigure(0, weight=1)

        self._build_left()

        self.right_panel = ctk.CTkFrame(
            self.main, fg_color=COLORS["bg_card"], corner_radius=12)
        self.right_panel.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        self._show_empty_detail()

    # ─── Panel izquierdo ──────────────────────────────────────
    def _build_left(self):
        left = ctk.CTkFrame(self.main, fg_color="transparent")
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        left.grid_rowconfigure(1, weight=1)
        left.grid_columnconfigure(0, weight=1)

        sc = ctk.CTkFrame(left, fg_color=COLORS["bg_card"], corner_radius=14)
        sc.grid(row=0, column=0, sticky="ew", pady=(0, 8))

        # Fila 1: buscador (ocupa todo el ancho disponible)
        r1 = ctk.CTkFrame(sc, fg_color="transparent")
        r1.pack(fill="x", padx=12, pady=(12, 6))
        self.search_var = tk.StringVar()
        ctk.CTkLabel(r1, text="🔍", font=ctk.CTkFont(size=15),
                     text_color=COLORS["text_dim"]).pack(side="left", padx=(0, 8))
        entry_field(r1, placeholder="Buscar correo, orden o plataforma",
                    textvariable=self.search_var, height=34, width=60
                    ).pack(side="left", fill="x", expand=True)
        self.search_var.trace("w", lambda *a: self._load_cuentas())

        # Fila 2: filtro de plataforma + contador
        r2 = ctk.CTkFrame(sc, fg_color="transparent")
        r2.pack(fill="x", padx=12, pady=(0, 12))
        plataformas    = self.db.get_plataformas(solo_activas=True)
        self.fplat_map = {"Todas": None}
        self.fplat_map.update({p["nombre"]: p["id"] for p in plataformas})
        self.f_plat = ctk.CTkComboBox(
            r2, values=list(self.fplat_map.keys()),
            width=100, height=32, corner_radius=8,
            fg_color="#0a1620", border_color=COLORS["border"],
            button_color=COLORS["accent"],
            font=ctk.CTkFont(size=12), text_color=COLORS["text"],
            command=lambda e: self._load_cuentas())
        self.f_plat.set("Todas")
        self.f_plat.pack(side="left", fill="x", expand=True, padx=(0, 10))

        self.cnt_lbl = ctk.CTkLabel(r2, text="",
                                     font=ctk.CTkFont(family=FONT_DISPLAY, size=11, weight="bold"),
                                     text_color=COLORS["text_dim"])
        self.cnt_lbl.pack(side="right")

        self.list_frame = ctk.CTkScrollableFrame(
            left, fg_color=COLORS["bg_card"], corner_radius=14,
            scrollbar_button_color=COLORS["border"])
        self.list_frame.grid(row=1, column=0, sticky="nsew")
        self.list_frame.grid_columnconfigure(0, weight=1)
        self._cuenta_cards = {}

    # ─── Lista de cuentas ─────────────────────────────────────
    def _load_cuentas(self, *_):
        q       = self.search_var.get().strip()
        plat_id = self.fplat_map.get(self.f_plat.get())
        cuentas = self.db.get_cuentas_maestras(busqueda=q, plataforma_id=plat_id)
        self.cnt_lbl.configure(text=f"{len(cuentas)} cuenta" + ("" if len(cuentas) == 1 else "s"))

        for w in self.list_frame.winfo_children():
            w.destroy()
        self._cuenta_cards.clear()

        if not cuentas:
            ctk.CTkLabel(self.list_frame,
                         text="No hay cuentas registradas.\nHaz clic en '➕ Nueva Cuenta'.",
                         font=ctk.CTkFont(size=12),
                         text_color=COLORS["text_dim"],
                         justify="center").pack(pady=40)
            return

        for c in cuentas:
            self._make_list_card(c)

        if self.selected_cid:
            self._highlight_card(self.selected_cid)

    def _make_list_card(self, c):
        """Tarjeta compacta de cuenta: nombre + días, correo + ocupación,
        y una barrita de progreso de perfiles."""
        cid   = c["id"]
        total = c.get("total_perfiles", 0) or 0
        usado = c.get("perfiles_usados", 0) or 0
        dias  = days_remaining(c.get("fecha_caducidad", ""))

        if dias is None:   ind, badge = COLORS["text_dim"], "Sin fecha"
        elif dias < 0:     ind, badge = COLORS["red"],      "Vencida"
        elif dias <= 10:   ind, badge = COLORS["yellow"],   f"{dias} días"
        else:              ind, badge = COLORS["accent3"],  f"{dias} días"

        if usado > total:      use_color = COLORS["red"]       # pasada de cupo
        elif usado == total:   use_color = COLORS["accent2"]   # completa
        else:                  use_color = COLORS["accent3"]   # con cupos libres

        frame = ctk.CTkFrame(self.list_frame, fg_color="#0a1620",
                              corner_radius=12, border_width=1,
                              border_color=COLORS["border"])
        frame.pack(fill="x", padx=6, pady=4)
        frame.grid_columnconfigure(1, weight=1)

        # La barrita lleva altura explícita (si no, Tkinter le da 200 px)
        bar = ctk.CTkFrame(frame, fg_color=ind, corner_radius=3, width=4, height=40)
        bar.grid(row=0, column=0, rowspan=3, sticky="ns", padx=(10, 10), pady=12)

        ctk.CTkLabel(frame, text=_cut(c.get("plataforma_nombre", "—"), 24), anchor="w",
                     font=ctk.CTkFont(family=FONT_DISPLAY, size=13, weight="bold"),
                     text_color=COLORS["text"]
                     ).grid(row=0, column=1, sticky="w", pady=(10, 0))
        pill_badge(frame, badge, ind).grid(row=0, column=2, sticky="e",
                                            padx=(6, 12), pady=(10, 0))

        ctk.CTkLabel(frame, text=_cut(c.get("correo_usuario", "—"), 30), anchor="w",
                     font=ctk.CTkFont(size=11), text_color=COLORS["text_dim"]
                     ).grid(row=1, column=1, sticky="w", pady=(2, 0))
        ctk.CTkLabel(frame, text=f"👥 {usado}/{total}",
                     font=ctk.CTkFont(family=FONT_MONO, size=11, weight="bold"),
                     text_color=use_color
                     ).grid(row=1, column=2, sticky="e", padx=(6, 12), pady=(2, 0))

        prog = ctk.CTkProgressBar(frame, height=5, corner_radius=3,
                                   fg_color=COLORS["border"], progress_color=use_color)
        prog.set(min(usado / total, 1.0) if total > 0 else 0)
        prog.grid(row=2, column=1, columnspan=2, sticky="ew",
                  padx=(0, 12), pady=(8, 12))

        self._bind_click(frame, cid)
        self._cuenta_cards[cid] = frame

    def _bind_click(self, widget, cid):
        """Hace clicable la tarjeta completa (incluyendo todos sus hijos)."""
        try:
            widget.bind("<Button-1>", lambda e, cid=cid: self._select_cuenta(cid))
        except Exception:
            pass
        for ch in widget.winfo_children():
            self._bind_click(ch, cid)

    def _select_cuenta(self, cid):
        self.selected_cid = cid
        self._highlight_card(cid)
        cuenta = self.db.get_cuenta_maestra_by_id(cid)
        if cuenta:
            self._show_detail(cuenta)

    def _highlight_card(self, cid):
        for c_id, frame in self._cuenta_cards.items():
            try:
                if c_id == cid:
                    frame.configure(border_color=COLORS["accent"], fg_color="#123044")
                else:
                    frame.configure(border_color=COLORS["border"], fg_color="#0a1620")
            except: pass

    # ─── Panel derecho: DETALLE ───────────────────────────────
    def _show_empty_detail(self):
        for w in self.right_panel.winfo_children():
            w.destroy()
        ctk.CTkLabel(self.right_panel,
                     text="👆  Selecciona una cuenta\npara ver todos sus detalles",
                     font=ctk.CTkFont(size=14),
                     text_color=COLORS["text_dim"],
                     justify="center").place(relx=0.5, rely=0.5, anchor="center")

    def _show_detail(self, cuenta):
        for w in self.right_panel.winfo_children():
            w.destroy()

        cid   = cuenta["id"]
        total = cuenta.get("total_perfiles", 0) or 0
        usado = cuenta.get("perfiles_usados", 0) or 0
        dias  = days_remaining(cuenta.get("fecha_caducidad", ""))
        plat  = cuenta.get("plataforma_nombre", "—")
        orden = (cuenta.get("orden_compra") or "").strip()

        if dias is None:   dias_color, dias_txt = COLORS["text_dim"], "Sin fecha"
        elif dias < 0:     dias_color, dias_txt = COLORS["red"],     f"Vencida hace {abs(dias)} días"
        elif dias == 0:    dias_color, dias_txt = COLORS["red"],     "Vence HOY"
        elif dias <= 10:   dias_color, dias_txt = COLORS["yellow"],  f"{dias} días restantes"
        else:              dias_color, dias_txt = COLORS["accent3"], f"{dias} días restantes"

        self._form_open         = False
        self._editing_perfil_id = None
        self._cuenta_ref        = cuenta

        scroll = ctk.CTkScrollableFrame(self.right_panel, fg_color="transparent",
                                         scrollbar_button_color=COLORS["border"])
        scroll.pack(fill="both", expand=True)
        self._scroll = scroll

        # ══ TARJETA DE LA CUENTA ═════════════════════════════
        hdr = ctk.CTkFrame(scroll, fg_color="#0a141a", corner_radius=14)
        hdr.pack(fill="x", padx=14, pady=(14, 10))

        top = ctk.CTkFrame(hdr, fg_color="transparent")
        top.pack(fill="x", padx=16, pady=(16, 12))
        icon_chip(top, "📺", COLORS["accent"], size=46).pack(side="left")
        tbox = ctk.CTkFrame(top, fg_color="transparent")
        tbox.pack(side="left", padx=(12, 0))
        ctk.CTkLabel(tbox, text=plat, anchor="w",
                     font=ctk.CTkFont(family=FONT_DISPLAY, size=17, weight="bold"),
                     text_color=COLORS["text"]).pack(anchor="w")
        ctk.CTkLabel(tbox, text=f"Orden de compra  #{orden}" if orden else "Cuenta maestra",
                     anchor="w", font=ctk.CTkFont(size=11),
                     text_color=COLORS["text_dim"]).pack(anchor="w")
        pill_badge(top, dias_txt, dias_color).pack(side="right")

        ctk.CTkFrame(hdr, fg_color=COLORS["border"], height=1
                     ).pack(fill="x", padx=16)

        # Credenciales (con botón copiar)
        creds = ctk.CTkFrame(hdr, fg_color="transparent")
        creds.pack(fill="x", padx=16, pady=(10, 4))
        self._cred_row(creds, "📧", "CORREO / USUARIO", cuenta.get("correo_usuario") or "—")
        self._cred_row(creds, "🔑", "CONTRASEÑA",       cuenta.get("contrasena") or "—")

        # Fechas
        fechas = ctk.CTkFrame(hdr, fg_color="transparent")
        fechas.pack(fill="x", padx=16, pady=(4, 4))
        fechas.grid_columnconfigure(0, weight=1, uniform="f")
        fechas.grid_columnconfigure(1, weight=1, uniform="f")
        for i, (lbl, val) in enumerate([
                ("📅  FECHA DE COMPRA",      cuenta.get("fecha_creacion") or "—"),
                ("⏳  FECHA DE VENCIMIENTO", cuenta.get("fecha_caducidad") or "—")]):
            box = ctk.CTkFrame(fechas, fg_color="#0a1620", corner_radius=10)
            box.grid(row=0, column=i, sticky="ew", padx=(0, 4) if i == 0 else (4, 0))
            ctk.CTkLabel(box, text=lbl, anchor="w",
                         font=ctk.CTkFont(family=FONT_DISPLAY, size=10, weight="bold"),
                         text_color=COLORS["text_dim"]).pack(anchor="w", padx=12, pady=(8, 0))
            ctk.CTkLabel(box, text=val, anchor="w",
                         font=ctk.CTkFont(family=FONT_MONO, size=14, weight="bold"),
                         text_color=COLORS["text"]).pack(anchor="w", padx=12, pady=(0, 8))

        # Notas de la cuenta
        notas = (cuenta.get("notas") or "").strip()
        if notas:
            n_box = ctk.CTkFrame(hdr, fg_color="#142a28", corner_radius=10)
            n_box.pack(fill="x", padx=16, pady=(8, 4))
            ctk.CTkLabel(n_box, text=f"📝  {notas}", anchor="w", justify="left",
                         font=ctk.CTkFont(size=12), text_color="#b9f3e8",
                         wraplength=420).pack(anchor="w", padx=12, pady=8)

        # Acciones de la cuenta
        acc = ctk.CTkFrame(hdr, fg_color="transparent")
        acc.pack(fill="x", padx=16, pady=(8, 16))
        ctk.CTkButton(acc, text="✏  Editar cuenta", height=32, corner_radius=8,
                      command=lambda: self._abrir_form_editar(cuenta),
                      fg_color=COLORS["accent"], hover_color="#0b8482",
                      text_color="#04110f",
                      font=ctk.CTkFont(size=12, weight="bold")
                      ).pack(side="left", padx=(0, 8))
        ctk.CTkButton(acc, text="🗑  Eliminar cuenta", height=32, corner_radius=8,
                      command=lambda: self._eliminar_cuenta(cid),
                      fg_color=_tint(COLORS["red"], 0.18, "#0a141a"),
                      hover_color=_tint(COLORS["red"], 0.40, "#0a141a"),
                      text_color=COLORS["red"],
                      font=ctk.CTkFont(size=12, weight="bold")
                      ).pack(side="left")

        # ══ SECCIÓN PERFILES ═════════════════════════════════
        ph = ctk.CTkFrame(scroll, fg_color="transparent")
        ph.pack(fill="x", padx=16, pady=(6, 2))
        ctk.CTkLabel(ph, text="Perfiles", anchor="w",
                     font=ctk.CTkFont(family=FONT_DISPLAY, size=16, weight="bold"),
                     text_color=COLORS["text"]).pack(side="left")
        self._btn_toggle_form = ctk.CTkButton(
            ph, text="➕  Agregar perfil", height=32, width=150, corner_radius=8,
            command=self._on_toggle_click,
            fg_color=COLORS["accent"], hover_color="#0b8482",
            text_color="#04110f", font=ctk.CTkFont(size=12, weight="bold"))
        self._btn_toggle_form.pack(side="right")

        self._uso_lbl = ctk.CTkLabel(scroll, text="", anchor="w",
                                      font=ctk.CTkFont(size=12),
                                      text_color=COLORS["text_dim"])
        self._uso_lbl.pack(fill="x", padx=16, pady=(0, 4))
        self._uso_prog = ctk.CTkProgressBar(scroll, height=6, corner_radius=3,
                                             fg_color=COLORS["border"],
                                             progress_color=COLORS["accent3"])
        self._uso_prog.pack(fill="x", padx=16, pady=(0, 12))

        # Formulario (oculto hasta que se pida)
        self._form_card = self._build_form(scroll)

        # Lista de perfiles
        self._perfiles_container = ctk.CTkFrame(scroll, fg_color="transparent")
        self._perfiles_container.pack(fill="x", padx=14, pady=(0, 16))
        self._render_perfiles(cid)

    # ─── Fila "etiqueta + valor + copiar" ─────────────────────
    def _cred_row(self, parent, icon, label, value):
        row = ctk.CTkFrame(parent, fg_color="#0a1620", corner_radius=10)
        row.pack(fill="x", pady=4)
        row.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(row, text=icon, font=ctk.CTkFont(size=16)
                     ).grid(row=0, column=0, rowspan=2, padx=(14, 10), pady=8)
        ctk.CTkLabel(row, text=label, anchor="w",
                     font=ctk.CTkFont(family=FONT_DISPLAY, size=10, weight="bold"),
                     text_color=COLORS["text_dim"]
                     ).grid(row=0, column=1, sticky="w", pady=(8, 0))
        ctk.CTkLabel(row, text=value, anchor="w",
                     font=ctk.CTkFont(family=FONT_MONO, size=13, weight="bold"),
                     text_color=COLORS["text"]
                     ).grid(row=1, column=1, sticky="w", pady=(0, 8))
        if value and value != "—":
            btn = ctk.CTkButton(row, text="Copiar", width=62, height=28, corner_radius=8,
                                fg_color=COLORS["border"], hover_color=COLORS["accent"],
                                text_color=COLORS["text"], font=ctk.CTkFont(size=11))
            btn.configure(command=lambda v=value, b=btn: self._copiar(v, b))
            btn.grid(row=0, column=2, rowspan=2, padx=12)

    def _copiar(self, texto, btn):
        try:
            self.clipboard_clear()
            self.clipboard_append(texto)
        except Exception:
            return
        btn.configure(text="✓ Listo")
        def _volver():
            try: btn.configure(text="Copiar")
            except Exception: pass
        btn.after(1200, _volver)

    # ─── Formulario agregar / editar perfil (colapsable) ──────
    def _build_form(self, parent):
        card_ = ctk.CTkFrame(parent, fg_color="#0a141a", corner_radius=14,
                             border_width=1, border_color=COLORS["accent2"])
        self._add_lbl = ctk.CTkLabel(
            card_, text="➕  Nuevo perfil", anchor="w",
            font=ctk.CTkFont(family=FONT_DISPLAY, size=14, weight="bold"),
            text_color=COLORS["accent2"])
        self._add_lbl.pack(fill="x", padx=16, pady=(14, 8))

        form = ctk.CTkFrame(card_, fg_color="transparent")
        form.pack(fill="x", padx=16, pady=(0, 16))
        form.grid_columnconfigure(1, weight=1)

        def lbl(txt, r, c, **kw):
            ctk.CTkLabel(form, text=txt, anchor="w",
                         font=ctk.CTkFont(family=FONT_DISPLAY, size=10, weight="bold"),
                         text_color=COLORS["text_dim"]
                         ).grid(row=r, column=c, sticky="w", **kw)

        # Fila 1: # perfil | cliente | PIN
        lbl("# PERFIL",   0, 0)
        lbl("ASIGNADO A", 0, 1, padx=(10, 0))
        lbl("PIN",        0, 2, padx=(10, 0))
        self._e_num = entry_field(form, placeholder="1", width=70)
        self._e_num.grid(row=1, column=0, sticky="ew", pady=(3, 12))
        self._e_cli = entry_field(form, placeholder="Nombre del cliente")
        self._e_cli.grid(row=1, column=1, sticky="ew", padx=(10, 0), pady=(3, 12))
        self._e_pin = entry_field(form, placeholder="PIN", width=100)
        self._e_pin.grid(row=1, column=2, sticky="ew", padx=(10, 0), pady=(3, 12))

        # Fila 2: fechas
        dates = ctk.CTkFrame(form, fg_color="transparent")
        dates.grid(row=2, column=0, columnspan=3, sticky="ew")
        dates.grid_columnconfigure(0, weight=1, uniform="d")
        dates.grid_columnconfigure(1, weight=1, uniform="d")
        ctk.CTkLabel(dates, text="FECHA DE INICIO", anchor="w",
                     font=ctk.CTkFont(family=FONT_DISPLAY, size=10, weight="bold"),
                     text_color=COLORS["text_dim"]).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(dates, text="FECHA DE FIN", anchor="w",
                     font=ctk.CTkFont(family=FONT_DISPLAY, size=10, weight="bold"),
                     text_color=COLORS["text_dim"]).grid(row=0, column=1, sticky="w", padx=(10, 0))
        self._e_fi = DateEntryWidget(dates)
        self._e_fi.grid(row=1, column=0, sticky="ew", pady=(3, 12))
        self._e_fi.set(date.today().strftime("%Y-%m-%d"))
        self._e_ff = DateEntryWidget(dates)
        self._e_ff.grid(row=1, column=1, sticky="ew", padx=(10, 0), pady=(3, 12))

        # Fila 3: notas
        lbl("NOTAS (OPCIONAL)", 3, 0, columnspan=3)
        self._e_notas_perfil = ctk.CTkTextbox(
            form, height=52, fg_color="#0a1620",
            border_color=COLORS["border"], border_width=1,
            font=ctk.CTkFont(size=12), text_color=COLORS["text"], corner_radius=8)
        self._e_notas_perfil.grid(row=4, column=0, columnspan=3, sticky="ew", pady=(3, 14))

        # Fila 4: botones
        btnrow = ctk.CTkFrame(form, fg_color="transparent")
        btnrow.grid(row=5, column=0, columnspan=3, sticky="w")
        self._btn_add_p = ctk.CTkButton(
            btnrow, text="➕  Agregar perfil", command=self._guardar_perfil,
            height=36, corner_radius=8, width=150,
            fg_color=COLORS["accent"], hover_color="#0b8482",
            font=ctk.CTkFont(size=12, weight="bold"), text_color="#04110f")
        self._btn_add_p.pack(side="left", padx=(0, 8))
        self._btn_cancel_p = ctk.CTkButton(
            btnrow, text="Cancelar", command=self._cancelar_perfil,
            height=36, corner_radius=8, width=100,
            fg_color=COLORS["border"], hover_color="#22405c",
            font=ctk.CTkFont(size=12), text_color=COLORS["text"])
        self._btn_cancel_p.pack(side="left")
        return card_

    def _on_toggle_click(self):
        if self._form_open:
            self._cancelar_perfil()
        else:
            self._toggle_form(True)
            try: self._e_num.focus()
            except Exception: pass

    def _toggle_form(self, show):
        if show and not self._form_open:
            self._form_card.pack(fill="x", padx=14, pady=(0, 12),
                                 before=self._perfiles_container)
            self._form_open = True
            self._btn_toggle_form.configure(
                text="✕  Cerrar", fg_color=COLORS["border"],
                hover_color="#22405c", text_color=COLORS["text"])
        elif not show and self._form_open:
            self._form_card.pack_forget()
            self._form_open = False
            self._btn_toggle_form.configure(
                text="➕  Agregar perfil", fg_color=COLORS["accent"],
                hover_color="#0b8482", text_color="#04110f")

    def _scroll_to_form(self):
        """Lleva la vista hasta el formulario (útil al pulsar Editar
        estando abajo en la lista)."""
        try:
            self.update_idletasks()
            total_h = max(self._scroll.winfo_height(), 1)
            y = max(self._form_card.winfo_y() - 16, 0)
            self._scroll._parent_canvas.yview_moveto(min(y / total_h, 1.0))
        except Exception:
            pass

    # ─── Uso de perfiles (texto + barra), siempre al día ──────
    def _update_uso(self, n, total):
        libres = total - n
        if n > total:
            txt, col = f"⚠  {n} de {total} ocupados · excedido por {n - total}", COLORS["red"]
        elif total > 0 and libres == 0:
            txt, col = f"{n} de {total} ocupados · cuenta completa", COLORS["accent2"]
        else:
            txt, col = f"{n} de {total} ocupados · {libres} disponibles", COLORS["accent3"]
        self._uso_lbl.configure(text=txt, text_color=col)
        self._uso_prog.configure(progress_color=col)
        self._uso_prog.set(min(n / total, 1.0) if total > 0 else 0)

    # ─── Lista de perfiles ────────────────────────────────────
    def _render_perfiles(self, cid):
        for w in self._perfiles_container.winfo_children():
            w.destroy()

        perfiles = self.db.get_perfiles_cuenta(cid)
        total    = self._cuenta_ref.get("total_perfiles", 0) or 0
        self.db.update_perfiles_usados(cid, len(perfiles))
        self._update_uso(len(perfiles), total)

        if not perfiles:
            empty = ctk.CTkFrame(self._perfiles_container, fg_color="#0a141a",
                                  corner_radius=14, border_width=1,
                                  border_color=COLORS["border"])
            empty.pack(fill="x", pady=4)
            ctk.CTkLabel(empty, text="👥", font=ctk.CTkFont(size=28)).pack(pady=(18, 2))
            ctk.CTkLabel(empty, text="Aún no hay perfiles asignados",
                         font=ctk.CTkFont(family=FONT_DISPLAY, size=13, weight="bold"),
                         text_color=COLORS["text"]).pack()
            ctk.CTkLabel(empty, text="Pulsa  “Agregar perfil”  para registrar el primero.",
                         font=ctk.CTkFont(size=12),
                         text_color=COLORS["text_dim"]).pack(pady=(2, 18))
            return

        for p in perfiles:
            self._perfil_row(p)

    def _perfil_row(self, p):
        pid  = p["id"]
        dias = days_remaining(p.get("fecha_fin", ""))

        if dias is None:   d_color, d_txt = COLORS["text_dim"], "Sin fecha"
        elif dias < 0:     d_color, d_txt = COLORS["red"],      f"Vencido hace {abs(dias)}d"
        elif dias == 0:    d_color, d_txt = COLORS["red"],      "Vence hoy"
        elif dias <= 5:    d_color, d_txt = COLORS["red"],      f"{dias} días"
        elif dias <= 15:   d_color, d_txt = COLORS["yellow"],   f"{dias} días"
        else:              d_color, d_txt = COLORS["accent3"],  f"{dias} días"

        row = ctk.CTkFrame(self._perfiles_container, fg_color="#0a141a",
                            corner_radius=12, border_width=1,
                            border_color=COLORS["border"])
        row.pack(fill="x", pady=4)
        row.grid_columnconfigure(1, weight=1)

        # Chip con el número de perfil
        num = str(p.get("numero_perfil", "?"))
        chip = ctk.CTkFrame(row, width=46, height=46, corner_radius=12,
                             fg_color=_tint(COLORS["accent2"], 0.22, "#0a141a"))
        chip.grid(row=0, column=0, rowspan=2, padx=(12, 10), pady=12)
        chip.pack_propagate(False)
        ctk.CTkLabel(chip, text=_cut(num, 5),
                     font=ctk.CTkFont(family=FONT_MONO, size=13 if len(num) <= 3 else 10,
                                      weight="bold"),
                     text_color=COLORS["accent2"]).place(relx=0.5, rely=0.5, anchor="center")

        # Nombre del cliente
        ctk.CTkLabel(row, text=p.get("cliente_asignado") or "—", anchor="w",
                     font=ctk.CTkFont(size=14, weight="bold"),
                     text_color=COLORS["text"]
                     ).grid(row=0, column=1, sticky="w", pady=(12, 0))

        # Días restantes + acciones
        pill_badge(row, d_txt, d_color).grid(row=0, column=2, sticky="e", padx=(6, 8), pady=(10, 0))
        btns = ctk.CTkFrame(row, fg_color="transparent")
        btns.grid(row=0, column=3, sticky="e", padx=(0, 12), pady=(10, 0))
        ctk.CTkButton(btns, text="✏ Editar", width=70, height=28, corner_radius=8,
                      command=lambda p=p: self._editar_perfil_inline(p),
                      fg_color=_tint(COLORS["accent"], 0.25, "#0a141a"),
                      hover_color=COLORS["accent"], text_color="#7fe0d3",
                      font=ctk.CTkFont(size=11, weight="bold")
                      ).pack(side="left", padx=(0, 6))
        ctk.CTkButton(btns, text="🗑", width=34, height=28, corner_radius=8,
                      command=lambda pid=pid: self._eliminar_perfil(pid),
                      fg_color=_tint(COLORS["red"], 0.20, "#0a141a"),
                      hover_color=_tint(COLORS["red"], 0.45, "#0a141a"),
                      text_color=COLORS["red"], font=ctk.CTkFont(size=12)
                      ).pack(side="left")

        # Línea de detalle: PIN + fechas
        pin   = p.get("pin_perfil") or "—"
        f_ini = p.get("fecha_inicio") or "—"
        f_fin = p.get("fecha_fin") or "—"
        ctk.CTkLabel(row, text=f"PIN  {pin}     {f_ini}  →  {f_fin}", anchor="w",
                     font=ctk.CTkFont(family=FONT_MONO, size=11),
                     text_color=COLORS["text_dim"]
                     ).grid(row=1, column=1, columnspan=3, sticky="w",
                            pady=(2, 12), padx=(0, 12))

        # Nota del perfil
        nota = (p.get("notas") or "").strip()
        if nota:
            nbox = ctk.CTkFrame(row, fg_color=_tint(COLORS["accent3"], 0.10, "#0a141a"),
                                 corner_radius=8)
            nbox.grid(row=2, column=0, columnspan=4, sticky="ew", padx=12, pady=(0, 12))
            ctk.CTkLabel(nbox, text=f"📝  {nota}", anchor="w", justify="left",
                         font=ctk.CTkFont(size=11), text_color="#b9f3e8",
                         wraplength=430).pack(anchor="w", padx=10, pady=6)

    # ─── CRUD perfiles ────────────────────────────────────────
    def _guardar_perfil(self):
        num = self._e_num.get().strip()
        cli = self._e_cli.get().strip()
        if not num:
            messagebox.showerror("Error", "El número de perfil es obligatorio."); return
        if not cli:
            messagebox.showerror("Error", "El nombre del cliente es obligatorio."); return

        data = {
            "cuenta_maestra_id": self._cuenta_ref["id"],
            "numero_perfil":     num,
            "nombre_perfil":     "",
            "cliente_asignado":  cli,
            "pin_perfil":        self._e_pin.get().strip(),
            "fecha_inicio":      self._e_fi.get(),
            "fecha_fin":         self._e_ff.get(),
            "telefono_cliente":  "",
            "notas":             self._e_notas_perfil.get("1.0", "end").strip(),
        }
        if self._editing_perfil_id:
            self.db.update_perfil_cuenta(self._editing_perfil_id, data)
        else:
            self.db.add_perfil_cuenta(data)

        self._cancelar_perfil()              # limpia y cierra el formulario
        self._render_perfiles(self._cuenta_ref["id"])
        self._load_cuentas()

    def _editar_perfil_inline(self, p):
        self._editing_perfil_id = p["id"]
        self._toggle_form(True)
        self._add_lbl.configure(text="✏️  Editando perfil")
        self._btn_add_p.configure(text="💾  Guardar cambios", fg_color="#4c3fa8",
                                   hover_color="#3c3186", text_color="white")
        self._e_num.delete(0, "end"); self._e_num.insert(0, str(p.get("numero_perfil", "")))
        self._e_cli.delete(0, "end"); self._e_cli.insert(0, str(p.get("cliente_asignado", "")))
        self._e_pin.delete(0, "end"); self._e_pin.insert(0, str(p.get("pin_perfil", "") or ""))
        self._e_fi.set(p.get("fecha_inicio", "") or "")
        self._e_ff.set(p.get("fecha_fin", "") or "")
        self._e_notas_perfil.delete("1.0", "end")
        self._e_notas_perfil.insert("1.0", p.get("notas", "") or "")
        self.after(60, self._scroll_to_form)

    def _reset_form(self):
        self._editing_perfil_id = None
        self._add_lbl.configure(text="➕  Nuevo perfil")
        self._btn_add_p.configure(text="➕  Agregar perfil", fg_color=COLORS["accent"],
                                   hover_color="#0b8482", text_color="#04110f")
        for e in (self._e_num, self._e_cli, self._e_pin):
            e.delete(0, "end")
        self._e_fi.set(date.today().strftime("%Y-%m-%d"))
        self._e_ff.set("")
        self._e_notas_perfil.delete("1.0", "end")

    def _cancelar_perfil(self):
        self._reset_form()
        self._toggle_form(False)

    def _eliminar_perfil(self, pid):
        if messagebox.askyesno("Confirmar", "¿Eliminar este perfil?"):
            self.db.delete_perfil_cuenta(pid)
            self._render_perfiles(self._cuenta_ref["id"])
            self._load_cuentas()

    # ─── Cuenta CRUD ──────────────────────────────────────────
    def _abrir_form_nueva(self):
        CuentaFormWindow(self, self.db, cuenta=None,
                         on_save=self._on_cuenta_guardada)

    def _abrir_form_editar(self, cuenta):
        CuentaFormWindow(self, self.db, cuenta=cuenta,
                         on_save=self._on_cuenta_guardada)

    def _on_cuenta_guardada(self, cid):
        self._load_cuentas()
        self.selected_cid = cid
        cuenta = self.db.get_cuenta_maestra_by_id(cid)
        if cuenta:
            self._show_detail(cuenta)
            self._highlight_card(cid)

    def _eliminar_cuenta(self, cid):
        if messagebox.askyesno("Confirmar",
                               "¿Eliminar esta cuenta y todos sus perfiles?\n\n"
                               "Esta acción no se puede deshacer."):
            self.db.delete_cuenta_maestra(cid)
            self.selected_cid = None
            self._load_cuentas()
            self._show_empty_detail()


# ══════════════════════════════════════════════════════════════
#  FORMULARIO MODAL NUEVA / EDITAR CUENTA  (sin campo PIN)
# ══════════════════════════════════════════════════════════════
class CuentaFormWindow(ctk.CTkToplevel):
    def __init__(self, parent, db, cuenta=None, on_save=None):
        super().__init__(parent)
        self.db      = db
        self.cuenta  = cuenta
        self.on_save = on_save
        self.editing = cuenta is not None

        self.title("Editar Cuenta" if self.editing else "Nueva Cuenta")
        self.geometry("500x560")
        self.resizable(False, True)
        self.configure(fg_color=COLORS["bg_dark"])
        self.grab_set()

        self._build()
        if self.editing:
            self._prefill()

    def _build(self):
        scroll = ctk.CTkScrollableFrame(self, fg_color=COLORS["bg_dark"],
                                         corner_radius=0,
                                         scrollbar_button_color=COLORS["border"])
        scroll.pack(fill="both", expand=True)

        ctk.CTkLabel(scroll,
                     text="✏️  Editar Cuenta" if self.editing else "➕  Nueva Cuenta",
                     font=ctk.CTkFont(size=16, weight="bold"),
                     text_color="#ffffff").pack(anchor="w", padx=20, pady=(16,12))

        def lbl(txt):
            ctk.CTkLabel(scroll, text=txt, anchor="w",
                         font=ctk.CTkFont(size=12),
                         text_color=COLORS["text_dim"]
                         ).pack(anchor="w", padx=20, pady=(8,2))

        lbl("Plataforma *")
        plataformas   = self.db.get_plataformas(solo_activas=True)
        plat_names    = [p["nombre"] for p in plataformas]
        self.plat_map = {p["nombre"]: p["id"] for p in plataformas}
        self.e_plat   = ctk.CTkComboBox(
            scroll, values=plat_names or ["— Crea plataformas primero —"],
            height=36, corner_radius=8,
            fg_color="#0a1620", border_color=COLORS["border"],
            button_color=COLORS["accent"],
            font=ctk.CTkFont(size=13), text_color="#ffffff")
        self.e_plat.pack(fill="x", padx=20, pady=(0,4))

        lbl("Correo / Usuario *")
        self.e_correo = entry_field(scroll, placeholder="correo@ejemplo.com")
        self.e_correo.pack(fill="x", padx=20, pady=(0,4))

        lbl("Contraseña")
        self.e_pass = entry_field(scroll, placeholder="Contraseña de la cuenta")
        self.e_pass.pack(fill="x", padx=20, pady=(0,4))

        lbl("Orden de compra")
        self.e_orden = entry_field(scroll, placeholder="# orden del proveedor")
        self.e_orden.pack(fill="x", padx=20, pady=(0,4))

        ctk.CTkFrame(scroll, height=1,
                     fg_color=COLORS["border"]).pack(fill="x", padx=20, pady=12)
        ctk.CTkLabel(scroll, text="¿Cuántos perfiles tiene esta cuenta?",
                     font=ctk.CTkFont(size=13, weight="bold"),
                     text_color=COLORS["accent2"]).pack(anchor="w", padx=20)
        ctk.CTkLabel(scroll, text="Ej: Netflix = 5, Disney = 7",
                     font=ctk.CTkFont(size=11),
                     text_color=COLORS["text_dim"]).pack(anchor="w", padx=20, pady=(2,4))
        self.e_perfiles = entry_field(scroll, placeholder="Ej: 5")
        self.e_perfiles.pack(fill="x", padx=20, pady=(0,4))
        ctk.CTkFrame(scroll, height=1,
                     fg_color=COLORS["border"]).pack(fill="x", padx=20, pady=12)

        lbl("Fecha de compra")
        self.e_f_ini = DateEntryWidget(scroll)
        self.e_f_ini.pack(fill="x", padx=20, pady=(0,4))
        if not self.editing:
            self.e_f_ini.set(date.today().strftime("%Y-%m-%d"))

        lbl("Fecha de vencimiento")
        self.e_f_fin = DateEntryWidget(scroll)
        self.e_f_fin.pack(fill="x", padx=20, pady=(0,4))

        lbl("Notas (opcional)")
        self.e_notas = ctk.CTkTextbox(scroll, height=65, fg_color="#0a1620",
                                       border_color=COLORS["border"], border_width=1,
                                       font=ctk.CTkFont(size=12), text_color="#ffffff",
                                       corner_radius=8)
        self.e_notas.pack(fill="x", padx=20, pady=(0,8))

        bf = ctk.CTkFrame(scroll, fg_color="transparent")
        bf.pack(fill="x", padx=20, pady=(4,20))
        primary_btn(bf, "💾  Guardar",
                    command=self._guardar).pack(side="left", padx=(0,8))
        secondary_btn(bf, "✕  Cancelar",
                      command=self.destroy).pack(side="left")

    def _prefill(self):
        c     = self.cuenta
        plats = self.db.get_plataformas(solo_activas=True)
        for p in plats:
            if p["id"] == c.get("plataforma_id"):
                self.e_plat.set(p["nombre"]); break
        def _s(e, v): e.delete(0,"end"); e.insert(0, str(v or ""))
        _s(self.e_correo,   c.get("correo_usuario",""))
        _s(self.e_pass,     c.get("contrasena",""))
        _s(self.e_orden,    c.get("orden_compra",""))
        _s(self.e_perfiles, c.get("total_perfiles",""))
        self.e_f_ini.set(c.get("fecha_creacion",""))
        self.e_f_fin.set(c.get("fecha_caducidad",""))
        self.e_notas.delete("1.0","end")
        self.e_notas.insert("1.0", c.get("notas",""))

    def _guardar(self):
        plat_n  = self.e_plat.get()
        plat_id = self.plat_map.get(plat_n)
        if not plat_id:
            messagebox.showerror("Error", "Selecciona una plataforma válida."); return
        correo = self.e_correo.get().strip()
        if not correo:
            messagebox.showerror("Error", "El correo/usuario es obligatorio."); return
        try:    total_p = int(self.e_perfiles.get() or 0)
        except: total_p = 0

        data = {
            "plataforma_id":   plat_id,
            "correo_usuario":  correo,
            "contrasena":      self.e_pass.get().strip(),
            "pin":             "",          # PIN ya no va en cuenta
            "orden_compra":    self.e_orden.get().strip(),
            "total_perfiles":  total_p,
            "fecha_creacion":  self.e_f_ini.get(),
            "fecha_caducidad": self.e_f_fin.get(),
            "proveedor_id":    None,
            "notas":           self.e_notas.get("1.0","end").strip(),
        }

        if self.editing:
            self.db.update_cuenta_maestra(self.cuenta["id"], data)
            cid = self.cuenta["id"]
        else:
            self.db.add_cuenta_maestra(data)
            cuentas = self.db.get_cuentas_maestras(busqueda=correo)
            cid = cuentas[0]["id"] if cuentas else None

        self.destroy()
        if self.on_save and cid:
            self.on_save(cid)