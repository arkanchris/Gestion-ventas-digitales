"""Componentes de interfaz compartidos por Clientes y Referidos."""
import re
import tkinter as tk
from tkinter import messagebox

import customtkinter as ctk

from widgets import (COLORS, FONT_BODY, FONT_DISPLAY, FONT_MONO, _tint, card,
                     entry_field, icon_chip, pill_badge, primary_btn,
                     secondary_btn, title_label)

ESTADO_UI = {
    "pendiente": ("Pendiente", COLORS["accent4"]),
    "elegible":  ("Elegible",  COLORS["accent3"]),
    "entregada": ("Entregada", COLORS["accent2"]),
    "cancelada": ("Cancelada", COLORS["red"]),
}


def estado_txt(estado):
    return ESTADO_UI.get(estado, (estado or "—", COLORS["text_dim"]))[0]


def money(v):
    try:
        return "${:,.0f}".format(float(v or 0))
    except (TypeError, ValueError):
        return "$0"


def fecha_corta(s):
    return (s or "—")[:10] if s else "—"


# ─────────────────────────────────────────────────────────────
#  Buscador dinámico de clientes (nombre, teléfono o ID)
# ─────────────────────────────────────────────────────────────
class ClientePicker(ctk.CTkFrame):
    """Caja de texto con resultados mientras se escribe.

    libre=True  -> se puede escribir un nombre que aún no existe (Nueva Venta:
                   el cliente se crea al guardar la venta).
    allow_create-> muestra el botón ➕ para crear el cliente al instante.
    Es compatible con un Entry: get / delete / insert.
    """

    def __init__(self, parent, db, placeholder="Buscar por nombre, teléfono o ID…",
                 excluir_id=None, libre=False, allow_create=False, on_select=None):
        super().__init__(parent, fg_color="transparent")
        self.db = db
        self.excluir_id = excluir_id
        self.libre = libre
        self.allow_create = allow_create
        self.on_select = on_select
        self._sel_id = None
        self._sel_nombre = ""
        self._job = None
        self._hide_job = None
        self._silent = False

        self.var = tk.StringVar()
        self.entry = entry_field(self, placeholder=placeholder, textvariable=self.var,
                                 height=40, corner_radius=10, font=_f(13))
        self.entry.pack(fill="x")
        self.lista = ctk.CTkFrame(self, fg_color=COLORS["bg_sidebar"], corner_radius=8,
                                  border_width=1, border_color=COLORS["border"])
        self.info = ctk.CTkLabel(self, text="", anchor="w", text_color=COLORS["accent3"],
                                 font=ctk.CTkFont(family=FONT_BODY, size=11))
        self.var.trace_add("write", self._on_type)
        inner = getattr(self.entry, "_entry", self.entry)
        inner.bind("<FocusIn>", lambda e: self._programar(0), add="+")
        inner.bind("<FocusOut>", lambda e: self._ocultar_luego(), add="+")
        inner.bind("<Escape>", lambda e: self._ocultar(), add="+")

    # --- API tipo Entry -------------------------------------------------
    def get(self):
        return self.var.get()

    def delete(self, *_):
        self.limpiar()

    def insert(self, _idx, texto):
        self._silent = True
        self.var.set(texto or "")
        self._silent = False
        self._sel_id = None
        self._sel_nombre = ""

    # --- API de selección -----------------------------------------------
    @property
    def cliente_id(self):
        if self._sel_id and self.var.get().strip() == self._sel_nombre:
            return self._sel_id
        return None

    def set_cliente(self, cid):
        c = self.db.get_cliente(cid) if cid else None
        if not c:
            self.limpiar(); return
        self._sel_id, self._sel_nombre = c["id"], c["nombre"]
        self._silent = True
        self.var.set(c["nombre"])
        self._silent = False
        self._ocultar()
        self._mostrar_info("✔ %s · %s" % (c["codigo"], c["nombre"]))

    def limpiar(self):
        self._sel_id, self._sel_nombre = None, ""
        self._silent = True
        self.var.set("")
        self._silent = False
        self._ocultar()
        self.info.pack_forget()

    def validar(self):
        """Devuelve (ok, mensaje)."""
        if self.cliente_id:
            return True, ""
        if not self.var.get().strip():
            return False, "Busca y selecciona el cliente que refirió."
        return False, "Selecciona un cliente de la lista (o créalo con ➕)."

    def set_estado(self, habilitado):
        self.entry.configure(state="normal" if habilitado else "disabled")

    # --- internos ---------------------------------------------------------
    def _mostrar_info(self, txt):
        self.info.configure(text=txt)
        self.info.pack(fill="x", pady=(2, 0))

    def _on_type(self, *_):
        if self._silent:
            return
        if self._sel_id and self.var.get().strip() != self._sel_nombre:
            self._sel_id, self._sel_nombre = None, ""
            self.info.pack_forget()
        self._programar(150)

    def _programar(self, ms):
        if self._job:
            try:
                self.after_cancel(self._job)
            except Exception:
                pass
        self._job = self.after(ms, self._buscar)

    def _buscar(self):
        self._job = None
        if self._hide_job:
            try:
                self.after_cancel(self._hide_job)
            except Exception:
                pass
            self._hide_job = None
        txt = self.var.get().strip()
        if self.cliente_id:      # ya hay uno elegido
            self._ocultar(); return
        res = self.db.buscar_clientes(txt, limite=6, excluir_id=self.excluir_id)
        for w in self.lista.winfo_children():
            w.destroy()
        for c in res:
            sub = "  ·  ".join(x for x in (c["codigo"], c.get("telefono") or "") if x)
            b = ctk.CTkButton(
                self.lista, text="%s    %s" % (c["nombre"], sub), anchor="w", height=30,
                fg_color="transparent", hover_color=COLORS["border"],
                text_color=COLORS["text"], corner_radius=6,
                font=ctk.CTkFont(family=FONT_BODY, size=12),
                command=lambda cid=c["id"]: self._elegir(cid))
            b.pack(fill="x", padx=4, pady=1)
        exacto = any(self.db.norm(c["nombre"]) == self.db.norm(txt) for c in res)
        if txt and not exacto:
            if self.allow_create:
                ctk.CTkButton(
                    self.lista, text="➕  Crear cliente «%s»" % txt, anchor="w", height=30,
                    fg_color=_tint(COLORS["accent3"], 0.18), hover_color=COLORS["border"],
                    text_color=COLORS["accent3"], corner_radius=6,
                    font=ctk.CTkFont(family=FONT_BODY, size=12, weight="bold"),
                    command=self._crear).pack(fill="x", padx=4, pady=(3, 4))
            elif self.libre:
                ctk.CTkLabel(self.lista, text="Cliente nuevo: se registrará al guardar la venta",
                             anchor="w", text_color=COLORS["accent4"],
                             font=ctk.CTkFont(family=FONT_BODY, size=11)
                             ).pack(fill="x", padx=10, pady=(2, 6))
        if not res and not txt:
            ctk.CTkLabel(self.lista, text="Aún no hay clientes registrados", anchor="w",
                         text_color=COLORS["text_dim"],
                         font=ctk.CTkFont(family=FONT_BODY, size=11)).pack(fill="x", padx=10, pady=6)
        if self.lista.winfo_children():
            self.lista.pack(fill="x", pady=(3, 0), after=self.entry)
        else:
            self._ocultar()

    def _elegir(self, cid):
        self.set_cliente(cid)
        if self.on_select:
            self.on_select(cid)

    def _crear(self):
        nombre = self.var.get().strip()
        dup = self.db.buscar_posible_duplicado(nombre)
        if dup and not messagebox.askyesno(
                "Posible duplicado",
                "Ya existe un cliente llamado «%s» (%s).\n¿Crear otro de todas formas?"
                % (dup[0]["nombre"], dup[0]["codigo"]), parent=self.winfo_toplevel()):
            self._elegir(dup[0]["id"]); return
        try:
            cid = self.db.add_cliente(nombre)
        except ValueError as e:
            messagebox.showerror("Error", str(e), parent=self.winfo_toplevel()); return
        self._elegir(cid)

    def _ocultar_luego(self):
        self._hide_job = self.after(220, self._ocultar)

    def _ocultar(self):
        self.lista.pack_forget()


