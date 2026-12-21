"""
Factura de venta en PDF (mismo contenido que la tirilla), generada
directamente desde Python: sin navegador, con texto seleccionable
(el cliente puede copiar correo y contraseña) y con la imagen de marca.

Requiere:  pip install fpdf2
"""
import os
import sys
from datetime import datetime

from fpdf import FPDF

ANCHO = 90          # mm — ancho de la hoja (alto se calcula según el contenido)

# Paleta de marca (para papel/pantalla clara)
DARK   = (12, 27, 36)
TEAL   = (13, 125, 122)
VIOLET = (124, 107, 240)
TURQ   = (13, 148, 136)
LIGHT  = (238, 250, 248)
LIGHT2 = (223, 245, 242)
BORDER = (191, 232, 227)
DIM    = (90, 138, 134)
TEXT   = (12, 27, 36)
WHITE  = (255, 255, 255)

_FUENTES = [
    # (regular, negrita)
    (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\segoeuib.ttf"),
    (r"C:\Windows\Fonts\arial.ttf",   r"C:\Windows\Fonts\arialbd.ttf"),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
     "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"),
]


def _safe(texto):
    return "".join(c for c in str(texto or "") if c.isalnum() or c in " _-"
                   ).strip().replace(" ", "_") or "cliente"


def _fmt_fecha(d):
    if not d:
        return "—"
    try:
        return datetime.strptime(d, "%Y-%m-%d").strftime("%d/%m/%Y")
    except Exception:
        return str(d)


