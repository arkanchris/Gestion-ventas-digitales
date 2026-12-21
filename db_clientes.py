"""Clientes y referidos (se mezcla dentro de Database).

El referido se guarda en el CLIENTE (clientes.referido_por_id), no en la venta.
"""
import re
import unicodedata
from datetime import datetime

ESTADOS = ("pendiente", "elegible", "entregada", "cancelada")
TRANSICIONES = {
    "pendiente": ("cancelada",),
    "elegible":  ("entregada", "cancelada"),
    "entregada": (),
    "cancelada": ("pendiente",),
}
TIPOS_DEFECTO = "Descuento en renovación,Mes gratis,Regalo,Otro"


def _ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def _hoy():
    return datetime.now().strftime("%Y-%m-%d")


class ClientesMixin:

    # ── Inicialización / migración ───────────────────────────
    def _init_clientes(self, conn):
        c = conn
        c.execute("""CREATE TABLE IF NOT EXISTS clientes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT UNIQUE,
            nombre TEXT NOT NULL,
            nombre_norm TEXT,
            telefono TEXT DEFAULT '',
            correo TEXT DEFAULT '',
            notas TEXT DEFAULT '',
            referido_por_id INTEGER,
            fecha_referido TEXT,
            activo INTEGER DEFAULT 1,
            fecha_registro TEXT,
            FOREIGN KEY(referido_por_id) REFERENCES clientes(id))""")
        c.execute("""CREATE TABLE IF NOT EXISTS recompensas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            referido_id INTEGER UNIQUE NOT NULL,
            referente_id INTEGER NOT NULL,
            estado TEXT DEFAULT 'pendiente',
            tipo TEXT DEFAULT '',
            descripcion TEXT DEFAULT '',
            fecha_entrega TEXT DEFAULT '',
            observaciones TEXT DEFAULT '',
            fecha_creacion TEXT,
            fecha_actualizacion TEXT,
            FOREIGN KEY(referido_id) REFERENCES clientes(id),
            FOREIGN KEY(referente_id) REFERENCES clientes(id))""")
        c.execute("""CREATE TABLE IF NOT EXISTS ref_historial (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            cliente_id INTEGER,
            recompensa_id INTEGER,
            evento TEXT,
            detalle TEXT,
            fecha TEXT)""")
        try:
            c.execute("ALTER TABLE ventas ADD COLUMN cliente_id INTEGER")
        except Exception:
            pass
        c.execute("CREATE INDEX IF NOT EXISTS ix_ventas_cliente ON ventas(cliente_id)")
        c.execute("CREATE INDEX IF NOT EXISTS ix_clientes_ref ON clientes(referido_por_id)")
        for k, v in (("ref_min_ventas", "1"), ("ref_monto_min", "0"),
                     ("ref_tipos", TIPOS_DEFECTO)):
            c.execute("INSERT OR IGNORE INTO configuracion (clave,valor) VALUES (?,?)", (k, v))

        hecho = c.execute("SELECT valor FROM configuracion WHERE clave='migracion_clientes_v1'").fetchone()
        if not hecho:
            self._migrar_clientes(c)
            c.execute("INSERT OR REPLACE INTO configuracion (clave,valor) VALUES ('migracion_clientes_v1','1')")

    def _migrar_clientes(self, c):
        filas = c.execute("""SELECT id, cliente, telefono FROM ventas
                             WHERE cliente_id IS NULL ORDER BY id""").fetchall()
        mapa = {}
        for r in filas:
            nombre = (r["cliente"] or "").strip()
            if not nombre:
                continue
            n = self.norm(nombre)
            if n not in mapa:
                ex = c.execute("SELECT id FROM clientes WHERE nombre_norm=?", (n,)).fetchone()
                if ex:
                    mapa[n] = ex["id"]
                else:
                    mapa[n] = self._insert_cliente(c, nombre, (r["telefono"] or "").strip())
            c.execute("UPDATE ventas SET cliente_id=? WHERE id=?", (mapa[n], r["id"]))

    def _insert_cliente(self, c, nombre, telefono="", correo="", notas="",
                        referido_por_id=None):
        cur = c.execute("""INSERT INTO clientes
            (nombre,nombre_norm,telefono,correo,notas,referido_por_id,fecha_referido,
             activo,fecha_registro) VALUES (?,?,?,?,?,?,?,1,?)""",
            (nombre.strip(), self.norm(nombre), telefono, correo, notas,
             referido_por_id, _hoy() if referido_por_id else None, _ahora()))
        cid = cur.lastrowid
        c.execute("UPDATE clientes SET codigo=? WHERE id=?", ("CL-%04d" % cid, cid))
        return cid

    # ── Utilidades ───────────────────────────────────────────
    @staticmethod
    def norm(texto):
        t = unicodedata.normalize("NFD", (texto or "").strip().lower())
        t = "".join(ch for ch in t if unicodedata.category(ch) != "Mn")
        return re.sub(r"\s+", " ", t)

    @staticmethod
    def _solo_digitos(t):
        return re.sub(r"\D", "", t or "")

    def _hist(self, c, cliente_id, evento, detalle="", recompensa_id=None):
        c.execute("""INSERT INTO ref_historial (cliente_id,recompensa_id,evento,detalle,fecha)
                     VALUES (?,?,?,?,?)""", (cliente_id, recompensa_id, evento, detalle, _ahora()))

    # ── CRUD de clientes ─────────────────────────────────────
    def resolver_cliente(self, nombre):
        """Devuelve el id del cliente con ese nombre; lo crea si no existe."""
        nombre = (nombre or "").strip()
        if not nombre:
            return None
        conn = self.get_conn()
        r = conn.execute("SELECT id FROM clientes WHERE nombre_norm=? ORDER BY id LIMIT 1",
                         (self.norm(nombre),)).fetchone()
        if r:
            cid = r["id"]
        else:
            cid = self._insert_cliente(conn, nombre)
            self._hist(conn, cid, "cliente_creado", "Creado desde una venta")
        conn.commit(); conn.close()
        return cid

    def buscar_posible_duplicado(self, nombre, telefono="", excluir_id=None):
        conn = self.get_conn()
        out = []
        n = self.norm(nombre)
        if n:
            out += conn.execute("SELECT * FROM clientes WHERE nombre_norm=? AND id<>?",
                                (n, excluir_id or 0)).fetchall()
        d = self._solo_digitos(telefono)
        if len(d) >= 7:
            for r in conn.execute("SELECT * FROM clientes WHERE telefono<>'' AND id<>?",
                                  (excluir_id or 0,)).fetchall():
                if self._solo_digitos(r["telefono"]) == d and r["id"] not in [o["id"] for o in out]:
                    out.append(r)
        conn.close()
        return [dict(o) for o in out]

    def _validar_referente(self, conn, cliente_id, referente_id):
        if not referente_id:
            return
        if cliente_id and int(referente_id) == int(cliente_id):
            raise ValueError("Un cliente no puede referirse a sí mismo.")
        if not conn.execute("SELECT 1 FROM clientes WHERE id=?", (referente_id,)).fetchone():
            raise ValueError("El cliente que refirió no existe.")
        if cliente_id:  # evitar ciclos A→B→A
            actual, vistos = referente_id, set()
            while actual and actual not in vistos:
                if int(actual) == int(cliente_id):
                    raise ValueError("Esa relación crearía un ciclo de referidos.")
                vistos.add(actual)
                r = conn.execute("SELECT referido_por_id FROM clientes WHERE id=?",
                                 (actual,)).fetchone()
                actual = r["referido_por_id"] if r else None

    def add_cliente(self, nombre, telefono="", correo="", notas="", referido_por_id=None):
        nombre = (nombre or "").strip()
        if not nombre:
            raise ValueError("El nombre es obligatorio.")
        conn = self.get_conn()
        try:
            self._validar_referente(conn, None, referido_por_id)
            cid = self._insert_cliente(conn, nombre, (telefono or "").strip(),
                                       (correo or "").strip(), (notas or "").strip(),
                                       referido_por_id or None)
            self._hist(conn, cid, "cliente_creado", "Registro manual")
            if referido_por_id:
                self._crear_recompensa(conn, cid, referido_por_id)
            conn.commit()
        finally:
            conn.close()
        return cid

    def _crear_recompensa(self, conn, referido_id, referente_id):
        ex = conn.execute("SELECT id FROM recompensas WHERE referido_id=?", (referido_id,)).fetchone()
        if ex:
            return ex["id"]
        cur = conn.execute("""INSERT INTO recompensas
            (referido_id,referente_id,estado,fecha_creacion,fecha_actualizacion)
            VALUES (?,?, 'pendiente', ?, ?)""", (referido_id, referente_id, _ahora(), _ahora()))
        rid = cur.lastrowid
        nom = conn.execute("SELECT nombre FROM clientes WHERE id=?", (referente_id,)).fetchone()["nombre"]
        self._hist(conn, referido_id, "referido_registrado", "Referido por %s" % nom, rid)
        self._hist(conn, referente_id, "referido_registrado", "Refirió a un nuevo cliente", rid)
        return rid

    def update_cliente(self, cid, nombre, telefono="", correo="", notas="", referido_por_id=None):
        nombre = (nombre or "").strip()
        if not nombre:
            raise ValueError("El nombre es obligatorio.")
        referido_por_id = referido_por_id or None
        conn = self.get_conn()
        try:
            cur = conn.execute("SELECT * FROM clientes WHERE id=?", (cid,)).fetchone()
            if not cur:
                raise ValueError("El cliente no existe.")
            rec = conn.execute("SELECT * FROM recompensas WHERE referido_id=?", (cid,)).fetchone()
            cambia = (cur["referido_por_id"] or None) != referido_por_id
            if cambia:
                if rec and rec["estado"] == "entregada":
                    raise ValueError("No se puede cambiar quién refirió: la recompensa ya fue entregada.")
                self._validar_referente(conn, cid, referido_por_id)
            conn.execute("""UPDATE clientes SET nombre=?,nombre_norm=?,telefono=?,correo=?,notas=?
                            WHERE id=?""", (nombre, self.norm(nombre), telefono.strip(),
                                            correo.strip(), notas.strip(), cid))
            if cur["nombre"] != nombre:  # mantener coherentes las ventas
                conn.execute("UPDATE ventas SET cliente=? WHERE cliente_id=?", (nombre, cid))
            if cambia:
                conn.execute("UPDATE clientes SET referido_por_id=?, fecha_referido=? WHERE id=?",
                             (referido_por_id, _hoy() if referido_por_id else None, cid))
                if rec:
                    if referido_por_id:
                        conn.execute("""UPDATE recompensas SET referente_id=?,fecha_actualizacion=?
                                        WHERE id=?""", (referido_por_id, _ahora(), rec["id"]))
                        self._hist(conn, cid, "referente_cambiado", "Se cambió quién lo refirió", rec["id"])
                    else:
                        conn.execute("""UPDATE recompensas SET estado='cancelada',
                            observaciones=?,fecha_actualizacion=? WHERE id=?""",
                            ("Se quitó el referido", _ahora(), rec["id"]))
                        self._hist(conn, cid, "referido_quitado", "Ya no figura como referido", rec["id"])
                elif referido_por_id:
                    self._crear_recompensa(conn, cid, referido_por_id)
            conn.commit()
        finally:
            conn.close()

    def get_cliente(self, cid):
        conn = self.get_conn()
        r = conn.execute("""SELECT c.*, r.nombre AS referente_nombre, r.codigo AS referente_codigo
                            FROM clientes c LEFT JOIN clientes r ON r.id=c.referido_por_id
                            WHERE c.id=?""", (cid,)).fetchone()
        conn.close()
        return dict(r) if r else None

    def eliminar_cliente(self, cid):
        conn = self.get_conn()
        try:
            if conn.execute("SELECT 1 FROM ventas WHERE cliente_id=?", (cid,)).fetchone():
                raise ValueError("No se puede eliminar: el cliente tiene ventas registradas.")
            if conn.execute("SELECT 1 FROM clientes WHERE referido_por_id=?", (cid,)).fetchone():
                raise ValueError("No se puede eliminar: el cliente tiene referidos.")
            if conn.execute("""SELECT 1 FROM recompensas WHERE estado='entregada'
                               AND (referido_id=? OR referente_id=?)""", (cid, cid)).fetchone():
                raise ValueError("No se puede eliminar: tiene una recompensa entregada.")
            conn.execute("DELETE FROM recompensas WHERE referido_id=? OR referente_id=?", (cid, cid))
            conn.execute("DELETE FROM clientes WHERE id=?", (cid,))
            conn.commit()
        finally:
            conn.close()

    # ── Listados / búsqueda ──────────────────────────────────
    def get_clientes(self, busqueda="", filtro="todos"):
        self.recalcular_recompensas()
        conn = self.get_conn()
        q = """SELECT c.*, r.nombre AS referente_nombre,
            (SELECT COUNT(*) FROM clientes x WHERE x.referido_por_id=c.id AND x.activo=1) AS n_referidos,
            (SELECT COUNT(*) FROM ventas v WHERE v.cliente_id=c.id) AS n_ventas,
            (SELECT COALESCE(SUM(precio_venta),0) FROM ventas v
              WHERE v.cliente_id=c.id AND v.estado_pago='pagada') AS total_pagado
            FROM clientes c LEFT JOIN clientes r ON r.id=c.referido_por_id
            WHERE c.activo=1"""
        p = []
        if busqueda:
            like = "%" + self.norm(busqueda) + "%"
            q += " AND (c.nombre_norm LIKE ? OR LOWER(c.codigo) LIKE ? OR c.telefono LIKE ?)"
            p += [like, like, "%" + busqueda.strip() + "%"]
        if filtro == "referidos":
            q += " AND c.referido_por_id IS NOT NULL"
        elif filtro == "referentes":
            q += " AND EXISTS (SELECT 1 FROM clientes x WHERE x.referido_por_id=c.id)"
        elif filtro == "sin_referir":
            q += " AND c.referido_por_id IS NULL"
        q += " ORDER BY c.nombre_norm"
        rows = [dict(r) for r in conn.execute(q, p).fetchall()]
        conn.close()
        return rows

    def buscar_clientes(self, texto, limite=8, excluir_id=None):
        conn = self.get_conn()
        t = (texto or "").strip()
        if not t:
            rows = conn.execute("""SELECT id,codigo,nombre,telefono FROM clientes
                WHERE activo=1 AND id<>? ORDER BY nombre_norm LIMIT ?""",
                (excluir_id or 0, limite)).fetchall()
        else:
            like = "%" + self.norm(t) + "%"
            rows = conn.execute("""SELECT id,codigo,nombre,telefono FROM clientes
                WHERE activo=1 AND id<>? AND (nombre_norm LIKE ? OR LOWER(codigo) LIKE ?
                      OR telefono LIKE ?) ORDER BY nombre_norm LIMIT ?""",
                (excluir_id or 0, like, like, "%" + t + "%", limite)).fetchall()
        conn.close()
        return [dict(r) for r in rows]

    # ── Reglas de recompensa ─────────────────────────────────
    def get_ref_config(self):
        cfg = self.get_config()
        try:
            mv = max(1, int(float(cfg.get("ref_min_ventas", "1"))))
        except ValueError:
            mv = 1
        try:
            mm = max(0.0, float(cfg.get("ref_monto_min", "0")))
        except ValueError:
            mm = 0.0
        tipos = [t.strip() for t in cfg.get("ref_tipos", TIPOS_DEFECTO).split(",") if t.strip()]
        return {"min_ventas": mv, "monto_min": mm, "tipos": tipos or TIPOS_DEFECTO.split(",")}

    def set_ref_config(self, min_ventas, monto_min, tipos):
        mv = int(min_ventas)
        if mv < 1:
            raise ValueError("Las compras mínimas deben ser 1 o más.")
        mm = float(monto_min)
        if mm < 0:
            raise ValueError("El monto mínimo no puede ser negativo.")
        tl = [t.strip() for t in tipos if t.strip()]
        if not tl:
            raise ValueError("Debe existir al menos un tipo de recompensa.")
        self.set_config("ref_min_ventas", str(mv))
        self.set_config("ref_monto_min", str(mm))
        self.set_config("ref_tipos", ",".join(tl))
        self.recalcular_recompensas()

    def recalcular_recompensas(self):
        """pendiente <-> elegible según compras PAGADAS del referido."""
        cfg = self.get_ref_config()
        conn = self.get_conn()
        filas = conn.execute("""SELECT r.id, r.estado, r.referido_id,
            (SELECT COUNT(*) FROM ventas v WHERE v.cliente_id=r.referido_id AND v.estado_pago='pagada') AS n,
            (SELECT COALESCE(SUM(precio_venta),0) FROM ventas v
              WHERE v.cliente_id=r.referido_id AND v.estado_pago='pagada') AS monto
            FROM recompensas r WHERE r.estado IN ('pendiente','elegible')""").fetchall()
        for f in filas:
            ok = f["n"] >= cfg["min_ventas"] and f["monto"] >= cfg["monto_min"]
            nuevo = "elegible" if ok else "pendiente"
            if nuevo != f["estado"]:
                conn.execute("UPDATE recompensas SET estado=?,fecha_actualizacion=? WHERE id=?",
                             (nuevo, _ahora(), f["id"]))
                self._hist(conn, f["referido_id"], "estado_" + nuevo,
                           "Ahora cumple las condiciones" if ok else "Ya no cumple las condiciones",
                           f["id"])
        conn.commit(); conn.close()

    # ── Gestión de referidos ─────────────────────────────────
    _SEL_REF = """SELECT r.id AS recompensa_id, r.estado, r.tipo, r.descripcion, r.fecha_entrega,
        r.observaciones, r.fecha_creacion,
        a.id AS referido_id, a.codigo AS referido_codigo, a.nombre AS referido_nombre,
        a.fecha_referido,
        b.id AS referente_id, b.codigo AS referente_codigo, b.nombre AS referente_nombre,
        (SELECT COUNT(*) FROM ventas v WHERE v.cliente_id=a.id) AS n_compras,
        (SELECT COUNT(*) FROM ventas v WHERE v.cliente_id=a.id AND v.estado_pago='pagada') AS n_pagadas,
        (SELECT COALESCE(SUM(precio_venta),0) FROM ventas v
          WHERE v.cliente_id=a.id AND v.estado_pago='pagada') AS monto_pagado
        FROM recompensas r JOIN clientes a ON a.id=r.referido_id
        JOIN clientes b ON b.id=r.referente_id"""

    def get_referidos_detalle(self, busqueda="", estado=""):
        self.recalcular_recompensas()
        conn = self.get_conn()
        q, p = self._SEL_REF + " WHERE 1=1", []
        if estado:
            q += " AND r.estado=?"; p.append(estado)
        if busqueda:
            like = "%" + self.norm(busqueda) + "%"
            q += " AND (a.nombre_norm LIKE ? OR b.nombre_norm LIKE ? OR a.codigo LIKE ? OR b.codigo LIKE ?)"
            p += [like, like, "%" + busqueda.upper() + "%", "%" + busqueda.upper() + "%"]
        q += " ORDER BY a.fecha_referido DESC, r.id DESC"
        rows = [dict(r) for r in conn.execute(q, p).fetchall()]
        conn.close()
        return rows

    def get_referentes(self, busqueda=""):
        self.recalcular_recompensas()
        conn = self.get_conn()
        q = """SELECT b.id, b.codigo, b.nombre, b.telefono,
            COUNT(a.id) AS n_referidos,
            SUM(CASE WHEN EXISTS (SELECT 1 FROM ventas v WHERE v.cliente_id=a.id) THEN 1 ELSE 0 END) AS con_compra,
            COALESCE(SUM(CASE WHEN r.estado='elegible' THEN 1 ELSE 0 END),0) AS elegibles,
            COALESCE(SUM(CASE WHEN r.estado='entregada' THEN 1 ELSE 0 END),0) AS entregadas,
            COALESCE(SUM(CASE WHEN r.estado='pendiente' THEN 1 ELSE 0 END),0) AS pendientes,
            MAX(a.fecha_referido) AS ultimo
            FROM clientes b JOIN clientes a ON a.referido_por_id=b.id AND a.activo=1
            LEFT JOIN recompensas r ON r.referido_id=a.id
            WHERE b.activo=1"""
        p = []
        if busqueda:
            q += " AND (b.nombre_norm LIKE ? OR b.codigo LIKE ?)"
            p += ["%" + self.norm(busqueda) + "%", "%" + busqueda.upper() + "%"]
        q += " GROUP BY b.id ORDER BY n_referidos DESC, b.nombre_norm"
        rows = [dict(r) for r in conn.execute(q, p).fetchall()]
        conn.close()
        return rows

    def get_recompensas(self, estado="", busqueda=""):
        return self.get_referidos_detalle(busqueda, estado)

    def get_recompensa(self, rid):
        conn = self.get_conn()
        r = conn.execute(self._SEL_REF + " WHERE r.id=?", (rid,)).fetchone()
        conn.close()
        return dict(r) if r else None

    def actualizar_recompensa(self, rid, estado, tipo="", descripcion="",
                              fecha_entrega="", observaciones=""):
        if estado not in ESTADOS:
            raise ValueError("Estado no válido.")
        self.recalcular_recompensas()
        conn = self.get_conn()
        try:
            r = conn.execute("SELECT * FROM recompensas WHERE id=?", (rid,)).fetchone()
            if not r:
                raise ValueError("La recompensa no existe.")
            actual = r["estado"]
            if estado != actual and estado not in TRANSICIONES[actual]:
                if actual == "entregada":
                    raise ValueError("Una recompensa entregada no se puede modificar de estado.")
                if estado == "entregada":
                    raise ValueError("Solo se puede entregar una recompensa en estado Elegible.")
                raise ValueError("Cambio de estado no permitido (%s → %s)." % (actual, estado))
            if actual == "entregada":
                # solo observaciones
                conn.execute("UPDATE recompensas SET observaciones=?,fecha_actualizacion=? WHERE id=?",
                             (observaciones, _ahora(), rid))
                conn.commit(); return
            if estado == "entregada":
                if not tipo.strip():
                    raise ValueError("Indica el tipo de recompensa entregada.")
                if not fecha_entrega.strip():
                    raise ValueError("Indica la fecha de entrega.")
            if estado == "cancelada" and not observaciones.strip():
                raise ValueError("Escribe el motivo de la cancelación en observaciones.")
            conn.execute("""UPDATE recompensas SET estado=?,tipo=?,descripcion=?,fecha_entrega=?,
                observaciones=?,fecha_actualizacion=? WHERE id=?""",
                (estado, tipo.strip(), descripcion.strip(),
                 fecha_entrega.strip() if estado == "entregada" else "",
                 observaciones.strip(), _ahora(), rid))
            if estado != actual:
                det = {"entregada": "Entregada: %s" % tipo.strip(),
                       "cancelada": "Cancelada: %s" % observaciones.strip(),
                       "pendiente": "Reactivada"}.get(estado, "")
                self._hist(conn, r["referente_id"], "estado_" + estado, det, rid)
                self._hist(conn, r["referido_id"], "estado_" + estado, det, rid)
            conn.commit()
        finally:
            conn.close()
        self.recalcular_recompensas()

    def get_historial_referidos(self, cliente_id=None, limite=300):
        conn = self.get_conn()
        q = """SELECT h.*, c.nombre, c.codigo FROM ref_historial h
               LEFT JOIN clientes c ON c.id=h.cliente_id"""
        p = []
        if cliente_id:
            q += " WHERE h.cliente_id=?"; p.append(cliente_id)
        q += " ORDER BY h.id DESC LIMIT ?"; p.append(limite)
        rows = [dict(r) for r in conn.execute(q, p).fetchall()]
        conn.close()
        return rows

    def get_stats_referidos(self):
        self.recalcular_recompensas()
        conn = self.get_conn()
        one = lambda q: conn.execute(q).fetchone()[0] or 0
        total = one("SELECT COUNT(*) FROM clientes WHERE activo=1")
        referidos = one("SELECT COUNT(*) FROM clientes WHERE referido_por_id IS NOT NULL AND activo=1")
        referentes = one("SELECT COUNT(DISTINCT referido_por_id) FROM clientes WHERE referido_por_id IS NOT NULL")
        con_compra = one("""SELECT COUNT(*) FROM clientes c WHERE c.referido_por_id IS NOT NULL
                            AND EXISTS (SELECT 1 FROM ventas v WHERE v.cliente_id=c.id)""")
        est = {e: one("SELECT COUNT(*) FROM recompensas WHERE estado='%s'" % e) for e in ESTADOS}
        ventas_ref = one("""SELECT COUNT(*) FROM ventas v JOIN clientes c ON c.id=v.cliente_id
                            WHERE c.referido_por_id IS NOT NULL""")
        monto_ref = one("""SELECT SUM(v.precio_venta) FROM ventas v JOIN clientes c ON c.id=v.cliente_id
                           WHERE c.referido_por_id IS NOT NULL AND v.estado_pago='pagada'""")
        ranking = [dict(r) for r in conn.execute("""SELECT b.id,b.codigo,b.nombre,COUNT(a.id) AS n
            FROM clientes b JOIN clientes a ON a.referido_por_id=b.id AND a.activo=1
            GROUP BY b.id ORDER BY n DESC, b.nombre_norm LIMIT 5""").fetchall()]
        conn.close()
        return {"total_clientes": total, "referidos": referidos, "referentes": referentes,
                "sin_referir": total - referidos, "con_compra": con_compra,
                "conversion": round(con_compra * 100.0 / referidos, 1) if referidos else 0.0,
                "pendientes": est["pendiente"], "elegibles": est["elegible"],
                "entregadas": est["entregada"], "canceladas": est["cancelada"],
                "ventas_referidos": ventas_ref, "monto_referidos": monto_ref,
                "ranking": ranking}

    def get_ficha_cliente(self, cid):
        self.recalcular_recompensas()
        cli = self.get_cliente(cid)
        if not cli:
            return None
        conn = self.get_conn()
        ventas = [dict(r) for r in conn.execute("""SELECT v.id,v.numero_factura,v.precio_venta,
            v.estado_pago,v.fecha_activacion,v.fecha_vencimiento,p.nombre AS plataforma
            FROM ventas v LEFT JOIN plataformas p ON p.id=v.plataforma_id
            WHERE v.cliente_id=? ORDER BY v.id DESC""", (cid,)).fetchall()]
        refs = [dict(r) for r in conn.execute(
            self._SEL_REF + " WHERE r.referente_id=? ORDER BY r.id DESC", (cid,)).fetchall()]
        propia = conn.execute(self._SEL_REF + " WHERE r.referido_id=?", (cid,)).fetchone()
        conn.close()
        return {"cliente": cli, "ventas": ventas, "referidos": refs,
                "recompensa_propia": dict(propia) if propia else None,
                "historial": self.get_historial_referidos(cid, 100)}