# ─────────────────────────────────────────────────────────────
#  Formulario de cliente (nuevo / editar) con "¿es referido?"
# ─────────────────────────────────────────────────────────────
class ClienteFormWindow(ctk.CTkToplevel):
    def __init__(self, parent, db, cliente_id=None, on_saved=None):
        super().__init__(parent)
        self.db = db
        self.cid = cliente_id
        self.on_saved = on_saved
        self.configure(fg_color=COLORS["bg_dark"])
        self.title("Editar cliente" if cliente_id else "Nuevo cliente")
        self.geometry("560x640")
        self.minsize(520, 560)
        self.transient(parent.winfo_toplevel())
        self._build()
        self.after(120, self._enfocar)

    def _enfocar(self):
        try:
            self.grab_set(); self.focus_force(); self.e_nombre.focus()
        except Exception:
            pass

    def _lbl(self, parent, txt):
        ctk.CTkLabel(parent, text=txt, anchor="w", text_color=COLORS["text_dim"],
                     font=ctk.CTkFont(family=FONT_BODY, size=12)).pack(fill="x", pady=(10, 3))

    def _build(self):
        actual = self.db.get_cliente(self.cid) if self.cid else None
        rec = None
        if actual:
            for r in self.db.get_referidos_detalle():
                if r["referido_id"] == self.cid:
                    rec = r; break
        self.bloqueado = bool(rec and rec["estado"] == "entregada")

        head = ctk.CTkFrame(self, fg_color="transparent")
        head.pack(fill="x", padx=24, pady=(20, 4))
        icon_chip(head, "👤", COLORS["accent2"], size=40).pack(side="left", padx=(0, 12))
        box = ctk.CTkFrame(head, fg_color="transparent")
        box.pack(side="left")
        title_label(box, "Editar cliente" if actual else "Nuevo cliente", size=20).pack(anchor="w")
        ctk.CTkLabel(box, text=("ID  " + actual["codigo"]) if actual else "El ID se genera automáticamente",
                     text_color=COLORS["accent3"],
                     font=ctk.CTkFont(family=FONT_MONO, size=12)).pack(anchor="w")

        body = card(self)
        body.pack(fill="both", expand=True, padx=24, pady=10)
        f = ctk.CTkFrame(body, fg_color="transparent")
        f.pack(fill="both", expand=True, padx=18, pady=(4, 10))

        self._lbl(f, "Nombre *")
        self.e_nombre = entry_field(f, placeholder="Nombre del cliente")
        self.e_nombre.pack(fill="x")
        fila = ctk.CTkFrame(f, fg_color="transparent")
        fila.pack(fill="x")
        fila.grid_columnconfigure((0, 1), weight=1, uniform="a")
        l = ctk.CTkFrame(fila, fg_color="transparent"); l.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        r = ctk.CTkFrame(fila, fg_color="transparent"); r.grid(row=0, column=1, sticky="ew", padx=(6, 0))
        self._lbl(l, "Teléfono")
        self.e_tel = entry_field(l, placeholder="300 000 0000"); self.e_tel.pack(fill="x")
        self._lbl(r, "Correo")
        self.e_correo = entry_field(r, placeholder="correo@ejemplo.com"); self.e_correo.pack(fill="x")
        self._lbl(f, "Notas")
        self.e_notas = entry_field(f, placeholder="Observaciones (opcional)")
        self.e_notas.pack(fill="x")

        sep = ctk.CTkFrame(f, height=1, fg_color=COLORS["border"])
        sep.pack(fill="x", pady=(16, 0))
        self._lbl(f, "¿Este cliente es referido?")
        self.seg = ctk.CTkSegmentedButton(
            f, values=["NO", "SÍ"], command=self._on_seg, height=34,
            fg_color=COLORS["input_bg"], selected_color=COLORS["accent"],
            selected_hover_color="#0b8482", unselected_color=COLORS["input_bg"],
            unselected_hover_color=COLORS["border"], text_color=COLORS["text"],
            font=ctk.CTkFont(family=FONT_DISPLAY, size=12, weight="bold"))
        self.seg.set("NO")
        self.seg.pack(anchor="w")

        self.ref_box = ctk.CTkFrame(f, fg_color="transparent")
        ctk.CTkLabel(self.ref_box, text="Cliente que lo refirió *", anchor="w",
                     text_color=COLORS["text_dim"],
                     font=ctk.CTkFont(family=FONT_BODY, size=12)).pack(fill="x", pady=(10, 3))
        self.picker = ClientePicker(self.ref_box, self.db, excluir_id=self.cid, allow_create=True)
        self.picker.pack(fill="x")

        self.aviso = ctk.CTkLabel(f, text="", anchor="w", justify="left", wraplength=470,
                                  text_color=COLORS["accent4"],
                                  font=ctk.CTkFont(family=FONT_BODY, size=11))

        if actual:
            self.e_nombre.insert(0, actual["nombre"])
            self.e_tel.insert(0, actual.get("telefono") or "")
            self.e_correo.insert(0, actual.get("correo") or "")
            self.e_notas.insert(0, actual.get("notas") or "")
            if actual.get("referido_por_id"):
                self.seg.set("SÍ")
                self.picker.set_cliente(actual["referido_por_id"])
                self._on_seg("SÍ")
        if self.bloqueado:
            self.seg.configure(state="disabled")
            self.picker.set_estado(False)
            self.aviso.configure(text="🔒 La recompensa de este referido ya fue entregada: "
                                      "no se puede cambiar quién lo refirió.")
            self.aviso.pack(fill="x", pady=(8, 0))

        bar = ctk.CTkFrame(self, fg_color="transparent")
        bar.pack(fill="x", padx=24, pady=(0, 18))
        primary_btn(bar, "💾  Guardar cliente", self._guardar, width=170).pack(side="right")
        secondary_btn(bar, "Cancelar", self.destroy, width=110).pack(side="right", padx=8)

    def _on_seg(self, v):
        if v == "SÍ":
            self.ref_box.pack(fill="x", pady=(0, 4), after=self.seg)
        else:
            self.ref_box.pack_forget()

    def _guardar(self):
        nombre = self.e_nombre.get().strip()
        if not nombre:
            messagebox.showerror("Error", "El nombre es obligatorio.", parent=self); return
        ref_id = None
        if self.seg.get() == "SÍ" and not self.bloqueado:
            ok, msg = self.picker.validar()
            if not ok:
                messagebox.showerror("Falta el referente", msg, parent=self); return
            ref_id = self.picker.cliente_id
        elif self.bloqueado:
            ref_id = self.db.get_cliente(self.cid)["referido_por_id"]
        tel = self.e_tel.get().strip()
        if not self.cid:
            dup = self.db.buscar_posible_duplicado(nombre, tel)
            if dup and not messagebox.askyesno(
                    "Posible duplicado",
                    "Ya existe «%s» (%s) con el mismo nombre o teléfono.\n\n¿Crear de todas formas?"
                    % (dup[0]["nombre"], dup[0]["codigo"]), parent=self):
                return
        try:
            if self.cid:
                self.db.update_cliente(self.cid, nombre, tel, self.e_correo.get(),
                                       self.e_notas.get(), ref_id)
            else:
                self.db.add_cliente(nombre, tel, self.e_correo.get(), self.e_notas.get(), ref_id)
        except ValueError as e:
            messagebox.showerror("No se pudo guardar", str(e), parent=self); return
        if self.on_saved:
            self.on_saved()
        self.destroy()