class _Doc:
    """Dibuja la factura sobre un FPDF y devuelve la altura usada."""

    def __init__(self, venta, config, alto, forzar_core=False):
        self.v      = venta
        self.cfg    = config or {}
        self.pdf    = FPDF(unit="mm", format=(ANCHO, alto))
        self.pdf.set_auto_page_break(False)
        self.pdf.set_margins(0, 0, 0)
        self.pdf.set_creator("StreamControl")
        self.pdf.add_page()
        self.fam, self.uni = self._fuente(forzar_core)

    # ── utilidades ─────────────────────────────────────────
    def _fuente(self, forzar_core):
        if not forzar_core:
            for reg, neg in _FUENTES:
                if os.path.exists(reg) and os.path.exists(neg):
                    try:
                        self.pdf.add_font("Cuerpo", "", reg)
                        self.pdf.add_font("Cuerpo", "B", neg)
                        return "Cuerpo", True
                    except Exception:
                        pass
        return "helvetica", False          # fuente base (solo latín-1)

    def t(self, s):
        s = str(s if s is not None else "")
        if self.uni:
            return s
        for a, b in (("—", "-"), ("–", "-"), ("“", '"'), ("”", '"'),
                     ("‘", "'"), ("’", "'"), ("…", "...")):
            s = s.replace(a, b)
        return s.encode("latin-1", "replace").decode("latin-1")

    def font(self, size, bold=False, color=TEXT):
        self.pdf.set_font(self.fam, "B" if bold else "", size)
        self.pdf.set_text_color(*color)

    def lineas(self, texto, ancho, size, bold=False):
        self.font(size, bold)
        return self.pdf.multi_cell(ancho, 4, self.t(texto), split_only=True) or [""]

    # ── bloques ────────────────────────────────────────────
    def dibujar(self):
        pdf, v, cfg = self.pdf, self.v, self.cfg
        negocio = cfg.get("business_name") or "StreamControl"
        logo    = cfg.get("logo_path") or ""
        num     = v.get("numero_factura", "0")
        tiene_dist = bool(v.get("proveedor_id") or v.get("proveedor_nombre"))

        # Barra superior de colores de marca
        colores = [TEAL, VIOLET, TURQ, VIOLET, TEAL]
        seg = ANCHO / len(colores)
        for i, c in enumerate(colores):
            pdf.set_fill_color(*c)
            pdf.rect(i * seg, 0, seg + 0.2, 1.6, style="F")

        # Encabezado oscuro
        y0 = 1.6
        pdf.set_fill_color(*DARK)
        y = y0 + 6
        alto_logo = 0
        usar_logo = bool(logo) and os.path.exists(logo)
        if usar_logo:
            try:
                from PIL import Image
                with Image.open(logo) as im:
                    w_px, h_px = im.size
                alto_logo = 24
                ancho_logo = alto_logo * w_px / h_px
                if ancho_logo > ANCHO - 20:
                    ancho_logo = ANCHO - 20
                    alto_logo = ancho_logo * h_px / w_px
            except Exception:
                usar_logo = False
        alto_enc = 6 + (alto_logo + 4 if usar_logo else 9) + 7 + 3 + 4 + 6
        pdf.rect(0, y0, ANCHO, alto_enc, style="F")

        if usar_logo:
            pdf.image(logo, x=(ANCHO - ancho_logo) / 2, y=y, h=alto_logo)
            y += alto_logo + 4
        else:
            self.font(15, True, WHITE)
            pdf.set_xy(0, y)
            pdf.cell(ANCHO, 8, self.t(negocio), align="C")
            y += 9

        # Insignia "FACTURA #n"
        txt = self.t(f"FACTURA #{num}")
        self.font(8, True, (127, 224, 211))
        w_b = pdf.get_string_width(txt) + 10
        pdf.set_fill_color(18, 58, 62)
        pdf.set_draw_color(*VIOLET)
        pdf.set_line_width(0.3)
        pdf.rect((ANCHO - w_b) / 2, y, w_b, 7, style="DF",
                 round_corners=True, corner_radius=3.5)
        pdf.set_xy((ANCHO - w_b) / 2, y)
        pdf.cell(w_b, 7, txt, align="C")
        y += 7 + 3
        self.font(6.5, False, DIM)
        pdf.set_xy(0, y)
        pdf.cell(ANCHO, 4, self.t(f"Emitida el {datetime.now().strftime('%d/%m/%Y %H:%M')}"),
                 align="C")
        y = y0 + alto_enc

        # Bloque de plataforma
        nombre_plat = v.get("plataforma_nombre") or "—"
        lin = self.lineas(nombre_plat, ANCHO - 12, 12, True)
        icono = v.get("plataforma_imagen") or ""
        x_txt = 6
        alto_plat = max(8 + 4 + len(lin) * 5.2, 17)
        pdf.set_fill_color(*LIGHT2)
        pdf.rect(0, y, ANCHO, alto_plat, style="F")
        if icono and os.path.exists(icono):
            try:
                pdf.image(icono, x=6, y=y + (alto_plat - 11) / 2, w=11, h=11)
                x_txt = 21
            except Exception:
                pass
        self.font(6, True, DIM)
        pdf.set_xy(x_txt, y + 4)
        pdf.cell(40, 3, "PLATAFORMA")
        self.font(12, True, DARK)
        pdf.set_xy(x_txt, y + 8)
        pdf.multi_cell(ANCHO - x_txt - 6, 5.2, self.t(nombre_plat))
        y += alto_plat
        pdf.set_draw_color(*BORDER)
        pdf.set_dash_pattern(dash=1, gap=1)
        pdf.line(0, y, ANCHO, y)
        pdf.set_dash_pattern()

        # Secciones
        def valor(k):
            s = str(v.get(k, "") or "").strip()
            return s or None

        def seccion(y, titulo):
            self.font(7, True, TEAL)
            pdf.set_xy(6, y + 3)
            pdf.cell(ANCHO - 12, 4, self.t(titulo.upper()))
            return y + 8.5

        def filas(y, datos):
            datos = [(l, val) for l, val in datos if val]
            for i, (lbl, val) in enumerate(datos):
                lv = self.lineas(val, ANCHO - 40 - 6, 8.5, True)
                h  = max(len(lv) * 4.2 + 3.6, 8)
                if i % 2 == 1:
                    pdf.set_fill_color(*LIGHT)
                    pdf.rect(0, y, ANCHO, h, style="F")
                self.font(8, False, DIM)
                pdf.set_xy(6, y + (h - 4) / 2)
                pdf.cell(32, 4, self.t(lbl))
                self.font(8.5, True, TEXT)
                pdf.set_xy(40, y + 1.8)
                pdf.multi_cell(ANCHO - 40 - 6, 4.2, self.t(val))
                y += h
            return y

        def separador(y):
            pdf.set_draw_color(209, 213, 219)
            pdf.set_dash_pattern(dash=1, gap=1)
            pdf.line(6, y + 1.5, ANCHO - 6, y + 1.5)
            pdf.set_dash_pattern()
            return y + 3

        y = seccion(y, "Cliente")
        y = filas(y, [
            ("Cliente", valor("cliente")),
            ("ID de cliente", valor("cliente_codigo")),
            ("Referido", (("Sí — por " + valor("referido_por")) if valor("referido_por") else "No")
                         if valor("cliente_codigo") else None),
            ("Orden de compra", valor("orden_compra")),
            ("Precio", None if tiene_dist else f"${float(v.get('precio_venta') or 0):,.0f}"),
        ])
        y = separador(y)

        y = seccion(y, "Datos de acceso")
        y = filas(y, [
            ("Correo / Usuario", valor("correo_usuario")),
            ("Contraseña", valor("contrasena")),
            ("Perfil", valor("perfil")),
            ("PIN", valor("pin")),
        ])
        y = separador(y)

        y = seccion(y, "Vigencia")
        wc = (ANCHO - 12 - 3) / 2
        for i, (lbl, val) in enumerate([
                ("ACTIVACIÓN", _fmt_fecha(valor("fecha_activacion"))),
                ("VENCIMIENTO", _fmt_fecha(valor("fecha_vencimiento")))]):
            x = 6 + i * (wc + 3)
            pdf.set_fill_color(*LIGHT)
            pdf.set_draw_color(*BORDER)
            pdf.set_line_width(0.25)
            pdf.rect(x, y, wc, 13, style="DF", round_corners=True, corner_radius=2)
            self.font(6, True, DIM)
            pdf.set_xy(x, y + 2.2)
            pdf.cell(wc, 3, self.t(lbl), align="C")
            self.font(9.5, True, DARK)
            pdf.set_xy(x, y + 6.2)
            pdf.cell(wc, 5, self.t(val), align="C")
        y += 13 + 3

        notas = valor("notas")
        if notas:
            y = seccion(y, "Notas")
            ln = self.lineas(notas, ANCHO - 12 - 6, 8)
            h  = len(ln) * 4 + 5
            pdf.set_fill_color(255, 251, 235)
            pdf.set_draw_color(253, 230, 138)
            pdf.set_line_width(0.25)
            pdf.rect(6, y, ANCHO - 12, h, style="DF", round_corners=True, corner_radius=2)
            self.font(8, False, (146, 64, 14))
            pdf.set_xy(9, y + 2.5)
            pdf.multi_cell(ANCHO - 18, 4, self.t(notas))
            y += h + 3

        # Pie
        y += 3
        alto_pie = 17
        pdf.set_fill_color(*DARK)
        pdf.rect(0, y, ANCHO, alto_pie, style="F")
        self.font(10, True, WHITE)
        pdf.set_xy(0, y + 4)
        pdf.cell(ANCHO, 5, self.t(negocio), align="C")
        self.font(7, False, (127, 224, 211))
        pdf.set_xy(0, y + 10)
        pdf.cell(ANCHO, 4, self.t("¡Gracias por tu compra!"), align="C")
        return y + alto_pie


