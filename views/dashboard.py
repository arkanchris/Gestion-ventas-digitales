import customtkinter as ctk
from datetime import datetime

from widgets import COLORS, icon_chip, days_remaining

# ── Estilo propio del Dashboard: una sola familia de letra, mayor contraste ──
FONT = "Segoe UI"
C_BG      = COLORS["bg_dark"]
C_CARD    = "#101e28"
C_BORDER  = "#1f3646"
C_ROW     = "#0c1820"
C_TEXT    = "#f1f7fa"      # texto principal
C_TEXT2   = "#b4c8d4"      # texto secundario (más claro que antes)
C_MUTED   = "#7f9aab"      # etiquetas pequeñas
C_OK      = COLORS["accent3"]
C_WARN    = COLORS["accent4"]
C_BAD     = COLORS["red"]

MESES = ["ene", "feb", "mar", "abr", "may", "jun",
         "jul", "ago", "sep", "oct", "nov", "dic"]
MESES_L = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio",
           "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
DIAS_L = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def _f(size=13, bold=False):
    return ctk.CTkFont(family=FONT, size=size, weight="bold" if bold else "normal")


def _fecha_larga(d):
    return "%s, %d de %s de %d" % (DIAS_L[d.weekday()], d.day, MESES_L[d.month - 1], d.year)


def _fecha_corta(s):
    try:
        d = datetime.strptime(s, "%Y-%m-%d")
        return "%d %s %d" % (d.day, MESES[d.month - 1], d.year)
    except Exception:
        return s or "—"


def _dias(days):
    """Texto y color para los días restantes (sin emojis, legible)."""
    if days is None:
        return "—", C_MUTED
    if days < 0:
        return "Vencido", C_BAD
    if days == 0:
        return "Hoy", C_BAD
    if days == 1:
        return "1 día", C_WARN
    if days <= 7:
        return "%d días" % days, C_WARN
    return "%d días" % days, C_OK


def _panel(parent, **kw):
    return ctk.CTkFrame(parent, fg_color=C_CARD, corner_radius=16,
                        border_width=1, border_color=C_BORDER, **kw)