# ─────────────────────────────────────────────────────────────
#  Utilidades visuales
# ─────────────────────────────────────────────────────────────
# Estilo compartido con Dashboard y Ventas
from tkinter import ttk
from views.dashboard import (C_CARD, C_BORDER, C_ROW, C_TEXT, C_TEXT2, C_MUTED,
                             C_OK, C_WARN, C_BAD)
FONT = "Segoe UI"


def _f(size=13, bold=False):
    return ctk.CTkFont(family=FONT, size=size, weight="bold" if bold else "normal")


def tile(parent, icon, titulo, valor, color):
    """Tarjeta de indicador: barra de color, título y número grande."""
    c = ctk.CTkFrame(parent, fg_color=C_CARD, corner_radius=14, height=74,
                     border_width=1, border_color=C_BORDER)
    c.pack_propagate(False)
    ctk.CTkFrame(c, width=4, fg_color=color, corner_radius=2).pack(
        side="left", fill="y", padx=(10, 0), pady=12)
    t = ctk.CTkFrame(c, fg_color="transparent")
    t.pack(side="left", padx=14, pady=8)
    ctk.CTkLabel(t, text=titulo, font=_f(12), text_color=C_MUTED, anchor="w").pack(anchor="w")
    lbl = ctk.CTkLabel(t, text=str(valor), font=_f(22, True), text_color=C_TEXT, anchor="w")
    lbl.pack(anchor="w")
    c.valor_label = lbl
    return c