def carpeta_facturas():
    """Carpeta 'Facturas' junto a la base de datos."""
    try:
        from database import DB_PATH
        base = os.path.dirname(DB_PATH)
    except Exception:
        base = os.path.dirname(os.path.abspath(__file__))
    ruta = os.path.join(base, "Facturas")
    os.makedirs(ruta, exist_ok=True)
    return ruta


def generar_factura_pdf(venta, config, carpeta=None, forzar_core=False):
    """Crea el PDF de la factura y devuelve su ruta."""
    carpeta = carpeta or carpeta_facturas()
    os.makedirs(carpeta, exist_ok=True)

    # 1ª pasada: medir la altura real; 2ª: hoja del tamaño justo
    medida = _Doc(venta, config, 600, forzar_core)
    alto   = medida.dibujar()
    doc    = _Doc(venta, config, alto, forzar_core)
    doc.dibujar()

    nombre = f"Factura_{venta.get('numero_factura', '0')}_{_safe(venta.get('cliente'))}.pdf"
    ruta   = os.path.join(carpeta, nombre)
    try:
        doc.pdf.output(ruta)
    except PermissionError:           # el PDF anterior está abierto en otro programa
        ruta = os.path.join(carpeta, nombre[:-4] + f"_{datetime.now():%H%M%S}.pdf")
        doc.pdf.output(ruta)
    return ruta