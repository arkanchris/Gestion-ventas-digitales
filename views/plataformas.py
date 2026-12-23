import customtkinter as ctk
import tkinter as tk
from tkinter import messagebox, filedialog
from PIL import Image, ImageTk
import shutil, os
from widgets import COLORS, entry_field as _entry_field
from cliente_ui import (boton, encabezado, tabla, tile, habilitar_orden, _f,
                        C_CARD, C_BORDER, C_TEXT, C_TEXT2, C_MUTED, C_BAD, C_OK)


def entry_field(parent, placeholder="", **kw):
    kw.setdefault("height", 40)
    kw.setdefault("corner_radius", 10)
    kw.setdefault("font", _f(13))
    return _entry_field(parent, placeholder=placeholder, **kw)


class PlataformasView(ctk.CTkFrame):
    def __init__(self, parent, db, app):
        super().__init__(parent, fg_color=COLORS["bg_dark"], corner_radius=0)
        self.db = db
        self.app = app
        self.editing_id = None
        self.imagen_path = ""
        self._build()
        self._load()

    def _build(self):
        encabezado(self, "Plataformas", "Catálogo de plataformas, costos y precios de venta")

        # ── Resumen ──
        kp = ctk.CTkFrame(self, fg_color="transparent")
        kp.pack(fill="x", padx=28, pady=(10, 8))
        for i in range(3):
            kp.grid_columnconfigure(i, weight=1, uniform="k")
        self.k_total = tile(kp, "📺", "Plataformas", "0", COLORS["accent2"])
        self.k_total.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.k_act = tile(kp, "✅", "Activas", "0", COLORS["accent3"])
        self.k_act.grid(row=0, column=1, sticky="ew", padx=6)
        self.k_gan = tile(kp, "💰", "Ganancia promedio", "$0", COLORS["accent4"])
        self.k_gan.grid(row=0, column=2, sticky="ew", padx=(6, 0))

        main = ctk.CTkFrame(self, fg_color="transparent")
        main.pack(fill="both", expand=True, padx=28, pady=(0, 14))
        main.grid_columnconfigure(0, weight=0, minsize=350)
        main.grid_columnconfigure(1, weight=1)
        main.grid_rowconfigure(0, weight=1)

        # ── Izquierda: formulario ──
        left = ctk.CTkFrame(main, fg_color=C_CARD, corner_radius=16,
                            border_width=1, border_color=C_BORDER, width=350)
        left.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
        # barra inferior fija (siempre visible): activa + Guardar / Limpiar
        pinned = ctk.CTkFrame(left, fg_color="transparent")
        pinned.pack(side="bottom", fill="x", padx=14, pady=(0, 14))
        form_scroll = ctk.CTkScrollableFrame(left, fg_color="transparent", corner_radius=16,
                                             scrollbar_button_color=C_BORDER, width=320)
        form_scroll.pack(fill="both", expand=True, padx=2, pady=(6, 0))

        ctk.CTkLabel(form_scroll, text="Nueva / editar plataforma", font=_f(16, True),
                     text_color=C_TEXT).pack(anchor="w", padx=12, pady=(10, 2))
        ctk.CTkLabel(form_scroll, text="Completa los datos y guarda", font=_f(12),
                     text_color=C_MUTED).pack(anchor="w", padx=12, pady=(0, 6))

        def campo(texto, placeholder):
            ctk.CTkLabel(form_scroll, text=texto, anchor="w", font=_f(12, True),
                         text_color=C_TEXT2).pack(fill="x", padx=12, pady=(8, 4))
            e = entry_field(form_scroll, placeholder=placeholder)
            e.pack(fill="x", padx=12)
            return e

        self.e_nombre = campo("Nombre de la plataforma *", "Ej: Netflix, Disney+")
        self.e_costo = campo("🔒 Costo de compra (interno)", "0.00")
        self.e_precio = campo("Precio de venta al cliente", "0.00")

        # ── Imagen ──
        ctk.CTkFrame(form_scroll, height=1, fg_color=C_BORDER).pack(fill="x", padx=12, pady=14)
        ctk.CTkLabel(form_scroll, text="Icono / logo", anchor="w", font=_f(12, True),
                     text_color=C_TEXT2).pack(fill="x", padx=12)
        ctk.CTkLabel(form_scroll, text="Imagen cuadrada (PNG 200×200 o similar)", anchor="w",
                     font=_f(11), text_color=C_MUTED).pack(fill="x", padx=12, pady=(0, 6))

        fila_img = ctk.CTkFrame(form_scroll, fg_color="transparent")
        fila_img.pack(fill="x", padx=12)
        self.img_preview_frame = ctk.CTkFrame(fila_img, fg_color=COLORS["input_bg"],
                                              corner_radius=12, width=96, height=96,
                                              border_width=1, border_color=C_BORDER)
        self.img_preview_frame.pack(side="left")
        self.img_preview_frame.pack_propagate(False)
        self.img_preview_label = ctk.CTkLabel(
            self.img_preview_frame, text="Sin\nicono", font=_f(11), text_color=C_MUTED)
        self.img_preview_label.place(relx=0.5, rely=0.5, anchor="center")

        col_btn = ctk.CTkFrame(fila_img, fg_color="transparent")
        col_btn.pack(side="left", padx=12)
        boton(col_btn, "📂  Seleccionar", self._select_imagen, "ghost", 130).pack(pady=(0, 6))
        boton(col_btn, "✕  Quitar", self._quitar_imagen, "ghost", 130).pack()

        self.img_name_label = ctk.CTkLabel(form_scroll, text="", font=_f(11),
                                           text_color=COLORS["accent3"], anchor="w")
        self.img_name_label.pack(fill="x", padx=12, pady=(4, 0))

        ctk.CTkFrame(pinned, height=1, fg_color=C_BORDER).pack(fill="x", pady=(0, 10))
        self.activa_var = tk.BooleanVar(value=True)
        ctk.CTkCheckBox(pinned, text="Plataforma activa", variable=self.activa_var,
                        checkbox_width=20, checkbox_height=20, corner_radius=6,
                        fg_color=COLORS["accent"], font=_f(13),
                        text_color=C_TEXT).pack(anchor="w", padx=4, pady=(0, 10))

        btn_row = ctk.CTkFrame(pinned, fg_color="transparent")
        btn_row.pack(fill="x")
        boton(btn_row, "💾  Guardar", self._guardar, "primary", 150).pack(side="left", padx=(0, 8))
        boton(btn_row, "🗑  Limpiar", self._limpiar, "ghost", 120).pack(side="left")

        # ── Derecha: lista ──
        right = ctk.CTkFrame(main, fg_color="transparent")
        right.grid(row=0, column=1, sticky="nsew")
        right.grid_rowconfigure(0, weight=1)
        right.grid_columnconfigure(0, weight=1)

        cols = [("id", "#", 50, "center"), ("icono", "ICONO", 60, "center"),
                ("nombre", "PLATAFORMA", 190, "w"), ("costo", "COSTO", 90, "e"),
                ("precio", "PRECIO", 90, "e"), ("ganancia", "GANANCIA", 100, "e"),
                ("activa", "ESTADO", 90, "center")]
        table_frame, self.tree = tabla(right, cols)
        table_frame.grid(row=0, column=0, sticky="nsew")
        self.tree.configure(selectmode="browse")
        habilitar_orden(self.tree, [c[0] for c in cols])
        self.tree.tag_configure("inactiva", foreground=C_MUTED)

        act = ctk.CTkFrame(right, fg_color="transparent")
        act.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        boton(act, "✏️  Cargar para editar", self._cargar_edicion, "primary", 190).pack(side="left", padx=(0, 8))
        boton(act, "🗑  Eliminar", self._eliminar, "danger", 130).pack(side="left")
        ctk.CTkLabel(act, text="Doble clic en una fila para editarla", font=_f(12),
                     text_color=C_MUTED).pack(side="right")

        self.tree.bind("<Double-1>", lambda e: self._cargar_edicion())

    def _select_imagen(self):
        path = filedialog.askopenfilename(
            title="Seleccionar imagen de la plataforma",
            filetypes=[("Imágenes", "*.png *.jpg *.jpeg *.gif *.bmp *.webp"),
                       ("Todos", "*.*")]
        )
        if not path:
            return
        # Copy to icons folder inside project
        icons_dir = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "icons")
        os.makedirs(icons_dir, exist_ok=True)
        ext = os.path.splitext(path)[1]
        nombre_safe = self.e_nombre.get().strip().replace(" ", "_") or "plataforma"
        dest = os.path.join(icons_dir, f"{nombre_safe}{ext}")
        shutil.copy2(path, dest)
        self.imagen_path = dest
        self._show_preview(dest)
        self.img_name_label.configure(text=f"✅  {os.path.basename(dest)}")

    def _quitar_imagen(self):
        self.imagen_path = ""
        self.img_preview_label.configure(text="Sin\nicono", image=None)
        try:
            self.img_preview_label.configure(image="")
        except:
            pass
        self.img_name_label.configure(text="")

    def _show_preview(self, path):
        if not path or not os.path.exists(path):
            return
        try:
            img = Image.open(path).convert("RGBA")
            img.thumbnail((90, 90), Image.LANCZOS)
            ctk_img = ctk.CTkImage(light_image=img, dark_image=img, size=(90, 90))
            self.img_preview_label.configure(image=ctk_img, text="")
            self.img_preview_label._image = ctk_img  # keep reference
        except Exception as e:
            self.img_preview_label.configure(text="Error\ncargando")

    def _load(self):
        self.tree.delete(*self.tree.get_children())
        plats = self.db.get_plataformas()
        for i, p in enumerate(plats):
            ganancia = p["precio_venta"] - p["costo_compra"]
            estado = "Activa" if p["activa"] else "Inactiva"
            icono = "🖼️" if p.get("imagen_path") and os.path.exists(
                p.get("imagen_path", "")) else "—"
            tags = ["evenrow" if i % 2 == 0 else "oddrow"]
            if not p["activa"]:
                tags.append("inactiva")
            self.tree.insert("", "end", iid=str(p["id"]), values=(
                p["id"],
                icono,
                p["nombre"],
                f"${p['costo_compra']:,.0f}",
                f"${p['precio_venta']:,.0f}",
                f"${ganancia:,.0f}",
                estado,
            ), tags=tuple(tags))
        activas = [p for p in plats if p["activa"]]
        self.k_total.valor_label.configure(text=str(len(plats)))
        self.k_act.valor_label.configure(text=str(len(activas)))
        prom = (sum(p["precio_venta"] - p["costo_compra"] for p in activas) / len(activas)) if activas else 0
        self.k_gan.valor_label.configure(text="${:,.0f}".format(prom))

    def _guardar(self):
        nombre = self.e_nombre.get().strip()
        if not nombre:
            messagebox.showerror("Error", "El nombre es obligatorio.")
            return
        try:
            costo = float(self.e_costo.get() or 0)
            precio = float(self.e_precio.get() or 0)
        except ValueError:
            messagebox.showerror("Error", "Los precios deben ser números.")
            return

        if self.editing_id:
            self.db.update_plataforma(
                self.editing_id, nombre, costo, precio,
                int(self.activa_var.get()), self.imagen_path)
            messagebox.showinfo("✅", "Plataforma actualizada correctamente.")
        else:
            self.db.add_plataforma(nombre, costo, precio, self.imagen_path)
            messagebox.showinfo("✅", "Plataforma creada correctamente.")
        self._limpiar()
        self._load()

    def _cargar_edicion(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Selección", "Selecciona una plataforma.")
            return
        pid = int(sel[0])
        for p in self.db.get_plataformas():
            if p["id"] == pid:
                self.editing_id = pid
                self.e_nombre.delete(0, "end")
                self.e_nombre.insert(0, p["nombre"])
                self.e_costo.delete(0, "end")
                self.e_costo.insert(0, str(p["costo_compra"]))
                self.e_precio.delete(0, "end")
                self.e_precio.insert(0, str(p["precio_venta"]))
                self.activa_var.set(bool(p["activa"]))
                self.imagen_path = p.get("imagen_path", "")
                if self.imagen_path and os.path.exists(self.imagen_path):
                    self._show_preview(self.imagen_path)
                    self.img_name_label.configure(
                        text=f"✅  {os.path.basename(self.imagen_path)}")
                else:
                    self._quitar_imagen()
                break

    def _eliminar(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showwarning("Selección", "Selecciona una plataforma.")
            return
        if messagebox.askyesno("Confirmar", "¿Eliminar esta plataforma?"):
            self.db.delete_plataforma(int(sel[0]))
            self._load()

    def _limpiar(self):
        self.editing_id = None
        self.imagen_path = ""
        self.e_nombre.delete(0, "end")
        self.e_costo.delete(0, "end")
        self.e_precio.delete(0, "end")
        self.activa_var.set(True)
        self._quitar_imagen()