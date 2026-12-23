import customtkinter as ctk
import tkinter as tk
from datetime import date, datetime, timedelta

from widgets import COLORS, DateEntryWidget
from cliente_ui import (boton, combo, encabezado, tabla, tile, habilitar_orden, zebra, _f,
                        C_CARD, C_BORDER, C_ROW, C_TEXT, C_TEXT2, C_MUTED, C_OK, C_WARN, C_BAD)
from views.dashboard import _fecha_corta

def money(v):
    try:
        v = float(v or 0)
    except (TypeError, ValueError):
        v = 0.0
    return ("-$" if v < 0 else "$") + "{:,.0f}".format(abs(v))


PERIODOS = ["Hoy", "Ayer", "Esta semana", "Semana pasada",
            "Este mes", "Mes pasado", "Este año", "Todo"]


def rango_periodo(nombre, hoy=None):
    """(desde, hasta) como 'YYYY-MM-DD' inclusivos. Semana = lunes a domingo."""
    hoy = hoy or date.today()
    lun = hoy - timedelta(days=hoy.weekday())
    p_mes = hoy.replace(day=1)
    u_mes_ant = p_mes - timedelta(days=1)
    r = {
        "Hoy": (hoy, hoy),
        "Ayer": (hoy - timedelta(days=1), hoy - timedelta(days=1)),
        "Esta semana": (lun, hoy),
        "Semana pasada": (lun - timedelta(days=7), lun - timedelta(days=1)),
        "Este mes": (p_mes, hoy),
        "Mes pasado": (u_mes_ant.replace(day=1), u_mes_ant),
        "Este año": (hoy.replace(month=1, day=1), hoy),
        "Todo": (None, None),
    }[nombre]
    f = lambda d: d.strftime("%Y-%m-%d") if d else None
    return f(r[0]), f(r[1])