class Dashboard(ctk.CTkFrame):
    def __init__(self, parent, db, app):
        super().__init__(parent, fg_color=C_BG, corner_radius=0)
        self.db = db
        self.app = app
        self._build()

    # ------------------------------------------------------------------
    def _build(self):
        scroll = ctk.CTkScrollableFrame(
            self, fg_color=C_BG, corner_radius=0, scrollbar_button_color=C_BORDER,
            scrollbar_button_hover_color=COLORS["accent"])
        scroll.pack(fill="both", expand=True)

        config = self.db.get_config()
        bname = config.get("business_name", "StreamControl")
        ahora = datetime.now()

        # ── Encabezado ─────────────────────────────────────────────
        hdr = ctk.CTkFrame(scroll, fg_color="transparent")
        hdr.pack(fill="x", padx=28, pady=(26, 6))
        izq = ctk.CTkFrame(hdr, fg_color="transparent")
        izq.pack(side="left")
        ctk.CTkLabel(izq, text="Dashboard", font=_f(28, True), text_color=C_TEXT,
                     anchor="w").pack(anchor="w")
        ctk.CTkLabel(izq, text=bname, font=_f(14), text_color=C_TEXT2,
                     anchor="w").pack(anchor="w", pady=(0, 0))
        fecha = ctk.CTkFrame(hdr, fg_color=C_CARD, corner_radius=20, border_width=1,
                             border_color=C_BORDER)
        fecha.pack(side="right", pady=4)
        ctk.CTkLabel(fecha, text="📅  " + _fecha_larga(ahora).capitalize(),
                     font=_f(13), text_color=C_TEXT2).pack(padx=16, pady=8)

        # ── Indicadores ───────────────────────────────────────────
        res_dia = self.db.get_resumen_ventas("dia")
        res_mes = self.db.get_resumen_ventas("mes")
        deudas = self.db.get_deudas()

        kpis = ctk.CTkFrame(scroll, fg_color="transparent")
        kpis.pack(fill="x", padx=28, pady=(16, 6))
        datos = [
            ("Ventas hoy", str(res_dia["cantidad"]), "registradas hoy", "💰", C_WARN, C_TEXT),
            ("Ingresos hoy", "${:,.0f}".format(res_dia["total"]), "cobrado en el día", "📈", C_OK, C_TEXT),
            ("Ventas del mes", str(res_mes["cantidad"]), MESES_L[ahora.month - 1].capitalize(),
             "📅", COLORS["accent2"], C_TEXT),
            ("Deudas pendientes", str(len(deudas)),
             "por cobrar" if deudas else "todo al día", "⚠️", C_BAD,
             C_BAD if deudas else C_TEXT),
        ]
        for i in range(4):
            kpis.grid_columnconfigure(i, weight=1, uniform="kpi")
        for i, (titulo, valor, nota, ico, color, vcolor) in enumerate(datos):
            c = _panel(kpis)
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 7, 0 if i == 3 else 7))
            top = ctk.CTkFrame(c, fg_color="transparent")
            top.pack(fill="x", padx=20, pady=(18, 0))
            ctk.CTkLabel(top, text=titulo, font=_f(13, True), text_color=C_TEXT2,
                         anchor="w").pack(side="left")
            icon_chip(top, ico, color, size=34).pack(side="right")
            ctk.CTkLabel(c, text=valor, font=_f(32, True), text_color=vcolor,
                         anchor="w").pack(fill="x", padx=20, pady=(6, 0))
            ctk.CTkLabel(c, text=nota, font=_f(12), text_color=C_MUTED,
                         anchor="w").pack(fill="x", padx=20, pady=(0, 18))

        # ── Dos columnas ──────────────────────────────────────────
        cols = ctk.CTkFrame(scroll, fg_color="transparent")
        cols.pack(fill="both", expand=True, padx=28, pady=(8, 28))
        cols.grid_columnconfigure(0, weight=5, uniform="col")
        cols.grid_columnconfigure(1, weight=3, uniform="col")
        cols.grid_rowconfigure(0, weight=1)

        self._ventas_recientes(cols)
        right = ctk.CTkFrame(cols, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew", padx=(8, 0))
        right.grid_columnconfigure(0, weight=1)
        right.grid_rowconfigure(1, weight=1)
        self._top_plataformas(right, res_mes)
        self._proximos(right)

    # ------------------------------------------------------------------
    def _titulo(self, parent, texto, sub=None, accion=None):
        h = ctk.CTkFrame(parent, fg_color="transparent")
        h.pack(fill="x", padx=22, pady=(20, 10))
        t = ctk.CTkFrame(h, fg_color="transparent")
        t.pack(side="left")
        ctk.CTkLabel(t, text=texto, font=_f(17, True), text_color=C_TEXT,
                     anchor="w").pack(anchor="w")
        if sub:
            ctk.CTkLabel(t, text=sub, font=_f(12), text_color=C_MUTED,
                         anchor="w").pack(anchor="w")
        if accion:
            ctk.CTkButton(h, text=accion[0], command=accion[1], width=90, height=30,
                          corner_radius=15, fg_color="transparent", border_width=1,
                          border_color=C_BORDER, hover_color=C_BORDER,
                          text_color=C_TEXT2, font=_f(12, True)).pack(side="right")

    def _ventas_recientes(self, cols):
        left = _panel(cols)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        self._titulo(left, "Ventas recientes", "Últimos registros del sistema",
                     ("Ver todas", lambda: self.app.show_view("clientes")))

        tabla = ctk.CTkFrame(left, fg_color="transparent")
        tabla.pack(fill="both", expand=True, padx=22, pady=(0, 18))
        # (encabezado, ancho mínimo, alineación) — se reparten el espacio sobrante
        COLS = [("CLIENTE", 120, "w"), ("PLATAFORMA", 130, "w"), ("VENCE", 100, "w"),
                ("DÍAS", 72, "w"), ("ESTADO", 96, "w"), ("PRECIO", 84, "e")]
        for i, (_, w, _a) in enumerate(COLS):
            tabla.grid_columnconfigure(i, weight=1, minsize=w)
        for i, (txt, _w, a) in enumerate(COLS):
            ctk.CTkLabel(tabla, text=txt, font=_f(11, True), text_color=C_MUTED,
                         anchor=a).grid(row=0, column=i, sticky="ew", padx=6, pady=(0, 8))
        ctk.CTkFrame(tabla, height=1, fg_color=C_BORDER).grid(
            row=1, column=0, columnspan=6, sticky="ew")

        ventas = self.db.get_ventas()[:10]
        r = 2
        for v in ventas:
            d_txt, d_col = _dias(days_remaining(v.get("fecha_vencimiento", "")))
            pagada = v["estado_pago"] == "pagada"
            celdas = [
                (v["cliente"][:16], _f(13, True), C_TEXT),
                ((v.get("plataforma_nombre") or "—")[:15], _f(12), C_TEXT2),
                (_fecha_corta(v.get("fecha_vencimiento", "")), _f(12), C_TEXT2),
                (d_txt, _f(12, True), d_col),
                ("● " + ("Pagada" if pagada else "Pendiente"), _f(12, True),
                 C_OK if pagada else C_WARN),
                ("${:,.0f}".format(v["precio_venta"]), _f(13, True), C_TEXT),
            ]
            for i, (txt, fnt, col) in enumerate(celdas):
                ctk.CTkLabel(tabla, text=txt, font=fnt, text_color=col,
                             anchor=COLS[i][2]).grid(row=r, column=i, sticky="ew",
                                                     padx=6, pady=10)
            ctk.CTkFrame(tabla, height=1, fg_color=C_BORDER).grid(
                row=r + 1, column=0, columnspan=6, sticky="ew")
            r += 2
        if not ventas:
            ctk.CTkLabel(tabla, text="Aún no hay ventas registradas", font=_f(14),
                         text_color=C_MUTED).grid(row=1, column=0, columnspan=6, pady=40)

    def _top_plataformas(self, right, res_mes):
        p = _panel(right)
        p.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self._titulo(p, "Top plataformas", "Más vendidas del mes")
        por_plat = res_mes.get("por_plataforma", [])
        total = res_mes["cantidad"] or 1
        acc = [COLORS["accent"], COLORS["accent2"], COLORS["accent3"], COLORS["accent4"], C_BAD]
        box = ctk.CTkFrame(p, fg_color="transparent")
        box.pack(fill="x", padx=22, pady=(0, 18))
        for i, pl in enumerate(por_plat[:5]):
            col = acc[i % len(acc)]
            fila = ctk.CTkFrame(box, fg_color="transparent")
            fila.pack(fill="x", pady=7)
            arriba = ctk.CTkFrame(fila, fg_color="transparent")
            arriba.pack(fill="x")
            ctk.CTkLabel(arriba, text=pl["nombre"][:26], font=_f(13, True),
                         text_color=C_TEXT, anchor="w").pack(side="left")
            ctk.CTkLabel(arriba, text="%d  ·  %d%%" % (pl["cantidad"], round(pl["cantidad"] * 100 / total)),
                         font=_f(12), text_color=C_TEXT2).pack(side="right")
            bar = ctk.CTkProgressBar(fila, height=8, corner_radius=4, fg_color=C_BORDER,
                                     progress_color=col)
            bar.set(pl["cantidad"] / total)
            bar.pack(fill="x", pady=(5, 0))
        if not por_plat:
            ctk.CTkLabel(box, text="Sin ventas este mes", font=_f(13),
                         text_color=C_MUTED).pack(pady=14)

    def _proximos(self, right):
        a = _panel(right)
        a.grid(row=1, column=0, sticky="nsew")
        self._titulo(a, "Próximos a vencer", "En los próximos 10 días")
        proximos = sorted(
            [v for v in self.db.get_ventas()
             if days_remaining(v.get("fecha_vencimiento", "")) is not None
             and 0 <= days_remaining(v["fecha_vencimiento"]) <= 10],
            key=lambda x: days_remaining(x["fecha_vencimiento"]))[:8]
        box = ctk.CTkFrame(a, fg_color="transparent")
        box.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        for v in proximos:
            txt, col = _dias(days_remaining(v["fecha_vencimiento"]))
            r = ctk.CTkFrame(box, fg_color=C_ROW, corner_radius=10)
            r.pack(fill="x", pady=3)
            ctk.CTkFrame(r, width=4, fg_color=col, corner_radius=2).pack(
                side="left", fill="y", padx=(8, 0), pady=8)
            t = ctk.CTkFrame(r, fg_color="transparent")
            t.pack(side="left", padx=10, pady=8)
            ctk.CTkLabel(t, text=v["cliente"][:22], font=_f(13, True), text_color=C_TEXT,
                         anchor="w").pack(anchor="w")
            ctk.CTkLabel(t, text=(v.get("plataforma_nombre") or "—")[:24], font=_f(11),
                         text_color=C_MUTED, anchor="w").pack(anchor="w")
            ctk.CTkLabel(r, text=txt, font=_f(13, True), text_color=col).pack(side="right", padx=14)
        if not proximos:
            ctk.CTkLabel(box, text="✅  Sin vencimientos próximos", font=_f(13, True),
                         text_color=C_OK).pack(pady=24)