def boton(parent, text, cmd, kind="ghost", width=None):
    est = {
        "primary": dict(fg_color=COLORS["accent"], hover_color="#0b8482",
                        text_color="#04110f", border_width=0),
        "ghost":   dict(fg_color="transparent", hover_color=C_BORDER,
                        text_color=C_TEXT, border_width=1, border_color=C_BORDER),
        "danger":  dict(fg_color="transparent", hover_color="#3a1f29",
                        text_color=C_BAD, border_width=1, border_color="#5a2a37"),
    }[kind]
    kw = dict(text=text, command=cmd, height=36, corner_radius=10, font=_f(13, True), **est)
    if width:
        kw["width"] = width
    return ctk.CTkButton(parent, **kw)


def combo(parent, values, width, cmd):
    return ctk.CTkComboBox(
        parent, values=values, width=width, height=36, corner_radius=10,
        fg_color=COLORS["input_bg"], border_color=C_BORDER, border_width=1,
        button_color=COLORS["accent"], button_hover_color="#0b8482",
        dropdown_fg_color=C_CARD, dropdown_hover_color=C_BORDER,
        font=_f(13), dropdown_font=_f(13), text_color=C_TEXT, command=cmd)


def segmentado(parent, valores, cmd):
    return ctk.CTkSegmentedButton(
        parent, values=valores, command=cmd, height=36, corner_radius=10,
        fg_color=COLORS["input_bg"], selected_color=COLORS["accent"],
        selected_hover_color="#0b8482", unselected_color=COLORS["input_bg"],
        unselected_hover_color=C_BORDER, text_color=C_TEXT,
        font=_f(13, True))