class ReportesView(ctk.CTkFrame):
    def __init__(self, parent, db, app):
        super().__init__(parent, fg_color=COLORS["bg_dark"], corner_radius=0)
        self.db = db
        self.app = app
        self.periodo_actual = "Este mes"
        self._build()
        self._refrescar_rapidos()
        self._aplicar_periodo("Este mes")

    # ───────────────────────────── construcción ─────────────────────────────
    def _build(self):
        encabezado(self, "Reportes", "Ventas, ganancias y cobros · cifras exactas por fecha de venta")

        sc = ctk.CTkScrollableFrame(self, fg_color="transparent", corner_radius=0,
                                    scrollbar_button_color=C_BORDER)
        sc.pack(fill="both", expand=True, padx=(0, 4), pady=(4, 0))
        self._scroll = sc

        # ── Resumen rápido (siempre visible, no depende del filtro) ──
        ctk.CTkLabel(sc, text="Resumen rápido", font=_f(16, True), text_color=C_TEXT
                     ).pack(anchor="w", padx=28, pady=(8, 4))
        rap = ctk.CTkFrame(sc, fg_color="transparent")
        rap.pack(fill="x", padx=28)
        self.rapidos = {}
        nombres = ["Hoy", "Ayer", "Esta semana", "Semana pasada", "Este mes", "Mes pasado"]
        for i, n in enumerate(nombres):
            rap.grid_columnconfigure(i, weight=1, uniform="r")
            c = self._card_rapida(rap, n)
            c.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 5, 0 if i == 5 else 5))

        # ── Filtro ──
        fcard = ctk.CTkFrame(sc, fg_color=C_CARD, corner_radius=14, border_width=1, border_color=C_BORDER)
        fcard.pack(fill="x", padx=28, pady=(14, 6))
        f1 = ctk.CTkFrame(fcard, fg_color="transparent")
        f1.pack(fill="x", padx=14, pady=(12, 4))
        ctk.CTkLabel(f1, text="Período", font=_f(13, True), text_color=C_MUTED).pack(side="left", padx=(0, 10))
        self.cb_periodo = combo(f1, PERIODOS, 170, self._aplicar_periodo)
        self.cb_periodo.set("Este mes")
        self.cb_periodo.pack(side="left")
        ctk.CTkLabel(f1, text="o un rango:", font=_f(13), text_color=C_MUTED).pack(side="left", padx=(22, 8))
        ctk.CTkLabel(f1, text="Desde", font=_f(13), text_color=C_TEXT2).pack(side="left", padx=(0, 4))
        self.f_desde = DateEntryWidget(f1, width=120, height=36)
        self.f_desde.pack(side="left", padx=(0, 10))
        ctk.CTkLabel(f1, text="Hasta", font=_f(13), text_color=C_TEXT2).pack(side="left", padx=(0, 4))
        self.f_hasta = DateEntryWidget(f1, width=120, height=36)
        self.f_hasta.pack(side="left", padx=(0, 10))
        boton(f1, "🔍  Filtrar", self._filtrar_rango, "primary", 110).pack(side="left")
        self.lbl_periodo = ctk.CTkLabel(fcard, text="", font=_f(13, True), text_color=COLORS["accent3"],
                                        anchor="w")
        self.lbl_periodo.pack(anchor="w", padx=16, pady=(2, 12))

        # ── Indicadores del período ──
        k = ctk.CTkFrame(sc, fg_color="transparent")
        k.pack(fill="x", padx=28, pady=(2, 4))
        for i in range(4):
            k.grid_columnconfigure(i, weight=1, uniform="k")
        self.k = {}
        defs = [
            ("ventas",   "Ventas",              C_TEXT2,            0, 0),
            ("vendido",  "Total vendido",       COLORS["accent"],   0, 1),
            ("ganancia", "Ganancia total",      COLORS["accent3"],  0, 2),
            ("costo",    "Costo de compra",     COLORS["accent2"],  0, 3),
            ("cobrado",  "Cobrado (pagadas)",   C_OK,               1, 0),
            ("g_cob",    "Ganancia cobrada",    C_OK,               1, 1),
            ("porcobrar", "Por cobrar (pendientes)", C_WARN,        1, 2),
            ("g_pend",   "Ganancia por cobrar", C_WARN,             1, 3),
        ]
        for key, titulo, color, r, c in defs:
            t = tile(k, "", titulo, "—", color)
            t.grid(row=r, column=c, sticky="ew", padx=(0 if c == 0 else 5, 0 if c == 3 else 5), pady=4)
            self.k[key] = t
        self.k_sub = {}

        self.lbl_nota = ctk.CTkLabel(sc, text="", font=_f(12), text_color=C_MUTED, anchor="w", justify="left")
        self.lbl_nota.pack(anchor="w", padx=30, pady=(0, 6))

        # ── Plataformas + días ──
        dos = ctk.CTkFrame(sc, fg_color="transparent")
        dos.pack(fill="x", padx=28, pady=(6, 4))
        dos.grid_columnconfigure(0, weight=3, uniform="d")
        dos.grid_columnconfigure(1, weight=2, uniform="d")

        izq = ctk.CTkFrame(dos, fg_color="transparent")
        izq.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
        ctk.CTkLabel(izq, text="Por plataforma", font=_f(16, True), text_color=C_TEXT).pack(anchor="w", pady=(0, 4))
        m, self.t_plat = tabla(izq, [("nombre", "PLATAFORMA", 250, "w"), ("cant", "VENTAS", 70, "center"),
                                     ("total", "VENDIDO", 105, "e"), ("gan", "GANANCIA", 105, "e"),
                                     ("pend", "POR COBRAR", 105, "e")])
        self.t_plat.configure(height=7)
        m.pack(fill="x")
        habilitar_orden(self.t_plat, ("nombre", "cant", "total", "gan", "pend"))

        der = ctk.CTkFrame(dos, fg_color="transparent")
        der.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        ctk.CTkLabel(der, text="Por día", font=_f(16, True), text_color=C_TEXT).pack(anchor="w", pady=(0, 4))
        m, self.t_dia = tabla(der, [("dia", "DÍA", 100, "w"), ("cant", "VENTAS", 65, "center"),
                                    ("total", "VENDIDO", 100, "e"), ("gan", "GANANCIA", 100, "e")])
        self.t_dia.configure(height=7)
        m.pack(fill="x")
        habilitar_orden(self.t_dia, ("dia", "cant", "total", "gan"))

        # ── Detalle verificable ──
        ctk.CTkLabel(sc, text="Detalle de ventas del período", font=_f(16, True), text_color=C_TEXT
                     ).pack(anchor="w", padx=28, pady=(14, 4))
        m, self.t_det = tabla(sc, [("fecha", "FECHA", 95, "w"), ("fac", "FACTURA", 75, "center"),
                                   ("cliente", "CLIENTE", 170, "w"), ("plat", "PLATAFORMA", 150, "w"),
                                   ("dist", "DISTRIBUIDOR", 130, "w"), ("precio", "PRECIO", 90, "e"),
                                   ("costo", "COSTO", 90, "e"), ("gan", "GANANCIA", 90, "e"),
                                   ("estado", "ESTADO", 90, "center")])
        self.t_det.configure(height=10)
        self.t_det.tag_configure("pend", foreground=C_WARN)
        m.pack(fill="x", padx=28, pady=(0, 6))
        habilitar_orden(self.t_det, ("fecha", "fac", "cliente", "plat", "dist", "precio", "costo", "gan", "estado"))
        self.lbl_suma = ctk.CTkLabel(sc, text="", font=_f(13, True), text_color=C_TEXT2, anchor="w")
        self.lbl_suma.pack(anchor="w", padx=30, pady=(0, 24))

    def _card_rapida(self, parent, nombre):
        c = ctk.CTkFrame(parent, fg_color=C_CARD, corner_radius=14, border_width=1,
                         border_color=C_BORDER, height=122, cursor="hand2")
        c.pack_propagate(False)
        t = ctk.CTkLabel(c, text=nombre.upper(), font=_f(11, True), text_color=C_MUTED, anchor="w")
        t.pack(anchor="w", padx=14, pady=(10, 0))
        v = ctk.CTkLabel(c, text="$0", font=_f(20, True), text_color=C_TEXT, anchor="w")
        v.pack(anchor="w", padx=14)
        s1 = ctk.CTkLabel(c, text="", font=_f(11), text_color=C_TEXT2, anchor="w")
        s1.pack(anchor="w", padx=14)
        s2 = ctk.CTkLabel(c, text="", font=_f(11, True), text_color=COLORS["accent3"], anchor="w")
        s2.pack(anchor="w", padx=14)
        for w in (c, t, v, s1, s2):
            w.bind("<Button-1>", lambda e, n=nombre: self._aplicar_periodo(n))
        self.rapidos[nombre] = (v, s1, s2)
        return c

    # ───────────────────────────── datos ─────────────────────────────
    def _refrescar_rapidos(self):
        for n, (v, s1, s2) in self.rapidos.items():
            d, h = rango_periodo(n)
            r = self.db.get_reporte(d, h)["resumen"]
            v.configure(text=money(r["vendido"]))
            s1.configure(text=f"{r['n']} venta{'s' if r['n'] != 1 else ''}")
            s2.configure(text=f"Ganancia {money(r['ganancia'])}")

    def _aplicar_periodo(self, nombre):
        self.periodo_actual = nombre
        self.cb_periodo.set(nombre)
        d, h = rango_periodo(nombre)
        self.f_desde.set(d or "")
        self.f_hasta.set(h or "")
        self._cargar(d, h, nombre.lower() if nombre != "Todo" else "todo el historial", d, h)

    def _filtrar_rango(self):
        d = (self.f_desde.get() or "").strip()
        h = (self.f_hasta.get() or "").strip()
        if not d and not h:
            self.lbl_periodo.configure(text="⚠️  Escribe o elige al menos una fecha (formato AAAA-MM-DD)",
                                       text_color=C_BAD)
            return
        try:
            for x in (d, h):
                if x:
                    datetime.strptime(x, "%Y-%m-%d")
        except ValueError:
            self.lbl_periodo.configure(text="⚠️  Fecha no válida. Usa el formato AAAA-MM-DD (ej. 2026-12-31)",
                                       text_color=C_BAD)
            return
        if d and h and d > h:
            self.lbl_periodo.configure(text="⚠️  La fecha 'Desde' no puede ser posterior a 'Hasta'",
                                       text_color=C_BAD)
            return
        self.cb_periodo.set("Rango personalizado")
        self._cargar(d or None, h or None, "rango", d, h)

    def _cargar(self, d, h, nombre, dd, hh):
        rep = self.db.get_reporte(d, h)
        r = rep["resumen"]
        if dd and hh:
            etiqueta = f"del {_fecha_corta(dd)} al {_fecha_corta(hh)}" if dd != hh else f"el {_fecha_corta(dd)}"
        elif dd:
            etiqueta = f"desde el {_fecha_corta(dd)}"
        elif hh:
            etiqueta = f"hasta el {_fecha_corta(hh)}"
        else:
            etiqueta = "todo el historial"
        pre = "" if nombre in ("rango", "todo el historial") else f"{nombre.capitalize()} · "
        self.lbl_periodo.configure(text=f"📅  {pre}{etiqueta}", text_color=COLORS["accent3"])

        def put(key, txt):
            self.k[key].valor_label.configure(text=txt)
        put("ventas", str(r["n"]))
        put("vendido", money(r["vendido"]))
        put("ganancia", money(r["ganancia"]))
        put("costo", money(r["costo"]))
        put("cobrado", money(r["cobrado"]))
        put("g_cob", money(r["gan_cobrada"]))
        put("porcobrar", money(r["por_cobrar"]))
        put("g_pend", money(r["gan_pend"]))
        self.lbl_nota.configure(
            text=f"Cobradas: {r['n_cobrado']}   ·   Pendientes: {r['n_pend']}   ·   "
                 f"Ganancia = precio de venta − costo de compra guardado al registrar la venta.")

        for t in (self.t_plat, self.t_dia, self.t_det):
            t.delete(*t.get_children())
        for i, p in enumerate(rep["por_plataforma"]):
            self.t_plat.insert("", "end", values=(p["nombre"], p["cantidad"], money(p["total"]),
                               money(p["ganancia"]), money(p["por_cobrar"])),
                               tags=("evenrow" if i % 2 == 0 else "oddrow",))
        for i, p in enumerate(rep["por_dia"]):
            self.t_dia.insert("", "end", values=(_fecha_corta(p["dia"]), p["cantidad"], money(p["total"]),
                              money(p["ganancia"])), tags=("evenrow" if i % 2 == 0 else "oddrow",))
        suma = 0.0
        for i, x in enumerate(rep["detalle"]):
            pend = x["estado_pago"] == "pendiente"
            suma += x["precio_venta"] or 0
            tags = ("evenrow" if i % 2 == 0 else "oddrow",) + (("pend",) if pend else ())
            self.t_det.insert("", "end", values=(
                _fecha_corta((x["fecha_registro"] or "")[:10]), x["numero_factura"] or "—", x["cliente"],
                x["plataforma"], x["distribuidor"] or "—", money(x["precio_venta"]), money(x["costo"]),
                money(x["ganancia"]), "Pendiente" if pend else "Cobrada"), tags=tags)
        ok = abs(suma - r["vendido"]) < 0.01
        self.lbl_suma.configure(
            text=f"Suma del detalle: {money(suma)}  ({len(rep['detalle'])} ventas)  "
                 f"{'✓ coincide con el total vendido' if ok else '⚠ NO coincide con el total'}",
            text_color=C_OK if ok else C_BAD)

    # compat: otras vistas pueden llamar a refresh
    def refresh(self):
        self._refrescar_rapidos()
        self._aplicar_periodo(self.periodo_actual)