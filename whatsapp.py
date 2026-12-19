"""
Envío de la factura por WhatsApp (flujo manual asistido).

WhatsApp no permite que un programa adjunte archivos por su cuenta, así que:
  1) se genera el PDF de la factura,
  2) se COPIA al portapapeles como archivo (igual que Ctrl+C en el Explorador),
  3) se abre WhatsApp SIN ningún chat,
  4) el usuario elige el cliente, presiona Ctrl+V y Enviar.
"""
import os
import subprocess
import sys
import webbrowser

import customtkinter as ctk

from factura_pdf import generar_factura_pdf
from widgets import COLORS, FONT_DISPLAY, icon_chip, _tint

_ES_WINDOWS = sys.platform.startswith("win")


# ══════════════════════════════════════════════════════════════
#  Piezas
# ══════════════════════════════════════════════════════════════
def copiar_archivo_al_portapapeles(ruta):
    """Copia el ARCHIVO (no su texto) al portapapeles de Windows.
    Devuelve True si se pudo."""
    if not _ES_WINDOWS:
        return False
    try:
        literal = ruta.replace("'", "''")
        r = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command",
             f"Set-Clipboard -LiteralPath '{literal}'"],
            capture_output=True, timeout=20,
            creationflags=0x08000000)               # sin ventana negra
        return r.returncode == 0
    except Exception:
        return False


def abrir_whatsapp():
    """Abre WhatsApp (app de escritorio si existe; si no, WhatsApp Web)."""
    if _ES_WINDOWS:
        try:
            os.startfile("whatsapp://")
            return
        except OSError:
            pass
    webbrowser.open("https://web.whatsapp.com")


def mostrar_en_carpeta(ruta):
    try:
        if _ES_WINDOWS:
            subprocess.Popen(f'explorer /select,"{ruta}"')
        else:
            webbrowser.open("file://" + os.path.dirname(ruta))
    except Exception:
        pass


def preparar_envio(venta, config):
    """Genera el PDF, lo copia al portapapeles y abre WhatsApp.
    Devuelve {'ruta': ..., 'copiado': bool}."""
    ruta    = generar_factura_pdf(venta, config)
    copiado = copiar_archivo_al_portapapeles(ruta)
    abrir_whatsapp()
    return {"ruta": ruta, "copiado": copiado}


# ══════════════════════════════════════════════════════════════
#  Aviso flotante con los pasos (queda por encima de WhatsApp)
# ══════════════════════════════════════════════════════════════
class ToastEnvio(ctk.CTkToplevel):
    def __init__(self, parent, venta, res, segundos=30):
        super().__init__(parent)
        self.res = res
        self.title("Factura lista para WhatsApp")
        self.configure(fg_color=COLORS["bg_card"])
        self.resizable(False, False)
        self.attributes("-topmost", True)

        w, h = 410, (292 if res["copiado"] else 350)
        sw, sh = self.winfo_screenwidth(), self.winfo_screenheight()
        self.geometry(f"{w}x{h}+{max(sw - w - 30, 0)}+{max(sh - h - 90, 0)}")

        top = ctk.CTkFrame(self, fg_color="transparent")
        top.pack(fill="x", padx=18, pady=(16, 6))
        icon_chip(top, "✅", COLORS["accent3"], size=42).pack(side="left")
        tb = ctk.CTkFrame(top, fg_color="transparent")
        tb.pack(side="left", padx=(12, 0))
        ctk.CTkLabel(tb, text=f"Factura #{venta.get('numero_factura', '')} lista",
                     anchor="w",
                     font=ctk.CTkFont(family=FONT_DISPLAY, size=16, weight="bold"),
                     text_color=COLORS["text"]).pack(anchor="w")
        ctk.CTkLabel(tb, text=f"Cliente: {venta.get('cliente', '')}", anchor="w",
                     font=ctk.CTkFont(size=12),
                     text_color=COLORS["text_dim"]).pack(anchor="w")

        if res["copiado"]:
            pasos = [("1", "En WhatsApp, abre el chat del cliente"),
                     ("2", "Presiona  Ctrl + V  (se pega el PDF)"),
                     ("3", "Revisa y pulsa Enviar")]
            caja = ctk.CTkFrame(self, fg_color="#0a1620", corner_radius=12)
            caja.pack(fill="x", padx=18, pady=(8, 6))
            for n, txt in pasos:
                f = ctk.CTkFrame(caja, fg_color="transparent")
                f.pack(fill="x", padx=12, pady=6)
                chip = ctk.CTkFrame(f, width=26, height=26, corner_radius=13,
                                    fg_color=_tint(COLORS["accent2"], 0.30, "#0a1620"))
                chip.pack(side="left")
                chip.pack_propagate(False)
                ctk.CTkLabel(chip, text=n, text_color=COLORS["accent2"],
                             font=ctk.CTkFont(size=12, weight="bold")
                             ).place(relx=0.5, rely=0.5, anchor="center")
                ctk.CTkLabel(f, text=txt, anchor="w", font=ctk.CTkFont(size=13),
                             text_color=COLORS["text"]).pack(side="left", padx=(10, 0))
        else:
            caja = ctk.CTkFrame(self, fg_color=_tint(COLORS["accent4"], 0.14, COLORS["bg_card"]),
                                corner_radius=12)
            caja.pack(fill="x", padx=18, pady=(8, 6))
            ctk.CTkLabel(caja, justify="left", anchor="w", wraplength=350,
                         text=("No pude copiar el PDF automáticamente.\n\n"
                               "1. Pulsa «Mostrar archivo»\n"
                               "2. Abre el chat del cliente en WhatsApp\n"
                               "3. Arrastra el PDF al chat y pulsa Enviar"),
                         font=ctk.CTkFont(size=13),
                         text_color=COLORS["text"]).pack(padx=14, pady=12, anchor="w")

        ctk.CTkLabel(self, text="PDF guardado en la carpeta Facturas",
                     font=ctk.CTkFont(size=11),
                     text_color=COLORS["text_dim"]).pack(pady=(0, 4))

        bt = ctk.CTkFrame(self, fg_color="transparent")
        bt.pack(fill="x", padx=18, pady=(2, 14))
        ctk.CTkButton(bt, text="📂  Mostrar archivo", height=34, corner_radius=8,
                      command=lambda: mostrar_en_carpeta(res["ruta"]),
                      fg_color=COLORS["border"], hover_color="#22405c",
                      text_color=COLORS["text"], font=ctk.CTkFont(size=12)
                      ).pack(side="left")
        ctk.CTkButton(bt, text="Cerrar", height=34, width=90, corner_radius=8,
                      command=self._cerrar,
                      fg_color=COLORS["accent"], hover_color="#0b8482",
                      text_color="#04110f", font=ctk.CTkFont(size=12, weight="bold")
                      ).pack(side="right")

        self.after(segundos * 1000, self._cerrar)

    def _cerrar(self):
        try:
            self.destroy()
        except Exception:
            pass