def buscador(parent, placeholder, width, on_change):
    """Caja de búsqueda con texto de ayuda visible; .get() / .set()."""
    e = entry_field(parent, placeholder=placeholder, width=width, height=36,
                    corner_radius=10, font=_f(13))
    e.bind("<KeyRelease>", lambda ev: on_change())

    def _set(v):
        e.delete(0, "end"); e.insert(0, v)
    e.set = _set
    return e


def encabezado(parent, titulo, subtitulo, boton_der=None):
    h = ctk.CTkFrame(parent, fg_color="transparent")
    h.pack(fill="x", padx=28, pady=(24, 4))
    izq = ctk.CTkFrame(h, fg_color="transparent")
    izq.pack(side="left")
    ctk.CTkLabel(izq, text=titulo, font=_f(28, True), text_color=C_TEXT, anchor="w").pack(anchor="w")
    ctk.CTkLabel(izq, text=subtitulo, font=_f(14), text_color=C_TEXT2, anchor="w").pack(anchor="w")
    if boton_der:
        boton_der.pack(in_=h, side="right", pady=6)
        boton_der.lift()          # sube el botón por encima del marco (si no, queda oculto)
    return h


def tabla(parent, cols):
    """cols = [(id, TÍTULO, ancho, anchor)]. Devuelve (marco, treeview)."""
    st = ttk.Style()
    st.theme_use("clam")
    st.configure("Gest.Treeview", background=C_CARD, foreground=C_TEXT, fieldbackground=C_CARD,
                 rowheight=44, font=(FONT, 11), borderwidth=0, bordercolor=C_CARD,
                 lightcolor=C_CARD, darkcolor=C_CARD)
    st.configure("Gest.Treeview.Heading", font=(FONT, 10, "bold"), background=C_ROW,
                 foreground=C_MUTED, borderwidth=0, relief="flat", padding=(6, 10))
    st.map("Gest.Treeview", background=[("selected", "#123044")],
           foreground=[("selected", C_TEXT)])
    st.map("Gest.Treeview.Heading", background=[("active", C_ROW)])
    st.layout("Gest.Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    marco = ctk.CTkFrame(parent, fg_color=C_CARD, corner_radius=14,
                         border_width=1, border_color=C_BORDER)
    ids = [c[0] for c in cols]
    tree = ttk.Treeview(marco, columns=ids, show="headings", style="Gest.Treeview", height=5)
    vsb = ttk.Scrollbar(marco, orient="vertical", command=tree.yview)
    tree.configure(yscrollcommand=vsb.set, takefocus=0)
    vsb.pack(side="right", fill="y", padx=(0, 4), pady=6)
    tree.pack(fill="both", expand=True, padx=6, pady=6)
    for cid, txt, w, an in cols:
        tree.heading(cid, text=txt, anchor=an)
        tree.column(cid, width=w, minwidth=50, anchor=an)
    tree.tag_configure("evenrow", background=C_CARD)
    tree.tag_configure("oddrow", background="#142530")
    return marco, tree


def _clave(txt):
    s = str(txt).strip()
    n = re.sub(r"[^\d.\-]", "", s.replace(",", ""))
    try:
        if n not in ("", "-", ".") and re.match(r"^[\$\d\s.,%\-]+$", s):
            return (0, float(n))
    except ValueError:
        pass
    return (1, s.lower())


def zebra(tree):
    for i, iid in enumerate(tree.get_children()):
        base = [t for t in tree.item(iid, "tags") if t not in ("evenrow", "oddrow")]
        tree.item(iid, tags=tuple(base) + (("evenrow",) if i % 2 == 0 else ("oddrow",)))


def habilitar_orden(tree, columnas):
    """Ordena al hacer clic en el encabezado (y alterna ascendente/descendente)."""
    estado = {}

    def ordenar(col):
        asc = not estado.get(col, False)
        estado.clear(); estado[col] = asc
        filas = [(_clave(tree.set(i, col)), i) for i in tree.get_children("")]
        filas.sort(key=lambda x: x[0], reverse=not asc)
        for pos, (_, iid) in enumerate(filas):
            tree.move(iid, "", pos)
        zebra(tree)
        for c in columnas:
            txt = tree.heading(c, "text").rstrip(" ▲▼")
            tree.heading(c, text=txt + ((" ▲" if asc else " ▼") if c == col else ""))

    for c in columnas:
        tree.heading(c, command=lambda col=c: ordenar(col))