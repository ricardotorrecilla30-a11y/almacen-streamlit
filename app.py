print("[Uniformes] Inicio de app.py", flush=True)
import streamlit as st
import sqlite3
import hashlib
from datetime import datetime, date, timedelta
import calendar
from io import BytesIO
import base64
import shutil
import secrets
import hmac
import os
import re
from pathlib import Path

from types import SimpleNamespace
from PIL import Image
import numpy as np
import streamlit.components.v1 as components

def st_canvas(*, key, width=700, height=220, **kwargs):
    """Firma dibujada; alternativa de archivo si el componente no está disponible."""
    data_url = None
    if _signature_pad is not None:
        try:
            data_url = _signature_pad(
                width=int(width), height=int(height), key=key, default=None
            )
        except Exception:
            st.warning("No se pudo abrir el recuadro. Usa la opción de imagen de firma.")
    else:
        st.warning("Recuadro no disponible: " + (_signature_error or "componente ausente"))
    if not data_url:
        uploaded = st.file_uploader(
            "Firma alternativa (PNG/JPG)", type=["png", "jpg", "jpeg"],
            key=f"{key}_alternativa"
        )
        if uploaded is None:
            return SimpleNamespace(image_data=None)
        try:
            if uploaded.size > 3_000_000:
                st.error("El archivo supera los 3 MB.")
                return SimpleNamespace(image_data=None)
            im = Image.open(uploaded)
            im.load()
            im = im.convert("RGBA")
            im.thumbnail((int(width), int(height)))
            bg = Image.new("RGBA", (int(width), int(height)), "white")
            bg.alpha_composite(im, ((int(width)-im.width)//2, (int(height)-im.height)//2))
            arr = np.asarray(bg).copy()
            if not np.any(arr[:,:,:3] < 180):
                st.error("La firma está en blanco.")
                return SimpleNamespace(image_data=None)
            st.image(bg, caption="Vista previa de la firma", width=350)
            return SimpleNamespace(image_data=arr)
        except Exception:
            st.error("Archivo de firma no válido.")
            return SimpleNamespace(image_data=None)
    try:
        if not isinstance(data_url, str) or not data_url.startswith("data:image/png;base64,"):
            return SimpleNamespace(image_data=None)
        raw = base64.b64decode(data_url.partition(",")[2], validate=True)
        if len(raw) > 2_000_000:
            st.error("La firma supera el tamaño permitido.")
            return SimpleNamespace(image_data=None)
        img = Image.open(BytesIO(raw)).convert("RGBA")
        if img.size != (int(width), int(height)):
            st.error("Dimensiones de firma no válidas.")
            return SimpleNamespace(image_data=None)
        return SimpleNamespace(image_data=np.asarray(img).copy())
    except Exception:
        st.error("No fue posible procesar la firma.")
        return SimpleNamespace(image_data=None)

try:
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen.canvas import Canvas as pdf_canvas
    from reportlab.lib.utils import ImageReader
except ImportError:
    A4 = None
    pdf_canvas = None
    ImageReader = None

# ============================================================
# CONFIGURACIÓN GENERAL
# ============================================================

st.set_page_config(
    page_title="Optimización del proceso de dotación, control y trazabilidad de uniformes",
    page_icon="👕",
    layout="wide"
)
print("[Uniformes] Configuración de página lista", flush=True)

# La firma no debe impedir que toda la aplicación arranque si falta el frontend.
# La carpeta firma_component/index.html debe subirse completa a GitHub.
_SIGNATURE_FRONTEND = Path(__file__).resolve().parent / "firma_component"
_signature_pad = None
_signature_error = None
if (_SIGNATURE_FRONTEND / "index.html").is_file():
    try:
        _signature_pad = components.declare_component(
            "tng_signature_pad", path=str(_SIGNATURE_FRONTEND)
        )
    except Exception as exc:
        _signature_error = str(exc)
else:
    _signature_error = "No se encontró firma_component/index.html en GitHub."



st.markdown("""
<style>
:root {color-scheme:light;}
.stApp,[data-testid="stMain"]{background:#e8eef0!important;color:#17343d;}
[data-testid="stHeader"]{background:#e8eef0!important;}
.block-container{max-width:1500px;padding:4rem 2.5rem 3rem!important;}
[data-testid="stSidebar"]{background:#102f38!important;border-right:1px solid #25354e;}
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] *{color:#e4ebf5!important;}
[data-testid="stSidebar"] [data-testid="stButton"] button{background:#183f49;color:#e4ebf5;border:1px solid #315660;justify-content:flex-start;min-height:42px;border-radius:7px;}
[data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"]{background:#007e80;color:white;border-color:#007e80;}
[data-testid="stSidebar"] [data-testid="stButton"] button:hover{background:#304765;color:white;}
[data-testid="stSidebar"] [data-testid="stButton"] button p{color:inherit!important;}
[data-testid="stSidebar"] hr{border-color:#34435b;}
.nav-brand{font-size:1.04rem;font-weight:750;line-height:1.4;color:#fff;margin:0 0 1.1rem;}
.nav-label{font-size:.68rem;letter-spacing:.14em;text-transform:uppercase;color:#a9bad1;margin:.7rem 0 .25rem;}
h1,h2,h3,h4{color:#17343d!important;letter-spacing:-.025em;}
[data-testid="stWidgetLabel"] p{color:#334155;font-weight:650;}
[data-testid="stForm"],[data-testid="stVerticalBlockBorderWrapper"]{background:#fff;border-radius:12px;border-color:#c8d8dc;}
[data-testid="stForm"]{padding:24px;}
[data-testid="stMetric"]{background:white;border:1px solid #c8d8dc;border-radius:12px;padding:18px;}
[data-testid="stMetricValue"]{color:#17343d;font-weight:750;}
[data-testid="stButton"] button,[data-testid="stFormSubmitButton"] button,[data-testid="stDownloadButton"] button{border-radius:8px;font-weight:650;min-height:42px;}
[data-testid="stFormSubmitButton"] button,[data-testid="stMain"] button[kind="primary"]{background:#007e80!important;color:white!important;border-color:#007e80!important;}
[data-testid="stTabs"] button p{color:#334155;font-weight:650;}
[data-testid="stTabs"] button[aria-selected="true"] p{color:#007e80;}
[data-testid="stTable"] th{background:#17343d!important;color:white!important;font-weight:700;}
/* Contraste de tablas: respeta los colores individuales del semáforo. */
[data-testid="stTable"] table{color:#102F3B;background-color:#FFFFFF;}
[data-testid="stTable"] td{color:#102F3B;font-weight:600;}
[data-testid="stTable"] td p,[data-testid="stTable"] td span{color:inherit;}
[data-testid="stTable"] th p,[data-testid="stTable"] th span{color:inherit!important;}
[data-testid="stDataFrame"]{border:1px solid #c8d8dc;border-radius:9px;overflow:hidden;}
[data-testid="stExpander"]{background:white;border-radius:9px;}
.workspace-head{border-bottom:1px solid #d5deea;padding:0 0 16px;margin-bottom:12px;}
.workspace-head small{color:#64748b;font-size:.78rem;letter-spacing:.08em;text-transform:uppercase;}
.workspace-head h1{font-size:1.8rem;margin:.3rem 0;line-height:1.25;}
.workspace-head p{color:#64748b;margin:0;font-size:.9rem;}
.tng-hero,.tng-hero-new{background:#123b45;border-radius:14px;padding:30px;color:white;}
.tng-hero h1,.tng-hero-new h1{color:white!important;}.tng-hero p,.tng-hero-new p{color:#dbeafe;}
.tng-kicker,.tng-eyebrow{color:#8de0d5;font-size:.75rem;letter-spacing:.12em;}
.tng-section-head{font-weight:750;color:#17343d;margin:10px 0;}
.tng-kpi-pro{background:#fff;border:1px solid #c8d8dc;border-radius:12px;padding:20px;min-height:125px;}
.tng-kpi-pro-label{color:#64748b;font-size:.85rem;font-weight:650;}.tng-kpi-pro-value{color:#17343d;font-size:2rem;font-weight:800;}
@media(max-width:700px){.block-container{padding:3rem 1rem!important;}}

.block-container{max-width:1700px;padding:3.8rem 2rem 2rem!important;}
.workspace-head{background:#123b45;border-left:7px solid #16b5a5;padding:18px 24px;border-radius:3px;margin-bottom:16px;}
.workspace-head h1{color:white!important;font-size:1.65rem;}.workspace-head small,.workspace-head p{color:#b9e0df;}
.tng-kpi-pro{border-radius:3px;border-top:4px solid #008b87;min-height:100px;padding:14px 18px;}
.tng-section-head{border-left:4px solid #008b87;padding-left:10px;text-transform:uppercase;font-size:.82rem;letter-spacing:.07em;}
[data-testid="stMetric"]{border-radius:3px;border-left:4px solid #008b87;}
[data-testid="stForm"],[data-testid="stVerticalBlockBorderWrapper"],[data-testid="stDataFrame"]{border-radius:4px;}
[data-testid="stSidebar"] [data-testid="stButton"] button{border-radius:3px;}
[data-testid="stMain"] [data-testid="stButton"] button{border-radius:4px;}

/* Edición profesional: jerarquía visual, contraste y espacios consistentes. */
.stApp,[data-testid="stMain"],[data-testid="stHeader"]{background:#f4f6fa!important;color:#172b44;}
.block-container{max-width:1480px;padding:3.5rem 2.5rem 3rem!important;}
[data-testid="stSidebar"]{background:#13243b!important;border-right:0;}
[data-testid="stSidebar"] [data-testid="stButton"] button{background:transparent;border:1px solid #30445d;border-radius:9px;min-height:44px;padding:8px 14px;}
[data-testid="stSidebar"] [data-testid="stButton"] button[kind="primary"]{background:#087f83!important;border-color:#087f83;}
[data-testid="stSidebar"] [data-testid="stSelectbox"] [data-baseweb="select"] *{color:#172b44!important;}
.nav-brand{display:flex;align-items:center;gap:12px;font-size:1.04rem;margin-bottom:26px;}
.nav-brand small{display:block;font-size:.62rem;letter-spacing:.1em;color:#a6b9ce!important;}
.brand-mark{display:grid;place-items:center;width:38px;height:38px;border-radius:10px;background:#087f83;color:white!important;font-size:1.25rem;flex-shrink:0;}
.workspace-head{background:white;border:1px solid #dfe6ef;border-left:4px solid #087f83;border-radius:14px;padding:23px 28px;margin-bottom:18px;}
.workspace-head h1{color:#172b44!important;font-size:1.85rem;}
.workspace-head small,.workspace-head p{color:#52657b;}
h1,h2,h3,h4{color:#172b44!important;}
.tng-hero,.tng-hero-new{background:linear-gradient(120deg,#13243b,#174c5d);border-radius:18px;padding:36px;}
.tng-hero h1,.tng-hero-new h1{color:white!important;font-size:clamp(1.6rem,3vw,2.5rem);line-height:1.25;}
.tng-kpi-pro,[data-testid="stMetric"]{background:white;border:1px solid #dfe6ef;border-top:3px solid #087f83;border-radius:13px;padding:20px;min-height:115px;box-shadow:0 3px 12px #14243b08;}
.tng-kpi-pro-value,[data-testid="stMetricValue"]{color:#172b44;font-variant-numeric:tabular-nums;}
.tng-section-head{font-size:.88rem;letter-spacing:.055em;color:#172b44;margin:16px 0 8px;border-left:3px solid #087f83;}
[data-testid="stForm"],[data-testid="stVerticalBlockBorderWrapper"],[data-testid="stDataFrame"],[data-testid="stExpander"]{border-radius:12px;border-color:#dfe6ef;}
[data-testid="stMain"] [data-testid="stButton"] button,[data-testid="stFormSubmitButton"] button,[data-testid="stDownloadButton"] button{border-radius:9px;}
[data-testid="stFormSubmitButton"] button,[data-testid="stMain"] button[kind="primary"]{background:#087f83!important;color:white!important;border-color:#087f83!important;}
[data-testid="stWidgetLabel"] p{color:#33465e;font-weight:650;}
@media(max-width:700px){.block-container{padding:3rem 1rem!important;}.workspace-head,.tng-hero{padding:18px;}}

/* Contraste de botones: área principal, sin alterar la navegación lateral. */
[data-testid="stMain"] [data-testid="stButton"] button,
[data-testid="stMain"] [data-testid="stDownloadButton"] button,
[data-testid="stMain"] [data-testid="stFormSubmitButton"] button {
    background-color: #007E87 !important;
    color: #FFFFFF !important;
    border-color: #007E87 !important;
    font-weight: 700 !important;
    border-radius: 8px !important;
}
[data-testid="stMain"] [data-testid="stButton"] button p,
[data-testid="stMain"] [data-testid="stDownloadButton"] button p,
[data-testid="stMain"] [data-testid="stFormSubmitButton"] button p {
    color: #FFFFFF !important;
    font-weight: 700 !important;
}
[data-testid="stMain"] button:disabled {opacity: .55; cursor: not-allowed;}
</style>
""", unsafe_allow_html=True)

DB_NAME = os.environ.get("TNG_DB_PATH", str(Path(__file__).resolve().parent / "tng_uniformes.db"))


# ============================================================
# CONEXIÓN A BASE DE DATOS
# ============================================================

def conectar():
    con = sqlite3.connect(DB_NAME, timeout=30)
    con.execute("PRAGMA busy_timeout=30000")
    return con


def hash_password(password):
    return hashlib.sha256(password.encode("utf-8")).hexdigest()


# ============================================================
# CREAR BASE DE DATOS
# ============================================================

# Catálogos de clasificación de trabajadores (lista proporcionada).
AREAS_TRABAJADORES = [
    'Almacén',
    'Producción',
    'Operaciones',
    'Mantenimiento',
    'Mantenimiento Eléctrico',
    'Mantenimiento Mecánico',
    'Mantenimiento Automotriz',
    'Infraestructura',
    'Protección Ambiental',
    'Seguridad',
    'Control de Inspección y Pruebas',
    'Servicios a la Producción',
    'Servicios Eléctricos',
    'Servicios de Apoyo a Producción',
    'Relación y Atención al Cliente',
    'Elaboración',
    'Maquinado',
    'Recubrimiento y Pinturas',
]

DISCIPLINAS_TRABAJADORES = [
    'Pailería',
    'Soldadura',
    'Maniobras - Buzo',
    'Maniobrista S/P',
    'Andamios',
    'Tubería',
    'Mecánica',
    'Mecánica de Producción',
    'Electricidad',
    'Electricidad de Servicios',
    'Sandblast y Pintura',
    'Recubrimiento',
    'Albañilería',
    'Carpintería',
    'Limpieza',
]

PUESTOS_TRABAJADORES = [
    'Pailero',
    'Soldador',
    'Maniobrista',
    'Buzo',
    'Andamiero',
    'Tubero',
    'Mecánico',
    'Mecánico de Producción',
    'Mecánico de Mantenimiento',
    'Electricista',
    'Electricista de Mantenimiento',
    'Sandblastero / Pintor',
    'Albañil',
    'Carpintero',
    'Inspector de Control de Inspección y Pruebas',
    'Intendente de Mecánicos',
    'Jefe de Grupo de Andamios',
    'Jefe de Taller de Andamios',
    'Supervisor de Soldadura',
    'Supervisor de Recubrimiento',
    'Supervisor de Andamios',
    'Supervisor Mecánico',
    'Superintendente de Proyecto',
]

def opciones_catalogo(campo, *, registro_nuevo=False):
    """Incluye valores históricos sin modificar los registros existentes."""
    catalogos = {"puesto": PUESTOS_TRABAJADORES, "area": AREAS_TRABAJADORES,
                 "disciplina": DISCIPLINAS_TRABAJADORES}
    opciones = list(catalogos[campo])
    with conectar() as con:
        anteriores = con.execute(f"SELECT DISTINCT {campo} FROM empleados WHERE {campo} IS NOT NULL ORDER BY {campo}").fetchall()
        if campo == "puesto":
            anteriores += con.execute("SELECT DISTINCT puesto FROM dotaciones ORDER BY puesto").fetchall()
    for (valor,) in anteriores:
        if valor and valor.strip() and valor not in opciones:
            opciones.append(valor)
    if registro_nuevo and campo == "area":
        opciones = [v for v in opciones if v.strip().casefold() != "relaciones laborales"]
    return sorted(opciones, key=str.casefold)


def inicializar_bd():
    conexion = conectar()
    try:
        # Serializar las migraciones antes de consultar el esquema.
        conexion.execute("BEGIN IMMEDIATE")
        cursor = conexion.cursor()

        # Usuarios
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS usuarios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                usuario TEXT UNIQUE NOT NULL,
                password TEXT NOT NULL,
                rol TEXT NOT NULL,
                activo INTEGER DEFAULT 1
            )
        """)

        # Empleados
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS empleados (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                numero_empleado TEXT UNIQUE NOT NULL,
                nombre TEXT NOT NULL,
                puesto TEXT NOT NULL,
                area TEXT NOT NULL,
                talla_camisa TEXT,
                talla_pantalon TEXT,
                fecha_ingreso TEXT,
                activo INTEGER DEFAULT 1
            )
        """)

        # Prendas / inventario
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS prendas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nombre TEXT NOT NULL,
                tipo TEXT NOT NULL,
                talla TEXT NOT NULL,
                existencia INTEGER DEFAULT 0,
                minimo INTEGER DEFAULT 0,
                stock_seguridad INTEGER DEFAULT 0,
                proveedor TEXT,
                activo INTEGER DEFAULT 1,
                UNIQUE(nombre, talla)
            )
        """)

        # Matriz de dotación
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS dotaciones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                puesto TEXT NOT NULL,
                prenda_id INTEGER NOT NULL,
                cantidad INTEGER NOT NULL,
                frecuencia TEXT NOT NULL,
                observaciones TEXT,
                FOREIGN KEY(prenda_id) REFERENCES prendas(id)
            )
        """)

        # Entregas
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS entregas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                empleado_id INTEGER NOT NULL,
                prenda_id INTEGER NOT NULL,
                cantidad INTEGER NOT NULL,
                fecha TEXT NOT NULL,
                responsable TEXT NOT NULL,
                acuse INTEGER DEFAULT 1,
                observaciones TEXT,
                FOREIGN KEY(empleado_id) REFERENCES empleados(id),
                FOREIGN KEY(prenda_id) REFERENCES prendas(id)
            )
        """)

        # Compatibilidad con bases existentes: agregar campos de firma si faltan.
        columnas_entregas = [fila[1] for fila in cursor.execute(
            "PRAGMA table_info(entregas)"
        ).fetchall()]

        if "firma" not in columnas_entregas:
            cursor.execute("ALTER TABLE entregas ADD COLUMN firma TEXT")

        if "firma_fecha" not in columnas_entregas:
            cursor.execute("ALTER TABLE entregas ADD COLUMN firma_fecha TEXT")

        for campo in ("jefe_usuario", "jefe_fecha", "jefe_firma"):
            if campo not in columnas_entregas:
                cursor.execute(f"ALTER TABLE entregas ADD COLUMN {campo} TEXT")

        columnas_empleados = [fila[1] for fila in cursor.execute(
            "PRAGMA table_info(empleados)"
        ).fetchall()]
        if "disciplina" not in columnas_empleados:
            cursor.execute("ALTER TABLE empleados ADD COLUMN disciplina TEXT DEFAULT ''")
        if "tipo_trabajador" not in columnas_empleados:
            # Los registros anteriores quedan sin clasificar; no se supone su régimen laboral.
            cursor.execute("ALTER TABLE empleados ADD COLUMN tipo_trabajador TEXT NOT NULL DEFAULT 'Sin clasificar'")
        if "color_uniforme" not in columnas_empleados:
            cursor.execute("ALTER TABLE empleados ADD COLUMN color_uniforme TEXT DEFAULT 'Sin asignar'")


        columnas_dotaciones = [fila[1] for fila in cursor.execute(
            "PRAGMA table_info(dotaciones)"
        ).fetchall()]
        if "tipo_trabajador" not in columnas_dotaciones:
            # Las reglas anteriores siguen aplicando a todos hasta que se clasifiquen.
            cursor.execute("ALTER TABLE dotaciones ADD COLUMN tipo_trabajador TEXT NOT NULL DEFAULT 'Todos'")

        # Reposiciones
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS reposiciones (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                empleado_id INTEGER NOT NULL,
                prenda_id INTEGER NOT NULL,
                cantidad INTEGER NOT NULL,
                motivo TEXT NOT NULL,
                fecha_solicitud TEXT NOT NULL,
                fecha_entrega TEXT,
                autorizado_por TEXT,
                entregado_por TEXT,
                estado TEXT DEFAULT 'Pendiente',
                observaciones TEXT,
                FOREIGN KEY(empleado_id) REFERENCES empleados(id),
                FOREIGN KEY(prenda_id) REFERENCES prendas(id)
            )
        """)

        # Movimientos / auditoría
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS movimientos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                prenda_id INTEGER NOT NULL,
                tipo TEXT NOT NULL,
                cantidad INTEGER NOT NULL,
                fecha TEXT NOT NULL,
                usuario TEXT NOT NULL,
                descripcion TEXT,
                FOREIGN KEY(prenda_id) REFERENCES prendas(id)
            )
        """)

        # Bitácora de acciones del sistema
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS bitacora (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                fecha TEXT NOT NULL,
                usuario TEXT NOT NULL,
                rol TEXT,
                modulo TEXT NOT NULL,
                accion TEXT NOT NULL,
                detalle TEXT
            )
        """)

        # Solicitudes coordinadas: tabla nueva; no altera registros anteriores.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS solicitudes_almacen (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                empleado_id INTEGER NOT NULL,
                prenda_id INTEGER NOT NULL,
                cantidad INTEGER NOT NULL CHECK(cantidad > 0),
                motivo TEXT NOT NULL,
                observaciones TEXT,
                fecha_solicitud TEXT NOT NULL,
                solicitado_por TEXT NOT NULL,
                estado TEXT NOT NULL DEFAULT 'Pendiente',
                revisado_por TEXT,
                fecha_revision TEXT,
                respuesta TEXT,
                entregado_por TEXT,
                fecha_entrega TEXT,
                entrega_id INTEGER UNIQUE,
                FOREIGN KEY(empleado_id) REFERENCES empleados(id),
                FOREIGN KEY(prenda_id) REFERENCES prendas(id),
                FOREIGN KEY(entrega_id) REFERENCES entregas(id)
            )
        """)

        cursor.execute("""CREATE TABLE IF NOT EXISTS vales_grupo (
            id INTEGER PRIMARY KEY, empleado_id INTEGER NOT NULL, estado TEXT NOT NULL,
            motivo TEXT, jefe_usuario TEXT, jefe_fecha TEXT, jefe_firma TEXT, folio INTEGER UNIQUE)""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS vales_detalle (
            grupo_id INTEGER NOT NULL, prenda_id INTEGER NOT NULL, cantidad INTEGER NOT NULL CHECK(cantidad>0),
            entrega_id INTEGER UNIQUE, PRIMARY KEY(grupo_id,prenda_id))""")
        # Migraciones aditivas: las cuentas y solicitudes anteriores se conservan.
        columnas_usuario = [r[1] for r in cursor.execute("PRAGMA table_info(usuarios)").fetchall()]
        if "area" not in columnas_usuario:
            cursor.execute("ALTER TABLE usuarios ADD COLUMN area TEXT DEFAULT ''")
        columnas_sol = [r[1] for r in cursor.execute("PRAGMA table_info(solicitudes_almacen)").fetchall()]
        if "area_solicitante" not in columnas_sol:
            cursor.execute("ALTER TABLE solicitudes_almacen ADD COLUMN area_solicitante TEXT DEFAULT ''")
        if "autorizado_por" not in columnas_sol:
            cursor.execute("ALTER TABLE solicitudes_almacen ADD COLUMN autorizado_por TEXT")
        if "fecha_autorizacion" not in columnas_sol:
            cursor.execute("ALTER TABLE solicitudes_almacen ADD COLUMN fecha_autorizacion TEXT")

        # Nuevas funciones: migraciones aditivas, sin borrar información anterior.
        columnas_sol = {r[1] for r in cursor.execute("PRAGMA table_info(solicitudes_almacen)")}
        if "cantidad_entregada" not in columnas_sol:
            cursor.execute("ALTER TABLE solicitudes_almacen ADD COLUMN cantidad_entregada INTEGER NOT NULL DEFAULT 0")
        cursor.execute("""CREATE TABLE IF NOT EXISTS solicitudes_entregas_parciales (
            id INTEGER PRIMARY KEY AUTOINCREMENT, solicitud_id INTEGER NOT NULL,
            entrega_id INTEGER NOT NULL UNIQUE, cantidad INTEGER NOT NULL CHECK(cantidad > 0),
            fecha TEXT NOT NULL, usuario TEXT NOT NULL,
            FOREIGN KEY(solicitud_id) REFERENCES solicitudes_almacen(id),
            FOREIGN KEY(entrega_id) REFERENCES entregas(id))""")
        # Reconciliar entregas anteriores asociadas a solicitudes; no duplicarlas.
        cursor.execute("""UPDATE solicitudes_almacen SET cantidad_entregada = cantidad
            WHERE estado='Entregada' AND entrega_id IS NOT NULL AND cantidad_entregada=0""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS devoluciones (
            id INTEGER PRIMARY KEY AUTOINCREMENT, empleado_id INTEGER NOT NULL,
            prenda_id INTEGER NOT NULL, cantidad INTEGER NOT NULL CHECK(cantidad > 0),
            fecha TEXT NOT NULL, motivo TEXT NOT NULL, condicion TEXT NOT NULL,
            reintegrada INTEGER NOT NULL DEFAULT 0, usuario TEXT NOT NULL, observaciones TEXT,
            FOREIGN KEY(empleado_id) REFERENCES empleados(id), FOREIGN KEY(prenda_id) REFERENCES prendas(id))""")

        # Ampliaciones aditivas: no se eliminan registros históricos.
        cursor.execute("""CREATE TABLE IF NOT EXISTS cambios_talla (
            id INTEGER PRIMARY KEY AUTOINCREMENT, empleado_id INTEGER NOT NULL,
            campo TEXT NOT NULL, anterior TEXT, nueva TEXT NOT NULL,
            motivo TEXT NOT NULL, fecha TEXT NOT NULL, usuario TEXT NOT NULL,
            FOREIGN KEY(empleado_id) REFERENCES empleados(id))""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS bajas_trabajadores (
            id INTEGER PRIMARY KEY AUTOINCREMENT, empleado_id INTEGER NOT NULL,
            fecha TEXT NOT NULL, motivo TEXT NOT NULL, usuario TEXT NOT NULL,
            FOREIGN KEY(empleado_id) REFERENCES empleados(id))""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS catalogo_motivos_reposicion (
            id INTEGER PRIMARY KEY AUTOINCREMENT, motivo TEXT NOT NULL UNIQUE,
            activo INTEGER NOT NULL DEFAULT 1)""")
        for motivo in ('Desgaste','Daño','Cambio de talla','Cambio de puesto','Pérdida','Otro'):
            cursor.execute('INSERT OR IGNORE INTO catalogo_motivos_reposicion(motivo) VALUES (?)',(motivo,))

        # Migraciones adicionales: recuperación, firmas de autorización y concurrencia.
        cursor.execute("""CREATE TABLE IF NOT EXISTS autorizaciones_firmadas (
            id INTEGER PRIMARY KEY AUTOINCREMENT, solicitud_id INTEGER NOT NULL UNIQUE,
            usuario TEXT NOT NULL, fecha TEXT NOT NULL, firma TEXT NOT NULL,
            comentario TEXT, FOREIGN KEY(solicitud_id) REFERENCES solicitudes_almacen(id))""")
        cursor.execute("""CREATE TABLE IF NOT EXISTS restablecimientos_clave (
            id INTEGER PRIMARY KEY AUTOINCREMENT, usuario TEXT NOT NULL, fecha TEXT NOT NULL,
            autorizado_por TEXT NOT NULL, debe_cambiar INTEGER NOT NULL DEFAULT 1)""")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_movimientos_prenda_fecha ON movimientos(prenda_id,fecha)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_solicitudes_estado ON solicitudes_almacen(estado)")

        # Usuarios iniciales para demostración
        usuarios_iniciales = [
            ("admin", "admin123", "Administrador"),
            ("almacen", "almacen123", "Almacén")
        ]

        for usuario, password, rol in usuarios_iniciales:
            cursor.execute("""
                INSERT OR IGNORE INTO usuarios
                (usuario, password, rol)
                VALUES (?, ?, ?)
            """, (usuario, hash_password(password), rol))

        # Migración de roles de instalaciones anteriores, sin borrar registros históricos.
        cursor.execute("UPDATE usuarios SET rol = 'Administrador' WHERE rol = 'Relaciones Laborales'")
        cursor.execute("UPDATE usuarios SET activo = 0 WHERE rol IN ('RRHH', 'Recursos Humanos', 'Solicitante de área')")
        conexion.commit()
    except Exception:
        conexion.rollback()
        raise
    finally:
        conexion.close()


# ============================================================
# UTILIDADES
# ============================================================

def ahora():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")



# Existencias de referencia extraídas de STOCK DE UNIFORMES.xlsx.
STOCK_EXCEL = [('CAMISOLA AZUL', '28', 25), ('CAMISOLA AZUL', '30', 36), ('CAMISOLA AZUL', '32', 32), ('CAMISOLA AZUL', '34', 35), ('CAMISOLA AZUL', '36', 20), ('CAMISOLA AZUL', '38', 36), ('CAMISOLA AZUL', '40', 37), ('CAMISOLA AZUL', '42', 40), ('CAMISOLA AZUL', '44', 29), ('CAMISOLA AZUL', '46', 21), ('CAMISOLA AZUL', '48', 25), ('CAMISOLA AZUL', '50', 25), ('CAMISOLA AZUL', '52', 0), ('PANTALON AZUL', '28', 38), ('PANTALON AZUL', '30', 25), ('PANTALON AZUL', '32', 40), ('PANTALON AZUL', '34', 23), ('PANTALON AZUL', '36', 47), ('PANTALON AZUL', '38', 45), ('PANTALON AZUL', '40', 49), ('PANTALON AZUL', '42', 52), ('PANTALON AZUL', '44', 26), ('PANTALON AZUL', '46', 10), ('PANTALON AZUL', '48', 7), ('PANTALON AZUL', '50', 0), ('PANTALON AZUL', '52', 0), ('CAMISOLA BEIGE', '28', 29), ('CAMISOLA BEIGE', '30', 97), ('CAMISOLA BEIGE', '32', 109), ('CAMISOLA BEIGE', '34', 137), ('CAMISOLA BEIGE', '36', 183), ('CAMISOLA BEIGE', '38', 300), ('CAMISOLA BEIGE', '40', 384), ('CAMISOLA BEIGE', '42', 282), ('CAMISOLA BEIGE', '44', 165), ('CAMISOLA BEIGE', '46', 23), ('CAMISOLA BEIGE', '48', 47), ('CAMISOLA BEIGE', '50', 22), ('CAMISOLA BEIGE', '52', 25), ('PANTALON BEIGE', '28', 28), ('PANTALON BEIGE', '30', 53), ('PANTALON BEIGE', '32', 378), ('PANTALON BEIGE', '34', 411), ('PANTALON BEIGE', '36', 330), ('PANTALON BEIGE', '38', 195), ('PANTALON BEIGE', '40', 133), ('PANTALON BEIGE', '42', 81), ('PANTALON BEIGE', '44', 70), ('PANTALON BEIGE', '46', 45), ('PANTALON BEIGE', '48', 71), ('PANTALON BEIGE', '50', 4), ('PANTALON BEIGE', '52', 4), ('Overall', '28', 7), ('Overall', '30', 7), ('Overall', '32', 8), ('Overall', '34', 15), ('Overall', '36', 16), ('Overall', '38', 12), ('Overall', '40', 20), ('Overall', '42', 10), ('Overall', '44', 5), ('Overall', '46', 5), ('Overall', '48', 5), ('Overall', '50', 5), ('Botas MR', '22', 10), ('Botas MR', '23', 12), ('Botas MR', '24', 14), ('Botas MR', '25', 35), ('Botas MR', '26', 36), ('Botas MR', '27', 10), ('Botas MR', '28', 12), ('Botas MR', '29', 29), ('Botas MR', '30', 0), ('Botas MR', '31', 11), ('Botas DURAMAX', '22', 0), ('Botas DURAMAX', '23', 6), ('Botas DURAMAX', '24', 4), ('Botas DURAMAX', '25', 13), ('Botas DURAMAX', '26', 6), ('Botas DURAMAX', '27', 0), ('Botas DURAMAX', '28', 0), ('Botas DURAMAX', '29', 11), ('Botas DURAMAX', '30', 1), ('Botas DURAMAX', '31', 7), ('Botas PETROLERAS', '22', 0), ('Botas PETROLERAS', '23', 1), ('Botas PETROLERAS', '24', 0), ('Botas PETROLERAS', '25', 5), ('Botas PETROLERAS', '26', 2), ('Botas PETROLERAS', '27', 0), ('Botas PETROLERAS', '28', 6), ('Botas PETROLERAS', '29', 8), ('Botas PETROLERAS', '30', 1), ('Botas PETROLERAS', '31', 0)]
STOCK_EXCEL_ID = '129618a0520d3268ff4a1164ab6d038c90263ccd8c47140b9100d4e66a2ab50f'

def clave_stock(nombre):
    import unicodedata
    return ''.join(c for c in unicodedata.normalize('NFKD', nombre.upper().strip()) if not unicodedata.combining(c))

def plan_stock(con):
    existentes = con.execute("SELECT id,nombre,talla,existencia,activo FROM prendas").fetchall()
    plan = []
    for nombre,talla,cantidad in STOCK_EXCEL:
        aliases = {clave_stock(nombre)}
        if nombre == 'Overall':
            aliases.update(('OVEROL','OVEROL ROJO'))
        if nombre == 'Botas PETROLERAS':
            aliases.update(('BOTAS PETROLERA','PETROLERA','PETROLERAS'))
        if nombre == 'Botas MR': aliases.add('MR')
        if nombre == 'Botas DURAMAX': aliases.add('DURAMAX')
        matches = [r for r in existentes if clave_stock(r[1]) in aliases and str(r[2]).strip()==talla]
        if len(matches)>1:
            raise ValueError(f'Referencias duplicadas: {nombre}, talla {talla}. Revisar antes de importar.')
        if matches and not matches[0][4]:
            raise ValueError(f'Referencia inactiva: {matches[0][1]}, talla {talla}. Revisar antes de importar.')
        r = matches[0] if matches else None
        plan.append((r[0] if r else None,r[1] if r else nombre,talla,int(r[3] or 0) if r else 0,cantidad))
    return plan

def aplicar_stock_excel(usuario, plan_esperado):
    con = conectar()
    try:
        con.execute('BEGIN IMMEDIATE')
        con.execute('CREATE TABLE IF NOT EXISTS cargas_stock_excel (huella TEXT PRIMARY KEY, fecha TEXT NOT NULL, usuario TEXT NOT NULL)')
        if con.execute('SELECT 1 FROM cargas_stock_excel WHERE huella=?',(STOCK_EXCEL_ID,)).fetchone():
            raise ValueError('Este stock ya fue aplicado. No se puede repetir la carga.')
        plan = plan_stock(con)
        if plan != plan_esperado:
            raise ValueError('El inventario cambió. Actualiza la vista y vuelve a revisar antes de confirmar.')
        for pid,nombre,talla,anterior,nuevo in plan:
            if pid is None:
                pid = con.execute("INSERT INTO prendas(nombre,tipo,talla,existencia,minimo,activo) VALUES (?,'Uniforme',?,?,0,1)",(nombre,talla,nuevo)).lastrowid
            else:
                con.execute('UPDATE prendas SET existencia=? WHERE id=?',(nuevo,pid))
            diferencia = nuevo-anterior
            if diferencia:
                con.execute('INSERT INTO movimientos(prenda_id,tipo,cantidad,fecha,usuario,descripcion) VALUES (?,?,?,?,?,?)',(pid,'ENTRADA' if diferencia>0 else 'SALIDA',abs(diferencia),ahora(),usuario,f'Ajuste STOCK DE UNIFORMES.xlsx: {anterior} -> {nuevo}'))
        con.execute('INSERT INTO cargas_stock_excel VALUES (?,?,?)',(STOCK_EXCEL_ID,ahora(),usuario))
        con.execute('INSERT INTO bitacora(fecha,usuario,rol,modulo,accion,detalle) VALUES (?,?,?,?,?,?)',(ahora(),usuario,'Administrador','Inventario','Conciliación de stock Excel',f'{len(plan)} referencias; saldo de referencias importadas: {sum(r[4] for r in plan)}'))
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

def registrar_movimiento(prenda_id, tipo, cantidad, usuario, descripcion):
    conexion = conectar()
    cursor = conexion.cursor()

    cursor.execute("""
        INSERT INTO movimientos
        (prenda_id, tipo, cantidad, fecha, usuario, descripcion)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        prenda_id,
        tipo,
        cantidad,
        ahora(),
        usuario,
        descripcion
    ))

    conexion.commit()
    conexion.close()


def firma_a_base64(image_data):
    """Convierte el dibujo de la firma a PNG Base64."""
    if image_data is None:
        return None

    try:
        from PIL import Image
        imagen = Image.fromarray(image_data.astype("uint8"), mode="RGBA")
        import numpy as np
        if not np.any(np.asarray(imagen)[:, :, :3] < 180):
            return None
        bbox = Image.fromarray(255 - np.asarray(imagen.convert("RGB")).min(axis=2)).getbbox()
        if bbox:
            imagen = imagen.crop(bbox)
        buffer = BytesIO()
        imagen.save(buffer, format="PNG")
        return base64.b64encode(buffer.getvalue()).decode("utf-8")
    except Exception:
        return None


def generar_pdf_acuse(datos):
    if pdf_canvas is None:
        return None
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image as PDFImage, KeepTogether
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib import colors
    from xml.sax.saxutils import escape
    from reportlab.lib.enums import TA_CENTER
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, leftMargin=35, rightMargin=35, topMargin=35, bottomMargin=35)
    normal = ParagraphStyle('vale', fontName='Helvetica', fontSize=10, leading=13, alignment=TA_CENTER)
    bold = ParagraphStyle('vale_b', parent=normal, fontName='Helvetica-Bold', fontSize=11, leading=14)
    large = ParagraphStyle('vale_l', parent=bold, fontSize=16, leading=20)
    def txt(v, style=normal):
        return Paragraph(escape(str(v or '—')), style)
    def img(value, w, h):
        if not value: return txt('Sin firma registrada')
        try:
            im = PDFImage(BytesIO(base64.b64decode(value)))
            ratio = min(w/im.imageWidth, h/im.imageHeight)
            im.drawWidth, im.drawHeight = im.imageWidth*ratio, im.imageHeight*ratio
            return im
        except Exception: return txt('Imagen no disponible')
    def table(rows, widths, grid=True):
        t = Table(rows, colWidths=widths, hAlign='CENTER')
        rules = [('VALIGN',(0,0),(-1,-1),'MIDDLE'),('ALIGN',(0,0),(-1,-1),'CENTER'),('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7)]
        if grid: rules.append(('GRID',(0,0),(-1,-1),0.7,colors.black))
        t.setStyle(TableStyle(rules)); return t
    w=doc.width
    story=[table([[txt('Optimización del proceso de dotación, control y trazabilidad de uniformes',bold)],[txt('HOJA DE EQUIPO DE SEGURIDAD',bold)]],[w]),
           table([[txt(datos.get('nombre'),large)],[txt(datos.get('matricula'),large)],[txt(str(datos.get('puesto',''))+' | '+str(datos.get('area','')))], [txt(f"Folio: ENT-{datos['folio']:06d}")]], [w]), Spacer(1,30)]
    import unicodedata
    def norm(v): return ''.join(c for c in unicodedata.normalize('NFD',str(v).upper()) if not unicodedata.combining(c))
    grupos={k:[] for k in ['ZAPATOS','PANTALÓN','CAMISOLA','OVEROL','LENTES SEG.','CASCO','OTROS']}
    for p,t,c in datos.get('detalle') or [(datos['prenda'],datos['talla'],datos['cantidad'])]:
        n=norm(p)
        k=next((k for k,keys in [('ZAPATOS',('BOTA','ZAPATO')),('PANTALÓN',('PANTALON',)),('CAMISOLA',('CAMISOLA',)),('OVEROL',('OVEROL','OVERALL')),('LENTES SEG.',('LENTE',)),('CASCO',('CASCO',))] if any(x in n for x in keys)), 'OTROS')
        grupos[k].append((str(t),str(p)))
    keys=list(grupos)[:6]
    rows=[[txt(k,bold) for k in keys]]
    for i in range(max(1,max(len(grupos[k]) for k in keys))):
        rows.append([txt(grupos[k][i][0],bold) if i<len(grupos[k]) else txt('—') for k in keys])
        rows.append([txt(grupos[k][i][1]) if i<len(grupos[k]) else txt('—') for k in keys])
    story.append(table(rows,[w/6]*6))
    for t,p in grupos['OTROS']: story.append(table([[txt(p),txt(t)]],[w*.75,w*.25]))
    story.extend([Spacer(1,24), KeepTogether([table([[txt('FIRMA DEL TRABAJADOR',bold),img(datos.get('firma'),260,75)]],[160,w-160],False),txt('¡¡ LA SEGURIDAD ES PRIMERO !!',bold),Spacer(1,20),table([[img(datos.get('jefe_firma'),190,65),txt(datos.get('fecha'))],[txt('AUTORIZACIÓN RELACIONES LABORALES',bold),txt(datos.get('jefe_usuario'))],[txt(datos.get('jefe_fecha')),txt(datos.get('responsable'))]],[w/2,w/2],False)]),Spacer(1,16),txt('Uso exclusivo por el departamento de Relaciones Laborales:',bold),Spacer(1,8),table([[txt('Motivo / observaciones',bold)],[txt(datos.get('motivo') or datos.get('observaciones'))]],[w])])
    doc.build(story)
    return buffer.getvalue()


def mostrar_acuse(datos):
    """Muestra el acuse recién generado y el botón para PDF."""
    datos = dict(datos)
    with conectar() as con:
        jefe = con.execute("SELECT jefe_usuario,jefe_fecha,jefe_firma FROM entregas WHERE id=?", (datos["folio"],)).fetchone()
    with conectar() as con:
        grupo = con.execute("SELECT grupo_id FROM vales_detalle WHERE entrega_id=?", (datos["folio"],)).fetchone()
        if grupo:
            datos["folio"] = con.execute("SELECT folio FROM vales_grupo WHERE id=?", grupo).fetchone()[0]
            datos["detalle"] = con.execute("SELECT p.nombre,p.talla,d.cantidad FROM vales_detalle d JOIN prendas p ON p.id=d.prenda_id WHERE d.grupo_id=? ORDER BY p.nombre,p.talla", grupo).fetchall()
    if jefe:
        datos.update(zip(("jefe_usuario","jefe_fecha","jefe_firma"), jefe))
    st.subheader("🧾 Acuse de entrega")
    st.success("✅ La entrega fue registrada y la firma quedó guardada.")
    st.info("♻️ ACUSE DIGITAL: no es necesario imprimir. Puedes conservarlo como registro digital y descargar el PDF solo si necesitas enviarlo o archivarlo.")

    pdf_bytes = generar_pdf_acuse(datos)
    if pdf_bytes:
        st.markdown("### Hoja de equipo de seguridad")
        st.write("**Trabajador:**", datos.get("nombre", "—"))
        st.write("**Matrícula:**", datos.get("matricula", "—"))
        st.write("**Puesto / área:**", datos.get("puesto", "—"), datos.get("area", "—"))
        import pandas as pd
        detalle = datos.get("detalle") or [(datos.get("prenda"), datos.get("talla"), datos.get("cantidad"))]
        st.table(pd.DataFrame([(p,t) for p,t,c in detalle], columns=["Prenda", "Talla"]))
        for col, campo, titulo in zip(st.columns(2), ["firma", "jefe_firma"], ["Firma del trabajador", "Autorización Relaciones Laborales"]):
            with col:
                st.markdown("**" + titulo + "**")
                try:
                    if datos.get(campo):
                        st.image(Image.open(BytesIO(base64.b64decode(datos[campo]))), width=220)
                    else:
                        st.caption("Sin firma registrada")
                except Exception:
                    st.caption("Imagen no disponible")
        st.caption("Motivo: " + str(datos.get("motivo") or datos.get("observaciones") or "—"))
        st.caption("Vista previa en pantalla. El PDF conserva el formato institucional original.")
        st.download_button(
            "📄 Descargar PDF (solo si se necesita)",
            data=pdf_bytes,
            file_name=f"acuse_ENT-{datos['folio']:06d}.pdf",
            mime="application/pdf",
            use_container_width=True
        )
    else:
        st.warning("Instala ReportLab para generar el PDF: python -m pip install reportlab")


def registrar_bitacora(modulo, accion, detalle=""):
    """Registra una acción importante sin interrumpir la operación si falla."""
    try:
        conexion = conectar()
        cursor = conexion.cursor()
        cursor.execute("""
            INSERT INTO bitacora (fecha, usuario, rol, modulo, accion, detalle)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            ahora(),
            st.session_state.get("usuario") or "sistema",
            st.session_state.get("rol") or "",
            modulo,
            accion,
            detalle
        ))
        conexion.commit()
        conexion.close()
    except Exception:
        pass


def cerrar_sesion():
    st.session_state.logged_in = False
    st.session_state.usuario = None
    st.session_state.rol = None
    st.session_state.area = None
    st.rerun()


# ============================================================
# INICIALIZAR
# ============================================================

_estado_arranque = st.empty()
_estado_arranque.info("Iniciando el sistema de uniformes…")
print("[Uniformes] Abriendo base de datos", flush=True)
try:
    inicializar_bd()
except Exception:
    import logging
    logging.exception("[Uniformes] Error al inicializar SQLite")
    _estado_arranque.error("No se pudo abrir o preparar la base de datos. Consulta los registros de Streamlit; no elimines la base de datos.")
    st.stop()
else:
    _estado_arranque.empty()
    print("[Uniformes] Base de datos preparada", flush=True)


def respaldo_automatico():
    """Una copia diaria consistente de SQLite; no sobreescribe respaldos anteriores."""
    destino = Path(DB_NAME).resolve().parent / 'respaldos_tng'
    destino.mkdir(exist_ok=True)
    ruta = destino / ('tng_uniformes_' + date.today().isoformat() + '.db')
    if not ruta.exists():
        origen = conectar()
        try:
            with sqlite3.connect(str(ruta)) as copia:
                origen.backup(copia)
        finally:
            origen.close()
    return ruta




def csv_historial(df):
    return df.to_csv(index=False, encoding=None).encode("utf-8-sig")


def semaforo(existencia, minimo):
    if existencia <= 0:
        return "🔴 Agotado"
    if existencia <= minimo:
        return "🟡 Bajo mínimo"
    return "🟢 Disponible"


def sumar_meses(fecha, meses):
    mes = fecha.month - 1 + meses
    anio = fecha.year + mes // 12
    mes = mes % 12 + 1
    return fecha.replace(year=anio, month=mes, day=min(fecha.day, calendar.monthrange(anio, mes)[1]))


def calcular_proximas_dotaciones(con):
    filas = con.execute("""SELECT e.id,e.numero_empleado,e.nombre,e.puesto,e.tipo_trabajador,
        d.prenda_id,p.nombre,p.talla,d.cantidad,d.frecuencia,e.fecha_ingreso
        FROM empleados e JOIN dotaciones d ON LOWER(TRIM(e.puesto))=LOWER(TRIM(d.puesto))
        JOIN prendas p ON p.id=d.prenda_id
        WHERE e.activo=1 AND p.activo=1 AND (d.tipo_trabajador='Todos' OR d.tipo_trabajador=e.tipo_trabajador)
        ORDER BY e.nombre,p.nombre""").fetchall()
    resultado=[]
    for emp,mat,nombre,puesto,tipo,pid,prenda,talla,cant,frec,ingreso in filas:
        ultima=con.execute("SELECT MAX(substr(fecha,1,10)) FROM entregas WHERE empleado_id=? AND prenda_id=?",(emp,pid)).fetchone()[0]
        referencia=ultima or ingreso
        try: fecha=date.fromisoformat(str(referencia)[:10])
        except (ValueError,TypeError): fecha=None
        if frec == 'Anual': proxima=sumar_meses(fecha,12) if fecha else None
        elif frec == 'Semestral': proxima=sumar_meses(fecha,6) if fecha else None
        elif frec == 'Al ingreso': proxima=(fecha if not ultima else None)
        else: proxima=None
        resultado.append({'Matrícula':mat,'Empleado':nombre,'Puesto':puesto,'Tipo':tipo,
            'Prenda':prenda,'Talla':talla,'Cantidad':cant,'Frecuencia':frec,
            'Última entrega':ultima or 'Sin entrega','Próxima fecha':proxima.isoformat() if proxima else 'Por definir',
            'Estado':('Vencida / pendiente' if proxima and proxima <= date.today() else 'Programada' if proxima else 'Revisión manual')})
    return resultado


def generar_csv_reportes(hojas):
    from zipfile import ZipFile, ZIP_DEFLATED
    salida = BytesIO()
    with ZipFile(salida, "w", compression=ZIP_DEFLATED) as archivo:
        for titulo, df in hojas.items():
            archivo.writestr(f"{titulo.lower()}.csv", df.to_csv(index=False).encode("utf-8-sig"))
    return salida.getvalue()


def generar_pdf_reporte(hojas, inicio, fin):
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, LongTable, TableStyle, PageBreak
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import landscape, A4
    from xml.sax.saxutils import escape
    salida=BytesIO(); doc=SimpleDocTemplate(salida,pagesize=landscape(A4),leftMargin=24,rightMargin=24)
    estilos=getSampleStyleSheet(); contenido=[Paragraph('Optimización del proceso de dotación, control y trazabilidad de uniformes',estilos['Title']),
        Paragraph(f'Periodo: {escape(str(inicio))} a {escape(str(fin))}',estilos['Normal']),Spacer(1,12)]
    for titulo,df in hojas.items():
        contenido.append(Paragraph(escape(titulo),estilos['Heading2']))
        contenido.append(Paragraph(f'Registros: {len(df)}',estilos['Normal']))
        if not df.empty:
            # Resumen legible: tablas extensas se consultan completas en CSV.
            columnas=list(df.columns)[:7]
            tabla=[[Paragraph(escape(str(c)),estilos['BodyText']) for c in columnas]]
            for fila in df[columnas].head(35).itertuples(index=False,name=None):
                tabla.append([Paragraph(escape(str(v if v is not None else ''))[:100],estilos['BodyText']) for v in fila])
            ancho=(landscape(A4)[0]-48)/len(columnas)
            t=LongTable(tabla,colWidths=[ancho]*len(columnas),repeatRows=1)
            t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#26415C')),
                ('TEXTCOLOR',(0,0),(-1,0),colors.white),('GRID',(0,0),(-1,-1),0.3,colors.grey),
                ('VALIGN',(0,0),(-1,-1),'TOP'),('FONTSIZE',(0,0),(-1,-1),7)]))
            contenido.append(t)
            if len(df)>35: contenido.append(Paragraph('Vista previa de 35 filas; los CSV contienen el detalle completo.',estilos['Italic']))
        contenido.append(Spacer(1,16))
    doc.build(contenido); return salida.getvalue()


# ============================================================
# LOGIN
# ============================================================

if "logged_in" not in st.session_state:
    st.session_state.logged_in = False

if "usuario" not in st.session_state:
    st.session_state.usuario = None

if "rol" not in st.session_state:
    st.session_state.rol = None

if "area" not in st.session_state:
    st.session_state.area = None

if "ultimo_acuse" not in st.session_state:
    st.session_state.ultimo_acuse = None


if not st.session_state.logged_in:
    print("[Uniformes] Mostrando inicio de sesión", flush=True)

    st.markdown("""
    <section class="tng-hero">
      <div class="tng-kicker">GESTIÓN OPERATIVA</div>
      <h1>Optimización del proceso de dotación, control y trazabilidad de uniformes</h1>
      <p>Plataforma de gestión para dotaciones, inventario y seguimiento de entregas.</p>
    </section>
    """, unsafe_allow_html=True)
    col1, col2, col3 = st.columns([1, 2, 1])

    with col2, st.container(border=True):

        st.subheader("Acceso al sistema")

        usuario = st.text_input("Usuario")
        password = st.text_input(
            "Contraseña",
            type="password"
        )

        ingresar = st.button(
            "🔐 Iniciar sesión",
            use_container_width=True
        )

        if ingresar:

            conexion = conectar()
            cursor = conexion.cursor()

            cursor.execute("""
                SELECT usuario, rol, COALESCE(area, '')
                FROM usuarios
                WHERE usuario = ?
                AND password = ?
                AND activo = 1
            """, (
                usuario.strip(),
                hash_password(password)
            ))

            resultado = cursor.fetchone()
            conexion.close()

            if resultado:

                st.session_state.logged_in = True
                st.session_state.usuario = resultado[0]
                st.session_state.rol = resultado[1]
                st.session_state.area = resultado[2]
                registrar_bitacora("Acceso", "Inicio de sesión", "Inicio de sesión correcto")

                st.rerun()

            else:

                st.error(
                    "❌ Usuario o contraseña incorrectos."
                )

    with st.expander("¿Olvidaste tu contraseña?"):
        st.info("Solicita a Administrador un restablecimiento de contraseña. Por seguridad, no se muestra si existe un usuario.")

    st.caption("Solicita tus credenciales al responsable del sistema. Cambia las claves iniciales antes de publicar la aplicación.")

    st.stop()


try:
    respaldo_automatico()
except (OSError, sqlite3.Error) as error:
    st.warning(f"No fue posible crear el respaldo diario: {error}")

# Obligar a cambiar contraseñas temporales antes de acceder a los módulos.
with conectar() as _con:
    _debe_cambiar=_con.execute("""SELECT COUNT(*) FROM restablecimientos_clave
        WHERE usuario=? AND debe_cambiar=1""",(st.session_state.usuario,)).fetchone()[0]
if _debe_cambiar:
    st.title("🔐 Cambia tu contraseña temporal")
    with st.form("cambio_obligatorio"):
        nueva=st.text_input("Nueva contraseña (mínimo 12 caracteres)",type="password")
        repetida=st.text_input("Confirmar nueva contraseña",type="password")
        guardar=st.form_submit_button("Guardar y continuar")
    if guardar:
        if len(nueva)<12 or nueva!=repetida:
            st.error("Usa al menos 12 caracteres y confirma correctamente.")
        else:
            with conectar() as _con:
                _con.execute("UPDATE usuarios SET password=? WHERE usuario=?",(hash_password(nueva),st.session_state.usuario))
                _con.execute("UPDATE restablecimientos_clave SET debe_cambiar=0 WHERE usuario=?",(st.session_state.usuario,))
            registrar_bitacora("Usuarios","Cambio obligatorio de clave","Contraseña temporal reemplazada")
            st.rerun()
    st.stop()

# ============================================================
# BARRA LATERAL
# ============================================================

# Menú según rol
with conectar() as con:
    cuenta_actual = con.execute("SELECT rol FROM usuarios WHERE usuario=? AND activo=1", (st.session_state.usuario,)).fetchone()
if not cuenta_actual:
    cerrar_sesion()
    st.stop()
st.session_state.rol = cuenta_actual[0]
rol = cuenta_actual[0]

opciones = []

if rol in ["Administrador"]:
    opciones.append("🔐 Gestión de contraseñas")
    opciones.append("👥 Empleados")
    opciones.extend(["🗂️ Expediente y bajas", "📏 Cambios de talla", "⚙️ Motivos de reposición", "💾 Respaldos"])

if rol in ["Administrador", "Almacén"]:
    opciones.append("📨 Solicitudes a Almacén")

if rol in ["Administrador", "Almacén"]:
    opciones.append("👕 Inventario")

if rol in ["Administrador", "Almacén"]:
    opciones.append("🏭 Almacén")

if rol in ["Administrador", "Almacén"]:
    opciones.append("📦 Entregas")

if rol in ["Administrador", "Almacén"]:
    opciones.append("✍️ Acuses y firmas")

if rol in ["Administrador"]:
    opciones.append("🔄 Reposiciones")

if rol in ["Administrador"]:
    opciones.append("📋 Matriz de Dotación")

if rol in ["Administrador", "Almacén"]:
    opciones.append("📊 Dashboard")

if rol in ["Administrador", "Almacén"]:
    opciones.append("📈 Frecuencias")

if rol in ["Administrador", "Almacén"]:
    opciones.append("📦 Kardex")
    opciones.append("📜 Historial por prenda")

if rol in ["Administrador", "Almacén"]:
    opciones.append("⚠️ Alertas")

if rol in ["Administrador", "Almacén"]:
    opciones.extend(["🚦 Semáforo", "📅 Próximas dotaciones", "📉 Pronóstico", "↩️ Devoluciones"])

if rol in ["Administrador", "Almacén"]:
    opciones.append("📑 Reportes")

if rol in ["Administrador", "Almacén"]:
    opciones.append("📝 Bitácora")

if rol in ["Administrador", "Almacén"]:
    opciones.extend(["🔔 Notificaciones", "📊 Indicadores KPI"])

# Navegación compacta: conserva cada módulo y limita las opciones por rol.
GRUPOS_MENU = {
    "🏠 Inicio": [],
    "👥 Trabajadores": ["👥 Empleados", "🗂️ Expediente y bajas", "📏 Cambios de talla", "📋 Matriz de Dotación"],
    "📦 Inventario": ["👕 Inventario", "🏭 Almacén", "📦 Kardex", "📜 Historial por prenda", "🚦 Semáforo", "⚠️ Alertas", "📉 Pronóstico"],
    "🚚 Dotaciones": ["📨 Solicitudes a Almacén", "📦 Entregas", "✍️ Acuses y firmas", "🔄 Reposiciones", "↩️ Devoluciones", "📅 Próximas dotaciones"],
    
    
    "🔔 Avisos": ["🔔 Notificaciones"],
    "⚙️ Administración": ["🔐 Gestión de contraseñas", "📊 Dashboard", "📊 Indicadores KPI", "📈 Frecuencias", "📑 Reportes", "📝 Bitácora", "⚙️ Motivos de reposición", "💾 Respaldos"],
}
# Inventario y sus siete módulos son exclusivos de Administrador.
if rol != "Administrador":
    opciones = [m for m in opciones if m not in GRUPOS_MENU["📦 Inventario"]]

grupos_visibles = ["🏠 Inicio"] + [
    grupo for grupo, modulos in GRUPOS_MENU.items()
    if grupo != "🏠 Inicio" and any(modulo in opciones for modulo in modulos)
]
# Navegación vertical: botones de grupo y selector de módulo en el lateral.
if "tng_grupo_destino" in st.session_state:
    destino = st.session_state.pop("tng_grupo_destino")
    if destino in grupos_visibles:
        st.session_state["tng_grupo"] = destino
if st.session_state.get("tng_grupo") not in grupos_visibles:
    st.session_state["tng_grupo"] = "🏠 Inicio"
grupo = st.session_state["tng_grupo"]
with st.sidebar:
    st.markdown('<div class="nav-brand"><span class="brand-mark">U</span><span>Control de uniformes<small>GESTIÓN Y TRAZABILIDAD</small></span></div>', unsafe_allow_html=True)
    st.markdown('<div class="nav-label">Espacio de trabajo</div>', unsafe_allow_html=True)
    for g in grupos_visibles:
        if st.button(g.split(" ", 1)[-1], key="nav_grupo_"+g, type="primary" if g==grupo else "secondary", use_container_width=True):
            st.session_state["tng_grupo_destino"] = g
            st.rerun()
    if grupo != "🏠 Inicio":
        st.markdown('<div class="nav-label">Operaciones</div>', unsafe_allow_html=True)
        disponibles = [m for m in GRUPOS_MENU[grupo] if m in opciones]
        clave = "nav_modulo_"+grupo
        if st.session_state.get(clave) not in disponibles:
            st.session_state[clave] = disponibles[0]
        opcion = st.selectbox("Seleccionar módulo", disponibles, key=clave, format_func=lambda m: m.split(" ", 1)[-1])
    else:
        opcion = "__inicio__"
st.markdown(f'<div class="workspace-head"><small>GESTIÓN DE UNIFORMES / {grupo.split(" ", 1)[-1]}</small><h1>{"Panel de control" if opcion=="__inicio__" else opcion.split(" ", 1)[-1]}</h1><p>Perfil: {rol} · {date.today().strftime("%d/%m/%Y")} · Edición profesional</p></div>', unsafe_allow_html=True)
if opcion != "__inicio__" and opcion not in opciones:
    st.error("No tienes permisos para acceder a este módulo.")
    st.stop()
st.sidebar.divider()
st.sidebar.write(f"**{rol}**")
st.sidebar.caption(st.session_state.usuario)

# Monitor de existencias: solo Administrador, sin modificar registros.
if rol == "Administrador" and (opcion == "__inicio__" or grupo == "📦 Inventario"):
    @st.fragment(run_every="60s")
    def monitor_abastecimiento_tng():
        with conectar() as con:
            filas = con.execute("""SELECT nombre,talla,existencia,minimo
                FROM prendas WHERE activo=1 AND (existencia<=0 OR existencia<=minimo)
                ORDER BY existencia ASC,nombre,talla""").fetchall()
        agotadas = [f for f in filas if f[2]<=0]
        bajas = [f for f in filas if f[2]>0]
        if agotadas:
            st.error(f"🔴 Inventario agotado: {len(agotadas)} referencias sin existencias.")
        if bajas:
            st.warning(f"🟡 Stock bajo: {len(bajas)} referencias requieren abastecimiento.")
        if filas:
            with st.expander("Ver prendas y tallas que requieren atención"):
                import pandas as pd
                tabla = pd.DataFrame(filas, columns=["Prenda","Talla","Existencia","Mínimo"])
                tabla["Estado"] = [semaforo(f[2],f[3]) for f in filas]
                st.dataframe(tabla, hide_index=True, use_container_width=True)
        else:
            st.caption("Sin alertas de abastecimiento en las referencias activas.")
    with st.expander("Monitor de abastecimiento", expanded=False):
        monitor_abastecimiento_tng()


if st.sidebar.button(
    "🚪 Cerrar sesión",
    use_container_width=True
):
    cerrar_sesion()


# ============================================================
# EMPLEADOS
# ============================================================

if opcion == "__inicio__":
    with conectar() as con:
        trabajadores = con.execute(
            "SELECT COUNT(*) FROM empleados WHERE activo=1"
        ).fetchone()[0]
        entregas_mes = con.execute(
            "SELECT COALESCE(SUM(cantidad),0) FROM entregas WHERE substr(fecha,1,7)=?",
            (date.today().strftime("%Y-%m"),)
        ).fetchone()[0]
        solicitudes_pend = con.execute(
            "SELECT (SELECT COUNT(*) FROM solicitudes_almacen WHERE estado='Pendiente') + (SELECT COUNT(*) FROM vales_grupo WHERE estado='Por autorizar')"
        ).fetchone()[0]
        ultimas_entregas = con.execute("""
            SELECT e.fecha, p.nombre, p.talla, e.cantidad
            FROM entregas e JOIN prendas p ON p.id=e.prenda_id
            ORDER BY e.fecha DESC, e.id DESC LIMIT 8
        """).fetchall()
        if rol == "Administrador":
            resumen_stock = con.execute("""
                SELECT COUNT(*), COALESCE(SUM(existencia),0),
                COALESCE(SUM(CASE WHEN existencia<=minimo THEN 1 ELSE 0 END),0)
                FROM prendas WHERE activo=1
            """).fetchone()
            top_prendas = con.execute("""
                SELECT nombre,SUM(existencia) FROM prendas WHERE activo=1
                GROUP BY nombre ORDER BY SUM(existencia) DESC LIMIT 8
            """).fetchall()
            alertas_home = con.execute("""
                SELECT nombre,talla,existencia,minimo,
                       MAX(minimo-existencia,0) AS faltante
                FROM prendas WHERE activo=1 AND (existencia<=0 OR existencia<=minimo)
                ORDER BY faltante DESC, existencia ASC LIMIT 30
            """).fetchall()

    st.markdown('<div class="tng-section-head">Resumen operativo</div>',
                unsafe_allow_html=True)
    tarjetas = [
        ("Trabajadores activos", trabajadores, "users"),
        ("Unidades entregadas del mes", entregas_mes, "truck"),
        ("Solicitudes pendientes", solicitudes_pend, "clipboard"),
    ]
    if rol == "Administrador":
        tarjetas.append(("Referencias en mínimo", resumen_stock[2], "alerta"))
    for col, (etiqueta, valor, _) in zip(st.columns(len(tarjetas)), tarjetas):
        col.markdown(
            f'<div class="tng-kpi-pro"><div class="tng-kpi-pro-label">{etiqueta}</div>'
            f'<div class="tng-kpi-pro-value">{valor:,}</div></div>',
            unsafe_allow_html=True
        )
    st.markdown('<div class="tng-section-head">Operaciones frecuentes</div>', unsafe_allow_html=True)
    acciones = [("Registrar trabajador", "👥 Trabajadores", "👥 Empleados"),
                ("Consultar inventario", "📦 Inventario", "👕 Inventario"),
                ("Solicitudes", "🚚 Dotaciones", "📨 Solicitudes a Almacén"),
                ("Vales y firmas", "🚚 Dotaciones", "✍️ Acuses y firmas")]
    acciones = [(t,g,m) for t,g,m in acciones if g in grupos_visibles and m in opciones]
    for col,(t,g,m) in zip(st.columns(len(acciones)),acciones):
        if col.button(t, key="industrial_"+m, use_container_width=True):
            st.session_state["nav_modulo_"+g] = m
            st.session_state["tng_grupo_destino"] = g
            st.rerun()
    st.caption("Datos calculados de los registros disponibles en la base de datos.")
    if rol == "Administrador":
        with conectar() as con:
            disponibles, bajas, agotadas = con.execute("""SELECT COALESCE(SUM(CASE WHEN existencia>0 AND existencia>minimo THEN 1 ELSE 0 END),0), COALESCE(SUM(CASE WHEN existencia>0 AND existencia<=minimo THEN 1 ELSE 0 END),0), COALESCE(SUM(CASE WHEN existencia<=0 THEN 1 ELSE 0 END),0) FROM prendas WHERE activo=1""").fetchone()
        st.markdown('<div class="tng-section-head">Estado del abastecimiento · Inventario base</div>', unsafe_allow_html=True)
        for col, etiqueta, valor in zip(st.columns(3), ["🟢 Disponibles", "🟡 Stock bajo", "🔴 Agotadas"], [disponibles,bajas,agotadas]):
            col.metric(etiqueta, valor)
        st.caption("Indicadores por referencia (prenda y talla), no por unidad.")

    if rol == "Administrador":
        alertas, grafico = st.columns([1.55, 1], gap="large")
        with grafico, st.container(border=True):
            st.markdown('<div class="tng-section-head">Existencias por artículo</div>',
                        unsafe_allow_html=True)
            if top_prendas:
                import pandas as pd
                st.bar_chart(
                    pd.DataFrame(top_prendas, columns=["Artículo", "Unidades"])
                    .set_index("Artículo"), color="#008b87", height=300
                )
            else:
                st.info("Todavía no hay prendas registradas.")
        with alertas, st.container(border=True):
            st.markdown('<div class="tng-section-head">Prioridades de abastecimiento</div>',
                        unsafe_allow_html=True)
            if alertas_home:
                import pandas as pd
                df_alertas = pd.DataFrame(
                    alertas_home,
                    columns=["Artículo", "Talla", "Existencia", "Mínimo", "Faltante"]
                )
                filtro = st.text_input(
                    "Buscar artículo o talla", key="home_filtro_abasto",
                    placeholder="Buscar en las alertas"
                )
                if filtro.strip():
                    termino = filtro.strip()
                    df_alertas = df_alertas[
                        df_alertas["Artículo"].astype(str).str.contains(
                            termino, case=False, regex=False)
                        | df_alertas["Talla"].astype(str).str.contains(
                            termino, case=False, regex=False)
                    ]
                st.dataframe(df_alertas, use_container_width=True,
                             hide_index=True, height=320)
                st.download_button(
                    "Exportar alertas CSV",
                    data=df_alertas.to_csv(index=False).encode("utf-8-sig"),
                    file_name="TNG_alertas_abastecimiento.csv",
                    mime="text/csv", key="home_exportar_alertas",
                    use_container_width=True
                )
            else:
                st.success("No hay referencias agotadas ni en su mínimo.")
    else:
        st.info(
            "Vista de Almacén: aquí se muestran entregas y solicitudes. "
            "El inventario y sus alertas están reservados al Administrador."
        )
    st.markdown('<div class="tng-section-head">Últimas entregas registradas</div>',
                unsafe_allow_html=True)
    if ultimas_entregas:
        import pandas as pd
        st.dataframe(pd.DataFrame(
            ultimas_entregas, columns=["Fecha", "Artículo", "Talla", "Cantidad"]
        ), use_container_width=True, hide_index=True)
    else:
        st.info("No hay entregas registradas.")

elif opcion == "🔐 Gestión de contraseñas":
    st.title("👥 Administración de usuarios")
    if rol != "Administrador":
        st.error("Solo el Administrador puede gestionar usuarios.")
        st.stop()

    tab_alta, tab_lista, tab_claves = st.tabs([
        "➕ Nuevo usuario", "👥 Usuarios registrados", "🔐 Contraseñas"
    ])
    with tab_alta:
        st.subheader("Crear una cuenta nueva")
        with st.form("form_alta_usuario_tng", clear_on_submit=True):
            usuario_nuevo = st.text_input("Nombre de usuario", max_chars=40)
            rol_nuevo = st.selectbox("Rol de la cuenta", ["Almacén", "Administrador"])
            clave_nueva = st.text_input("Contraseña inicial", type="password")
            clave_confirmada = st.text_input("Confirmar contraseña", type="password")
            alta = st.form_submit_button("Crear usuario", use_container_width=True)
        if alta:
            usuario_limpio = usuario_nuevo.strip().lower()
            if not re.fullmatch(r"[a-z0-9_.-]{4,40}", usuario_limpio):
                st.error("El usuario debe tener entre 4 y 40 caracteres: letras, números, _, . o -.")
            elif len(clave_nueva) < 12:
                st.error("La contraseña debe tener al menos 12 caracteres.")
            elif clave_nueva != clave_confirmada:
                st.error("Las contraseñas no coinciden.")
            else:
                try:
                    with conectar() as con:
                        con.execute(
                            "INSERT INTO usuarios (usuario,password,rol,activo) VALUES (?,?,?,1)",
                            (usuario_limpio, hash_password(clave_nueva), rol_nuevo)
                        )
                    registrar_bitacora("Usuarios", "Alta de cuenta", f"Usuario: {usuario_limpio}; rol: {rol_nuevo}")
                    st.success(f"Cuenta {usuario_limpio} creada correctamente.")
                except sqlite3.IntegrityError:
                    st.error("Ese nombre de usuario ya está registrado.")
                except sqlite3.Error as error:
                    st.error(f"No se pudo registrar la cuenta: {error}")

    with tab_lista:
        st.subheader("Cuentas registradas")
        with conectar() as con:
            usuarios_lista = con.execute(
                "SELECT usuario,rol,activo FROM usuarios ORDER BY usuario"
            ).fetchall()
        import pandas as pd
        st.dataframe(pd.DataFrame(
            [(u,r,"Activa" if a else "Inactiva") for u,r,a in usuarios_lista],
            columns=["Usuario", "Rol", "Estado"]
        ), hide_index=True, use_container_width=True)
        modificables = [(u,a) for u,r,a in usuarios_lista if u != st.session_state.usuario]
        if modificables:
            seleccion = st.selectbox("Cuenta a activar o desactivar", [u for u,a in modificables])
            estado = next(a for u,a in modificables if u == seleccion)
            accion = "Desactivar" if estado else "Activar"
            confirma = st.checkbox(f"Confirmo que deseo {accion.lower()} la cuenta seleccionada")
            if st.button(accion + " cuenta", disabled=not confirma):
                with conectar() as con:
                    con.execute("UPDATE usuarios SET activo=? WHERE usuario=?", (0 if estado else 1, seleccion))
                registrar_bitacora("Usuarios", accion + " cuenta", seleccion)
                st.rerun()

    with tab_claves:
        st.title("🔐 Recuperación administrada de contraseñas")
        st.caption("Solo Administrador puede generar una contraseña temporal. El usuario deberá cambiarla al iniciar sesión.")
        with conectar() as con:
            cuentas=con.execute("SELECT usuario,rol FROM usuarios WHERE activo=1 ORDER BY usuario").fetchall()
        cuenta=st.selectbox("Cuenta a restablecer",[u for u,r in cuentas])
        confirmacion=st.checkbox("He verificado la identidad de la persona por un procedimiento interno")
        if st.button("Generar contraseña temporal",disabled=not confirmacion):
            temporal=secrets.token_urlsafe(12)
            with conectar() as con:
                con.execute("BEGIN IMMEDIATE")
                con.execute("UPDATE usuarios SET password=? WHERE usuario=? AND activo=1",(hash_password(temporal),cuenta))
                con.execute("INSERT INTO restablecimientos_clave(usuario,fecha,autorizado_por) VALUES (?,?,?)",
                            (cuenta,ahora(),st.session_state.usuario))
            registrar_bitacora("Usuarios","Restablecimiento de clave",f"Cuenta: {cuenta}")
            st.warning("Copia la contraseña temporal ahora; no se guardará en texto legible.")
            st.code(temporal)
        st.divider()
        st.subheader("Cambiar mi contraseña")
        with st.form("cambiar_clave_propia"):
            actual=st.text_input("Contraseña actual",type="password")
            nueva=st.text_input("Nueva contraseña (mínimo 12 caracteres)",type="password")
            confirmar=st.text_input("Repite la nueva contraseña",type="password")
            cambiar=st.form_submit_button("Actualizar contraseña")
        if cambiar:
            with conectar() as con:
                row=con.execute("SELECT password FROM usuarios WHERE usuario=?",(st.session_state.usuario,)).fetchone()
                if not row or not hmac.compare_digest(row[0],hash_password(actual)):
                    st.error("La contraseña actual no coincide.")
                elif len(nueva)<12 or nueva!=confirmar:
                    st.error("La nueva contraseña debe tener al menos 12 caracteres y coincidir.")
                else:
                    con.execute("UPDATE usuarios SET password=? WHERE usuario=?",(hash_password(nueva),st.session_state.usuario))
                    con.execute("UPDATE restablecimientos_clave SET debe_cambiar=0 WHERE usuario=?",(st.session_state.usuario,))
                    st.success("Contraseña actualizada.")
                    registrar_bitacora("Usuarios","Cambio de contraseña","Cuenta propia")

elif opcion == "📜 Historial por prenda":
    st.title("📜 Historial de movimientos por prenda")
    with conectar() as con:
        prendas_hist=con.execute("SELECT id,nombre,talla,existencia FROM prendas ORDER BY nombre,talla").fetchall()
    if prendas_hist:
        mapa={f"{n} · Talla {t} · ID {pid}":(pid,n,t,e) for pid,n,t,e in prendas_hist}
        sel=st.selectbox("Prenda y talla",list(mapa))
        pid,n,t,e=mapa[sel]
        with conectar() as con:
            filas=con.execute("""SELECT fecha,tipo,cantidad,usuario,COALESCE(descripcion,'')
                FROM movimientos WHERE prenda_id=? ORDER BY fecha DESC,id DESC""",(pid,)).fetchall()
        st.metric("Existencia actual",e)
        import pandas as pd
        df=pd.DataFrame(filas,columns=["Fecha","Tipo","Cantidad","Usuario","Descripción"])
        st.dataframe(df,use_container_width=True,hide_index=True)
        st.download_button("Descargar historial CSV",data=csv_historial(df),
            file_name=f"historial_prenda_{pid}.csv",mime="text/csv")
    else: st.info("No hay prendas registradas.")

if opcion == "👥 Empleados":
    st.caption("Altas y consulta del padrón de trabajadores. Utiliza la matrícula como identificador único.")
    alta, consulta = st.tabs(["➕ Registrar trabajador", "📋 Consultar trabajadores"])
    with alta:
        with st.form("form_empleado_general"):
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("**Identificación del trabajador**")
                numero = st.text_input("Matrícula *", key="mat_general", placeholder="Número de matrícula")
                nombre = st.text_input("Nombre completo *", key="nom_general", placeholder="Nombre y apellidos")
                tipo_trabajador = st.selectbox("Tipo de trabajador *", ["Selecciona un tipo", "Sindicalizado", "No sindicalizado", "Base"], key="tipo_general")
                fecha_ingreso = st.date_input("Fecha de ingreso", key="fecha_general")
            with c2:
                st.markdown("**Clasificación laboral**")
                area = st.selectbox("Área o departamento *", [""] + opciones_catalogo("area", registro_nuevo=True), format_func=lambda v: v or "Selecciona un área", key="area_general")
                puesto = st.selectbox("Puesto *", [""] + opciones_catalogo("puesto"), format_func=lambda v: v or "Selecciona un puesto", key="puesto_general")
                disciplina = st.selectbox("Disciplina (opcional)", [""] + opciones_catalogo("disciplina"), format_func=lambda v: v or "Sin disciplina", key="disc_general")
                talla_camisa = ""
                talla_pantalon = ""
            st.caption("* Campos obligatorios. Los catálogos facilitan la clasificación uniforme de los trabajadores.")
            guardar = st.form_submit_button(
                "Registrar trabajador",
                type="primary", use_container_width=True
            )
        if guardar:
            if (not all([numero.strip(), nombre.strip(), puesto.strip(),
                         area.strip()])
                    or tipo_trabajador == "Selecciona un tipo"):
                st.error("Completa todos los campos obligatorios.")
            else:
                try:
                    with conectar() as con:
                        con.execute("""
                            INSERT INTO empleados
                            (numero_empleado, nombre, puesto, area, disciplina,
                             talla_camisa, talla_pantalon, fecha_ingreso,
                             tipo_trabajador, color_uniforme)
                            VALUES (?,?,?,?,?,?,?,?,?,?)
                        """, (numero.strip(), nombre.strip(), puesto.strip(),
                              area.strip(), disciplina.strip(), talla_camisa,
                              talla_pantalon, str(fecha_ingreso),
                              tipo_trabajador, "Sin asignar"))
                    registrar_bitacora(
                        "Empleados", "Alta de trabajador",
                        f"Matrícula: {numero.strip()}"
                    )
                    st.success("Trabajador registrado correctamente.")
                except sqlite3.IntegrityError:
                    st.error("La matrícula ya está registrada.")
                except sqlite3.Error as exc:
                    st.error(f"No se pudo registrar: {exc}")
    with consulta:
        busqueda = st.text_input(
            "Buscar por matrícula o nombre",
            key="buscar_general"
        )
        with conectar() as con:
            filas = con.execute("""
                SELECT numero_empleado, nombre, puesto, area, disciplina,
                       tipo_trabajador,
                       fecha_ingreso
                FROM empleados
                WHERE activo=1
                  AND (numero_empleado LIKE ? OR nombre LIKE ?)
                ORDER BY nombre
            """, (f"%{busqueda.strip()}%",
                  f"%{busqueda.strip()}%")).fetchall()
        import pandas as pd
        df = pd.DataFrame(filas, columns=[
            "Matrícula", "Nombre", "Puesto", "Área", "Disciplina",
            "Tipo de trabajador",
            "Fecha ingreso"
        ])
        f_area, f_disc, f_puesto = st.columns(3)
        with f_area:
            area_filtro = st.selectbox("Filtrar área", [""] + opciones_catalogo("area"),
                                       format_func=lambda v: v or "Todas", key="catalogo_filtro_area")
        with f_disc:
            disc_filtro = st.selectbox("Filtrar disciplina", [""] + opciones_catalogo("disciplina"),
                                       format_func=lambda v: v or "Todas", key="catalogo_filtro_disc")
        with f_puesto:
            puesto_filtro = st.selectbox("Filtrar puesto", [""] + opciones_catalogo("puesto"),
                                         format_func=lambda v: v or "Todos", key="catalogo_filtro_puesto")
        tipo_filtro = st.selectbox("Filtrar tipo de trabajador", ["Todos", "Sindicalizado", "No sindicalizado", "Base", "Sin clasificar"], key="catalogo_filtro_tipo")
        if tipo_filtro != "Todos":
            df = df[df["Tipo de trabajador"] == tipo_filtro]
        for columna, filtro in [("Área", area_filtro), ("Disciplina", disc_filtro), ("Puesto", puesto_filtro)]:
            if filtro:
                df = df[df[columna] == filtro]
        st.dataframe(df, use_container_width=True, hide_index=True)
        st.caption(f"{len(df)} trabajadores encontrados.")
        if not df.empty:
            st.download_button(
                "⬇️ Exportar trabajadores (CSV)",
                df.to_csv(index=False).encode("utf-8-sig"),
                file_name="TNG_Trabajadores.csv",
                mime="text/csv", key="csv_general"
            )


# ============================================================
# SOLICITUDES ENTRE RELACIONES LABORALES Y ALMACÉN
# ============================================================
elif opcion == "📨 Solicitudes a Almacén":
    st.title("📨 Solicitudes de uniformes")
    st.caption("Las áreas solicitan; Administrador autoriza; Almacén prepara y entrega con firma. El inventario se descuenta únicamente al confirmar la entrega.")
    conexion = conectar()
    empleados_sol = conexion.execute("SELECT id, numero_empleado, nombre, puesto, area, COALESCE(disciplina, ''), COALESCE(tipo_trabajador, 'Sin clasificar') FROM empleados WHERE activo=1 ORDER BY nombre").fetchall()
    prendas_sol = conexion.execute("SELECT id, nombre, talla, existencia FROM prendas WHERE activo=1 ORDER BY nombre, talla").fetchall()
    conexion.close()

    st.subheader("Vale de varias prendas")
    if rol == "Administrador" and empleados_sol and prendas_sol:
        emp_multi = st.selectbox("Trabajador del vale", empleados_sol, format_func=lambda e: f"{e[1]} - {e[2]}", key="multi_emp")
        catalogo = {p[0]:p for p in prendas_sol}
        color_multi = st.radio("Color de camisola y pantalón", ["Beige", "Azul"], horizontal=True, key="multi_color")
        seleccion_multi = []
        for categoria, prefijos in [("Camisola", ("CAMISOLA",)), ("Pantalón", ("PANTALON", "PANTALÓN")), ("Botas", ("BOTAS",)), ("Overol / Overall", ("OVEROL", "OVERALL"))]:
            if st.checkbox(categoria, key=f"multi_check_{categoria}"):
                referencias = [p for p in prendas_sol if p[1].strip().upper().startswith(prefijos)]
                if categoria in ("Camisola", "Pantalón"):
                    opciones = [p for p in referencias if color_multi.upper() in p[1].upper()]
                    genericas = [p for p in referencias if not any(c in p[1].upper() for c in ("BEIGE", "AZUL"))]
                    if not opciones and genericas:
                        st.info("Hay referencias sin color registrado. Verifica físicamente el color antes de seleccionarlas; el stock corresponde al catálogo original.")
                        if st.checkbox(f"Confirmo que la referencia sin color corresponde a {color_multi} ({categoria})", key=f"multi_generica_{categoria}_{color_multi}"):
                            opciones = genericas
                        else:
                            continue
                else:
                    opciones = referencias
                if not opciones:
                    st.warning(f"No hay referencias registradas para {categoria}.")
                    continue
                nombres = sorted({p[1] for p in opciones})
                nombre_prenda = st.selectbox(f"Modelo / marca de {categoria}", nombres, key=f"multi_modelo_{categoria}_{color_multi}")
                ids = [p[0] for p in opciones if p[1] == nombre_prenda]
                elegido = st.selectbox(f"Talla de {categoria}", ids, format_func=lambda i: f"Talla {catalogo[i][2]} | Stock {catalogo[i][3]}", key=f"multi_talla_{categoria}_{nombre_prenda}")
                seleccion_multi.append(elegido)
                if catalogo[elegido][3] <= 0:
                    st.warning(f"{nombre_prenda}: agotado. La entrega quedará bloqueada hasta contar con existencias.")
        otros = st.multiselect("Otras prendas o tallas (opcional)", [i for i in catalogo if i not in seleccion_multi], format_func=lambda i: f"{catalogo[i][1]} | Talla {catalogo[i][2]} | Stock {catalogo[i][3]}", key="multi_otras")
        seleccion_multi = list(dict.fromkeys(seleccion_multi + otros))
        if seleccion_multi:
            st.caption("Vista previa del vale (sin cantidades ni total)")
            st.dataframe([{"Prenda": catalogo[i][1], "Talla": catalogo[i][2]} for i in seleccion_multi], hide_index=True)
        with st.form("multi_nuevo"):
            cantidades = {i: int(st.number_input(f"Cantidad: {catalogo[i][1]} / {catalogo[i][2]}", min_value=1, step=1, key=f"multi_cant_{i}")) for i in seleccion_multi}
            motivo_opcion = st.selectbox("Motivo del vale", ["Dotación programada", "Desgaste", "Cambio de talla", "Prenda dañada", "Nuevo ingreso", "Otro"])
            motivo_extra = st.text_input("Observaciones / otro motivo (opcional)")
            motivo_multi = motivo_opcion + (f" - {motivo_extra.strip()}" if motivo_extra.strip() else "")
            if st.form_submit_button("Crear vale para autorizar"):
                if not cantidades: st.error("Selecciona al menos una prenda.")
                else:
                    with conectar() as c:
                        gid = c.execute("INSERT INTO vales_grupo(empleado_id,estado,motivo) VALUES (?,'Por autorizar',?)", (emp_multi[0],motivo_multi)).lastrowid
                        c.executemany("INSERT INTO vales_detalle(grupo_id,prenda_id,cantidad) VALUES (?,?,?)", [(gid,i,n) for i,n in cantidades.items()])
                    st.rerun()
    with conectar() as c:
        grupos = c.execute("SELECT g.id,g.empleado_id,g.estado,g.motivo,g.folio,e.nombre FROM vales_grupo g JOIN empleados e ON e.id=g.empleado_id ORDER BY g.id DESC").fetchall()
    for gid,eid,estado,motivo,folio,nombre in grupos:
        with st.expander(f"Vale múltiple #{gid} | {nombre} | {estado}"):
            with conectar() as c:
                detalle = c.execute("SELECT d.prenda_id,p.nombre,p.talla,d.cantidad,p.existencia FROM vales_detalle d JOIN prendas p ON p.id=d.prenda_id WHERE d.grupo_id=?",(gid,)).fetchall()
            st.dataframe([{"Prenda":p,"Talla":t,"Cantidad":n,"Stock":stock} for i,p,t,n,stock in detalle],hide_index=True)
            if (rol == "Administrador" and estado == "Por autorizar") or (rol == "Almacén" and estado == "Autorizado"):
                st.write("Firma del jefe autorizador" if rol == "Administrador" else "Firma del trabajador")
                firma_multi = st_canvas(key=f"multi_firma_{gid}_{rol}",width=600,height=180)
                if st.button("Autorizar vale" if rol == "Administrador" else "Confirmar entrega completa",key=f"multi_confirm_{gid}"):
                    pix = firma_multi.image_data
                    firma = firma_a_base64(pix) if pix is not None and np.any(np.asarray(pix)[:,:,:3]<180) else None
                    if not firma: st.error("Firma obligatoria.")
                    else:
                        try:
                            with conectar() as c:
                                c.execute("BEGIN IMMEDIATE")
                                actual = c.execute("SELECT estado,jefe_usuario,jefe_fecha,jefe_firma FROM vales_grupo WHERE id=?",(gid,)).fetchone()
                                if actual[0]!=estado: raise ValueError("El vale cambió de estado.")
                                fecha=ahora(); usuario=st.session_state.usuario
                                if rol == "Administrador":
                                    c.execute("UPDATE vales_grupo SET estado='Autorizado',jefe_usuario=?,jefe_fecha=?,jefe_firma=? WHERE id=?",(usuario,fecha,firma,gid))
                                else:
                                    if not actual[3]: raise ValueError("Falta autorización.")
                                    folio_nuevo=None
                                    for pid,_,_,n,_ in detalle:
                                        if c.execute("UPDATE prendas SET existencia=existencia-? WHERE id=? AND activo=1 AND existencia>=?",(n,pid,n)).rowcount!=1: raise ValueError("Stock insuficiente; no se descontó ninguna prenda.")
                                        ent=c.execute("INSERT INTO entregas(empleado_id,prenda_id,cantidad,fecha,responsable,acuse,observaciones,firma,firma_fecha,jefe_usuario,jefe_fecha,jefe_firma) VALUES (?,?,?,?,?,1,?,?,?,?,?,?)",(eid,pid,n,fecha,usuario,f"Vale múltiple #{gid}: {motivo}",firma,fecha,*actual[1:])).lastrowid
                                        if folio_nuevo is None: folio_nuevo=ent
                                        c.execute("UPDATE vales_detalle SET entrega_id=? WHERE grupo_id=? AND prenda_id=?",(ent,gid,pid))
                                        c.execute("INSERT INTO movimientos(prenda_id,tipo,cantidad,fecha,usuario,descripcion) VALUES (?,'SALIDA',?,?,?,?)",(pid,n,fecha,usuario,f"Vale múltiple #{gid}"))
                                    c.execute("UPDATE vales_grupo SET estado='Entregada',folio=? WHERE id=?",(folio_nuevo,gid))
                            st.rerun()
                        except Exception as exc: st.error(str(exc))
            if estado == "Entregada": st.success(f"Acuse ENT-{folio:06d}. Consulta Dotaciones → Acuses y firmas.")
    st.divider()
    st.caption("Solicitudes individuales e historial anterior")

    if False:  # Solo dos roles habilitados: Administrador y Almacén. Se conserva el historial de solicitudes.
        with st.expander("👤 Crear acceso para otra área"):
            with st.form("crear_usuario_area"):
                nuevo_usuario = st.text_input("Usuario de área *").strip()
                nueva_clave = st.text_input("Contraseña inicial *", type="password")
                nueva_area = st.text_input("Nombre del área *").strip()
                crear_area = st.form_submit_button("Crear cuenta de solicitante")
            if crear_area:
                if not nuevo_usuario or len(nueva_clave) < 8 or not nueva_area:
                    st.error("Completa usuario y área; la contraseña debe tener al menos 8 caracteres.")
                else:
                    con = conectar()
                    try:
                        con.execute("INSERT INTO usuarios (usuario,password,rol,area) VALUES (?,?,?,?)",
                            (nuevo_usuario,hash_password(nueva_clave),"Solicitante de área",nueva_area))
                        con.commit()
                        registrar_bitacora("Usuarios", "Alta de solicitante", f"Área: {nueva_area} | Usuario: {nuevo_usuario}")
                        st.success("Cuenta de área creada. Comparte las credenciales por un medio privado.")
                    except sqlite3.IntegrityError:
                        st.error("Ese nombre de usuario ya existe.")
                    finally:
                        con.close()

    if rol == "Administrador":
        st.subheader("Nueva solicitud")
        if not empleados_sol or not prendas_sol:
            st.warning("Registra primero trabajadores y prendas en sus respectivos módulos.")
        else:
            if rol == "Solicitante de área":
                empleados_elegibles = [e for e in empleados_sol if e[4].strip().casefold() == (st.session_state.area or "").strip().casefold()]
            else:
                empleados_elegibles = empleados_sol
            emps = {f"{e[1]} - {e[2]} ({e[6]})": e for e in empleados_elegibles}
            if not emps:
                st.info("No hay trabajadores registrados en tu área. Solicita a Administrador actualizar el área de los empleados.")
            prendas_sel = {f"{p[1]} | Talla {p[2]} | Existencia {p[3]}": p for p in prendas_sol}
            if emps:
              emp_key = st.selectbox("Trabajador (matrícula)", list(emps), key="solicitud_empleado_tipo")
              empleado_solicitud = emps[emp_key]
              st.caption(f"Tipo de trabajador: {empleado_solicitud[6]} · Puesto: {empleado_solicitud[3]}")
              con_reglas = conectar()
              reglas_aplicables = con_reglas.execute("""SELECT p.nombre, p.talla, d.cantidad, d.frecuencia, COALESCE(d.tipo_trabajador, 'Todos'), COALESCE(d.observaciones, '')
                  FROM dotaciones d JOIN prendas p ON p.id=d.prenda_id
                  WHERE lower(trim(d.puesto))=lower(trim(?))
                    AND (COALESCE(d.tipo_trabajador, 'Todos')='Todos' OR COALESCE(d.tipo_trabajador, 'Todos')=?)
                  ORDER BY p.nombre, p.talla""", (empleado_solicitud[3], empleado_solicitud[6])).fetchall()
              con_reglas.close()
              with st.expander("📋 Consultar matriz de dotación aplicable", expanded=True):
                  if reglas_aplicables:
                      import pandas as pd
                      st.dataframe(pd.DataFrame(reglas_aplicables, columns=["Prenda", "Talla", "Cantidad autorizada", "Frecuencia", "Tipo de trabajador", "Observaciones"]), use_container_width=True, hide_index=True)
                  else:
                      st.info("No hay reglas registradas para este puesto y tipo de trabajador. Administrador debe revisar la matriz antes de autorizar la solicitud.")
              with st.form("solicitud_rl"):
                  pre_key = st.selectbox("Prenda solicitada", list(prendas_sel))
                  cant = st.number_input("Cantidad solicitada", min_value=1, step=1, value=1)
                  motivo = st.selectbox("Motivo", ["Dotación inicial", "Dotación programada", "Cambio de talla", "Reposición", "Otro"])
                  obs = st.text_area("Observaciones")
                  enviar = st.form_submit_button("📨 Enviar solicitud", use_container_width=True)
              if enviar:
                  con = conectar()
                  try:
                      con.execute("""INSERT INTO solicitudes_almacen
                          (empleado_id,prenda_id,cantidad,motivo,observaciones,fecha_solicitud,solicitado_por,area_solicitante,estado)
                          VALUES (?,?,?,?,?,?,?,?,?)""", (emps[emp_key][0], prendas_sel[pre_key][0], int(cant), motivo, obs.strip(), ahora(), st.session_state.usuario, st.session_state.area if rol == "Solicitante de área" else emps[emp_key][4], "Por autorizar"))
                      folio = con.execute("SELECT last_insert_rowid()").fetchone()[0]
                      con.commit()
                      registrar_bitacora("Solicitudes a Almacén", "Nueva solicitud", f"Solicitud #{folio}")
                      st.success(f"Solicitud #{folio} registrada. Estado: Por autorizar.")
                  except Exception as exc:
                      con.rollback(); st.error(f"No se pudo registrar: {exc}")
                  finally:
                      con.close()
    con = conectar()
    solicitudes = con.execute("""SELECT s.id, e.numero_empleado, e.nombre, e.puesto, e.area, COALESCE(e.disciplina,''),
        p.nombre, p.talla, s.cantidad, s.motivo, COALESCE(s.observaciones,''), s.fecha_solicitud,
        s.solicitado_por, s.estado, COALESCE(s.respuesta,''), p.existencia, s.empleado_id, s.prenda_id,
        COALESCE(s.entregado_por,''), COALESCE(s.fecha_entrega,''), s.entrega_id, COALESCE(s.area_solicitante,'')
        FROM solicitudes_almacen s JOIN empleados e ON e.id=s.empleado_id JOIN prendas p ON p.id=s.prenda_id
        ORDER BY s.id DESC""").fetchall()
    con.close()
    if rol == "Solicitante de área":
        solicitudes = [x for x in solicitudes if x[12] == st.session_state.usuario and x[21].strip().casefold() == (st.session_state.area or "").strip().casefold()]
    st.divider()
    st.subheader("Seguimiento de solicitudes")
    filtro_sol = st.selectbox("Estado", ["Todas", "Por autorizar", "Pendiente", "Preparada", "Parcial", "Entregada", "Rechazada"], key="filtro_sol")
    visibles = [x for x in solicitudes if filtro_sol == "Todas" or x[13] == filtro_sol]
    if not visibles:
        st.info("No hay solicitudes para este filtro.")
    for x in visibles:
        (sid, matricula, nombre_emp, puesto_emp, area_emp, disciplina_emp, nombre_pre, talla_pre,
         cantidad_sol, motivo_sol, obs_sol, fecha_sol, autor_sol, estado_sol, respuesta_sol, stock_sol,
         emp_id, pre_id, entregado_sol, fecha_ent_sol, entrega_id_sol, area_solicitante) = x
        with st.expander(f"#{sid} · {estado_sol} · {matricula} - {nombre_emp} · {nombre_pre} ({talla_pre})"):
            st.write(f"**Tipo de trabajador:** {next((e[6] for e in empleados_sol if e[1] == matricula), 'Sin clasificar')}")
            st.write(f"**Solicitado:** {cantidad_sol} | **Motivo:** {motivo_sol} | **Fecha:** {fecha_sol} | **Por:** {autor_sol}")
            if obs_sol: st.write(f"**Observaciones:** {obs_sol}")
            if respuesta_sol: st.write(f"**Respuesta de Almacén:** {respuesta_sol}")
            if fecha_ent_sol: st.write(f"**Entregado:** {fecha_ent_sol} | **Responsable:** {entregado_sol} | **Entrega #{entrega_id_sol}")
            con_hist=conectar()
            parcial_hist=con_hist.execute("SELECT cantidad_entregada FROM solicitudes_almacen WHERE id=?",(sid,)).fetchone()[0]
            historial=con_hist.execute("SELECT entrega_id,cantidad,fecha,usuario FROM solicitudes_entregas_parciales WHERE solicitud_id=? ORDER BY id",(sid,)).fetchall()
            con_hist.close()
            st.write(f"**Avance:** {parcial_hist} de {cantidad_sol} unidades | **Pendiente:** {max(0,cantidad_sol-parcial_hist)}")
            if historial:
                st.dataframe([{'Acuse / entrega':h[0],'Cantidad':h[1],'Fecha':h[2],'Responsable':h[3]} for h in historial],hide_index=True,use_container_width=True)
            with conectar() as cauth:
                autorizada = cauth.execute("SELECT 1 FROM autorizaciones_firmadas WHERE solicitud_id=? AND length(firma)>0", (sid,)).fetchone()
            if rol == "Administrador" and estado_sol in ("Por autorizar", "Pendiente", "Preparada", "Parcial") and not autorizada:
                st.caption("Para autorizar se requiere firma manuscrita del responsable. El rechazo no requiere firma.")
                firma_aut_canvas = None
                if st_canvas is not None:
                    firma_aut_canvas = st_canvas(fill_color="rgba(255,255,255,0)", stroke_width=3,
                        stroke_color="#111111", background_color="#FFFFFF", height=160, width=540,
                        drawing_mode="freedraw", display_toolbar=True, key=f"firma_autorizacion_{sid}")
                else:
                    st.warning("Para autorizar instala streamlit-drawable-canvas y numpy.")
                with st.form(f"autorizacion_area_{sid}"):
                    comentario_rl = st.text_area("Comentario de Administrador")
                    ca, cr = st.columns(2)
                    autorizar_area = ca.form_submit_button("✅ Autorizar y enviar a Almacén")
                    rechazar_area = cr.form_submit_button("❌ Rechazar solicitud")
                if autorizar_area or rechazar_area:
                    import numpy as np
                    pix = firma_aut_canvas.image_data if firma_aut_canvas is not None else None
                    firma_valida = pix is not None and bool(np.any(np.asarray(pix)[:, :, :3] < 180))
                    if rechazar_area and not comentario_rl.strip():
                        st.error("Escribe el motivo del rechazo.")
                    elif autorizar_area and not firma_valida:
                        st.error("Dibuja tu firma antes de autorizar.")
                    else:
                        con = conectar()
                        try:
                            estado_nuevo = ("Pendiente" if estado_sol == "Por autorizar" else estado_sol) if autorizar_area else "Rechazada"
                            cur = con.execute("""UPDATE solicitudes_almacen SET estado=?, autorizado_por=?, fecha_autorizacion=?, respuesta=?
                                WHERE id=? AND estado=?""", (estado_nuevo,st.session_state.usuario,ahora(),comentario_rl.strip(),sid,estado_sol))
                            if cur.rowcount and autorizar_area:
                                con.execute("""INSERT INTO autorizaciones_firmadas(solicitud_id,usuario,fecha,firma,comentario)
                                    VALUES (?,?,?,?,?)""",(sid,st.session_state.usuario,ahora(),
                                    firma_a_base64(pix),comentario_rl.strip()))
                            con.commit()
                            if cur.rowcount:
                                registrar_bitacora("Solicitudes a Almacén", estado_nuevo, f"Solicitud de área #{sid}")
                                st.success("Solicitud actualizada."); st.rerun()
                            else: st.warning("La solicitud ya fue procesada.")
                        except Exception as exc:
                            con.rollback(); st.error(str(exc))
                        finally: con.close()
            if rol == "Almacén" and estado_sol == "Pendiente" and autorizada:
                st.write(f"Existencia actual: {stock_sol}")
                with st.form(f"revision_sol_{sid}"):
                    respuesta = st.text_area("Comentario de revisión", key=f"resp_{sid}")
                    c1,c2 = st.columns(2)
                    preparar = c1.form_submit_button("✅ Marcar preparada", use_container_width=True)
                    rechazar = c2.form_submit_button("❌ Rechazar", use_container_width=True)
                if preparar or rechazar:
                    if preparar and stock_sol <= 0:
                        st.error("No hay existencia disponible. Registra una entrada antes de preparar la solicitud.")
                    elif rechazar and not respuesta.strip():
                        st.error("Indica el motivo del rechazo.")
                    else:
                        nuevo_estado = "Preparada" if preparar else "Rechazada"
                        con = conectar()
                        try:
                            cur = con.execute("""UPDATE solicitudes_almacen SET estado=?, revisado_por=?, fecha_revision=?, respuesta=?
                                WHERE id=? AND estado='Pendiente'""", (nuevo_estado, st.session_state.usuario, ahora(), respuesta.strip(), sid))
                            con.commit()
                            if cur.rowcount:
                                registrar_bitacora("Solicitudes a Almacén", nuevo_estado, f"Solicitud #{sid}")
                                st.success(f"Solicitud #{sid}: {nuevo_estado}."); st.rerun()
                            else: st.warning("Esta solicitud ya fue revisada. Actualiza la página.")
                        except Exception as exc:
                            con.rollback(); st.error(str(exc))
                        finally: con.close()
            if rol == "Almacén" and estado_sol in ("Preparada", "Parcial") and autorizada:
                con_tmp=conectar()
                entregada_tmp=con_tmp.execute("SELECT cantidad_entregada FROM solicitudes_almacen WHERE id=?",(sid,)).fetchone()[0]
                con_tmp.close()
                restante_tmp=max(0,cantidad_sol-entregada_tmp)
                st.write(f"Solicitado: {cantidad_sol} | Entregado: {entregada_tmp} | Pendiente: {restante_tmp}")
                cantidad_parcial=st.number_input("Cantidad a entregar ahora",min_value=1,max_value=max(1,restante_tmp),value=max(1,min(restante_tmp,stock_sol)),key=f"parcial_{sid}")
                st.write("El trabajador debe firmar cada entrega, incluso si es parcial.")
                if st_canvas is None:
                    st.warning("Instala streamlit-drawable-canvas y pillow para habilitar la firma digital.")
                else:
                    canvas_sol = st_canvas(fill_color="rgba(255,255,255,0)", stroke_width=3,
                        stroke_color="#111111", background_color="#FFFFFF", height=180, width=600,
                        drawing_mode="freedraw", display_toolbar=True, key=f"firma_solicitud_{sid}")
                    if st.button("📦 Confirmar entrega y descontar inventario", key=f"entregar_sol_{sid}"):
                        firma_sol = firma_a_base64(canvas_sol.image_data if canvas_sol else None)
                        # Comprobar trazos reales; un fondo blanco no equivale a una firma.
                        import numpy as np
                        pixels = canvas_sol.image_data if canvas_sol else None
                        tiene_trazos = pixels is not None and np.any(np.asarray(pixels)[:, :, :3] < 180)
                        if not firma_sol or not tiene_trazos:
                            st.error("El trabajador debe firmar antes de confirmar.")
                        else:
                            con = conectar()
                            try:
                                con.execute("BEGIN IMMEDIATE")
                                actual = con.execute("SELECT estado, empleado_id, prenda_id, cantidad FROM solicitudes_almacen WHERE id=?", (sid,)).fetchone()
                                if not actual or actual[0] not in ("Preparada", "Parcial"):
                                    raise ValueError("La solicitud ya fue procesada o cambió de estado.")
                                autorizacion = con.execute("SELECT usuario,fecha,firma FROM autorizaciones_firmadas WHERE solicitud_id=? AND length(firma)>0", (sid,)).fetchone()
                                if not autorizacion:
                                    raise ValueError("Falta la firma de autorización del Administrador.")
                                entregado_previo=con.execute("SELECT cantidad_entregada FROM solicitudes_almacen WHERE id=?",(sid,)).fetchone()[0]
                                if cantidad_parcial > actual[3]-entregado_previo:
                                    raise ValueError("La cantidad supera el saldo pendiente.")
                                cur = con.execute("UPDATE prendas SET existencia=existencia-? WHERE id=? AND activo=1 AND existencia>=?", (cantidad_parcial, actual[2], cantidad_parcial))
                                if cur.rowcount != 1:
                                    raise ValueError("Inventario insuficiente. No se registró la entrega.")
                                fecha_hora = ahora()
                                cur = con.execute("""INSERT INTO entregas
                                    (empleado_id,prenda_id,cantidad,fecha,responsable,acuse,observaciones,firma,firma_fecha)
                                    VALUES (?,?,?,?,?,1,?,?,?)""", (actual[1],actual[2],cantidad_parcial,fecha_hora,st.session_state.usuario,
                                    f"Solicitud de Almacén #{sid}. {obs_sol}",firma_sol,fecha_hora))
                                folio_ent = cur.lastrowid
                                con.execute("UPDATE entregas SET jefe_usuario=?, jefe_fecha=?, jefe_firma=? WHERE id=?", (*autorizacion, folio_ent))
                                con.execute("""INSERT INTO movimientos (prenda_id,tipo,cantidad,fecha,usuario,descripcion)
                                    VALUES (?, 'SALIDA', ?, ?, ?, ?)""", (actual[2],cantidad_parcial,fecha_hora,st.session_state.usuario,f"Entrega por solicitud #{sid}; entrega #{folio_ent}"))
                                nuevo_total=entregado_previo+cantidad_parcial
                                nuevo_estado='Entregada' if nuevo_total==actual[3] else 'Parcial'
                                con.execute("""INSERT INTO solicitudes_entregas_parciales
                                    (solicitud_id,entrega_id,cantidad,fecha,usuario) VALUES (?,?,?,?,?)""",
                                    (sid,folio_ent,cantidad_parcial,fecha_hora,st.session_state.usuario))
                                con.execute("""UPDATE solicitudes_almacen SET estado=?, cantidad_entregada=?, entregado_por=?, fecha_entrega=?, entrega_id=?
                                    WHERE id=? AND estado IN ('Preparada','Parcial')""", (nuevo_estado,nuevo_total,st.session_state.usuario,fecha_hora,folio_ent,sid))
                                con.commit()
                                st.session_state.ultimo_acuse = {"folio":folio_ent,"matricula":matricula,"nombre":nombre_emp,
                                    "puesto":puesto_emp,"area":area_emp,"disciplina":disciplina_emp,"prenda":nombre_pre,"talla":talla_pre,
                                    "cantidad":cantidad_parcial,"fecha":fecha_hora,"responsable":st.session_state.usuario,
                                    "observaciones":f"Solicitud #{sid}. {obs_sol}","firma":firma_sol}
                                registrar_bitacora("Solicitudes a Almacén", "Entrega confirmada", f"Solicitud #{sid} | Entrega #{folio_ent}")
                                st.success(f"Entrega #{folio_ent} registrada correctamente."); st.rerun()
                            except Exception as exc:
                                con.rollback(); st.error(f"No se realizó ningún descuento: {exc}")
                            finally: con.close()
            if estado_sol == "Entregada" and entrega_id_sol:
                if st.button("🧾 Ver acuse digital", key=f"acuse_sol_{sid}"):
                    con = conectar()
                    entrega = con.execute("SELECT fecha,responsable,observaciones,firma FROM entregas WHERE id=?", (entrega_id_sol,)).fetchone()
                    con.close()
                    if entrega:
                        st.session_state[f"acuse_ver_{sid}"] = {"folio":entrega_id_sol,"matricula":matricula,"nombre":nombre_emp,
                            "puesto":puesto_emp,"area":area_emp,"disciplina":disciplina_emp,"prenda":nombre_pre,"talla":talla_pre,
                            "cantidad":next((h[1] for h in historial if h[0] == entrega_id_sol), cantidad_sol),"fecha":entrega[0],"responsable":entrega[1],"observaciones":entrega[2],"firma":entrega[3]}
                if st.session_state.get(f"acuse_ver_{sid}"):
                    mostrar_acuse(st.session_state[f"acuse_ver_{sid}"])


# ============================================================
# INVENTARIO
# ============================================================

elif opcion == "👕 Inventario":

    st.title("👕 Control de Inventario")

    pestaña1, pestaña2, pestaña3, pestaña4 = st.tabs([
        "➕ Registrar prenda",
        "📦 Existencias",
        "📋 Inventario base",
        "🆕 Stock uniformes nuevos"
    ])

    with pestaña1:

        st.subheader("Registrar prenda")

        with st.container(border=True):

            col1, col2 = st.columns(2)

            with col1:

                catalogo_prendas = [
                    "Selecciona una prenda",
                    "CAMISOLA BEIGE",
                    "PANTALON BEIGE",
                    "CAMISOLA AZUL",
                    "PANTALON AZUL",
                    "Overall",
                    "Botas MR",
                    "Botas DURAMAX",
                    "Botas PETROLERAS",
                    "Otra prenda (captura manual)"
                ]
                seleccion_prenda = st.selectbox(
                    "Prenda del catálogo *", catalogo_prendas
                )
                if seleccion_prenda == "Otra prenda (captura manual)":
                    nombre = st.text_input("Nombre de la prenda *")
                elif seleccion_prenda == "Selecciona una prenda":
                    nombre = ""
                else:
                    nombre = seleccion_prenda

                tipo = st.selectbox(
                    "Tipo",
                    ["Uniforme", "Accesorio"]
                )

                if seleccion_prenda in ("Overall", "CAMISOLA BEIGE", "PANTALON BEIGE", "CAMISOLA AZUL", "PANTALON AZUL"):
                    talla = st.selectbox(
                        "Talla de prenda *",
                        ["Selecciona una talla"] + [str(n) for n in range(28, 53, 2)]
                    )
                elif seleccion_prenda in ("Botas MR", "Botas DURAMAX", "Botas PETROLERAS"):
                    talla = st.selectbox(
                        "Número de botas *",
                        ["Selecciona un número"] + [str(n) for n in range(22, 32)]
                    )
                else:
                    talla = st.text_input("Talla *")

            with col2:

                existencia = st.number_input(
                    "Existencia inicial",
                    min_value=0,
                    value=0,
                    step=1
                )

                minimo = st.number_input(
                    "Inventario mínimo",
                    min_value=0,
                    value=0,
                    step=1
                )

            guardar = st.button(
                "💾 Guardar prenda",
                use_container_width=True
            )

            if guardar:

                if not nombre.strip() or not talla.strip() or talla.startswith("Selecciona"):

                    st.error(
                        "❌ Nombre y talla son obligatorios."
                    )

                else:

                    conexion = conectar()
                    cursor = conexion.cursor()

                    try:

                        cursor.execute("""
                            INSERT INTO prendas
                            (nombre, tipo, talla, existencia, minimo)
                            VALUES (?, ?, ?, ?, ?)
                        """, (
                            nombre.strip(),
                            tipo,
                            talla.strip(),
                            existencia,
                            minimo
                        ))

                        conexion.commit()
                        registrar_bitacora("Inventario", "Alta de prenda", f"{nombre.strip()} - Talla {talla.strip()}")

                        st.success(
                            "✅ Prenda registrada correctamente."
                        )

                    except sqlite3.IntegrityError:

                        st.error(
                            "❌ Ya existe esa prenda con esa talla."
                        )

                    finally:

                        conexion.close()

    with pestaña2:

        st.subheader("📦 Existencias actuales")

        conexion = conectar()
        cursor = conexion.cursor()

        cursor.execute("""
            SELECT
                id,
                nombre,
                tipo,
                talla,
                existencia,
                minimo
            FROM prendas
            WHERE activo = 1
            ORDER BY nombre, talla
        """)

        prendas = cursor.fetchall()
        conexion.close()

        if prendas:

            import pandas as pd

            df = pd.DataFrame(
                prendas,
                columns=[
                    "ID",
                    "Prenda",
                    "Tipo",
                    "Talla",
                    "Existencia",
                    "Mínimo"
                ]
            )

            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True
            )

            st.divider()

            st.subheader("⚠️ Alertas")

            alertas = [
                p for p in prendas
                if p[4] <= p[5]
            ]

            if alertas:

                for p in alertas:

                    st.warning(
                        f"⚠️ {p[1]} talla {p[3]}: "
                        f"{p[4]} disponibles. "
                        f"Mínimo: {p[5]}."
                    )

            else:

                st.success(
                    "✅ No hay prendas por debajo del mínimo."
                )

        else:

            st.info("No hay prendas registradas.")


    with pestaña3:
        st.subheader("📋 Inventario base")
        st.caption("Existencias reales de la base de datos. Se actualizan al confirmar cada entrega, entrada o devolución.")

        import pandas as pd

        if rol == "Administrador":
            with st.expander("📥 Conciliar existencias con STOCK DE UNIFORMES.xlsx", expanded=False):
                st.caption("Carga única: sustituye el saldo de las referencias incluidas, no suma cantidades. No modifica referencias ajenas al Excel. Revisa que Overall corresponda a la prenda existente que se muestra.")
                try:
                    with conectar() as con:
                        con.execute('CREATE TABLE IF NOT EXISTS cargas_stock_excel (huella TEXT PRIMARY KEY, fecha TEXT NOT NULL, usuario TEXT NOT NULL)')
                        aplicada = con.execute('SELECT fecha FROM cargas_stock_excel WHERE huella=?',(STOCK_EXCEL_ID,)).fetchone()
                        plan = plan_stock(con) if not aplicada else []
                    if aplicada:
                        st.success(f"Stock ya conciliado el {aplicada[0]}. Las entregas posteriores conservan sus descuentos.")
                    else:
                        st.metric("Unidades del Excel",sum(r[4] for r in plan))
                        st.dataframe(pd.DataFrame([(n,t,a,b,b-a) for _,n,t,a,b in plan],columns=["Prenda","Talla","Saldo actual","Saldo Excel","Ajuste"]),hide_index=True,use_container_width=True)
                        confirmar = st.checkbox("Confirmo que el Excel es el conteo vigente, revisé las equivalencias y tengo un respaldo.",key="stock_excel_confirm")
                        if st.button("Aplicar stock del Excel",disabled=not confirmar,key="stock_excel_apply",type="primary"):
                            aplicar_stock_excel(st.session_state.usuario,plan)
                            st.rerun()
                except Exception as error:
                    st.error(f"No se pudo conciliar el stock: {error}")

        with conectar() as con:
            df_base = pd.read_sql_query("SELECT nombre AS Artículo, talla AS Talla, existencia AS [Stock actual], minimo AS [Mínimo] FROM prendas WHERE activo=1 ORDER BY nombre, CAST(talla AS INTEGER), talla", con)
        df_base["Estado"] = df_base.apply(lambda r: "🔴 Agotado" if r["Stock actual"] <= 0 else ("🟡 Bajo" if r["Stock actual"] <= r["Mínimo"] else "🟢 Suficiente"), axis=1) if not df_base.empty else pd.Series(dtype=str)

        def colorear_fila(fila):
            color = "#dc2626" if fila["Stock actual"] <= 0 else ("#facc15" if fila["Stock actual"] <= fila["Mínimo"] else "#16a34a")
            return [f"background-color: {color}; color: {'#172b3a' if color == '#facc15' else 'white'}; font-weight: 700" if c == "Stock actual" else "background-color: #FFFFFF; color: #102F3B; font-weight: 600" for c in fila.index]

        estilo_inventario_base = (
            df_base.style
            .apply(colorear_fila, axis=1)
            .set_table_styles([
                {
                    "selector": "th",
                    "props": [
                        ("background-color", "#17365D"),
                        ("color", "#FFFFFF"),
                        ("font-weight", "bold"),
                        ("text-align", "center"),
                        ("border", "1px solid #FFFFFF"),
                        ("font-size", "14px"),
                        ("padding", "9px 12px"),
                    ],
                },
                {
                    "selector": "th.col_heading",
                    "props": [
                        ("background-color", "#17365D"),
                        ("color", "#FFFFFF"),
                        ("font-weight", "bold"),
                    ],
                },
            ])
            .set_properties(**{"text-align": "center"}, subset=["Talla", "Stock actual", "Estado"])
        )

        # st.table respeta los estilos CSS del encabezado de pandas Styler;
        # st.dataframe dibuja el encabezado en un canvas y puede ignorar esos estilos.
        st.table(estilo_inventario_base)

        st.download_button(
            "⬇️ Descargar catálogo base en CSV",
            data=df_base.to_csv(index=False).encode("utf-8-sig"),
            file_name="TNG_catalogo_base_uniformes.csv",
            mime="text/csv",
            use_container_width=True,
            key="descargar_catalogo_base",
        )

        total_unidades_base = int(df_base["Stock actual"].sum())
        criticos_base = int((df_base["Stock actual"] <= 0).sum())
        bajos_base = int(((df_base["Stock actual"] > 0) & (df_base["Stock actual"] <= df_base["Mínimo"])).sum())
        suficientes_base = int((df_base["Stock actual"] > df_base["Mínimo"]).sum())
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Referencias", len(df_base))
        k2.metric("Unidades en base", total_unidades_base)
        k3.metric("Stock bajo", bajos_base)
        k4.metric("Stock crítico", criticos_base)

    with pestaña4:
        st.subheader("🆕 Stock de uniformes nuevos")
        st.caption("Referencia histórica del Excel; no es un inventario independiente ni se descuenta de esta tabla.")
        import pandas as pd
        stock_nuevo = [('CAMISOLA BEIGE', '28', 15), ('CAMISOLA BEIGE', '30', 85), ('CAMISOLA BEIGE', '32', 72), ('CAMISOLA BEIGE', '34', 68), ('CAMISOLA BEIGE', '36', 0), ('CAMISOLA BEIGE', '38', 0), ('CAMISOLA BEIGE', '40', 34), ('CAMISOLA BEIGE', '42', 39), ('CAMISOLA BEIGE', '44', 52), ('CAMISOLA BEIGE', '46', 23), ('CAMISOLA BEIGE', '48', 29), ('CAMISOLA BEIGE', '50', 12), ('CAMISOLA BEIGE', '52', 20), ('PANTALON BEIGE', '28', 4), ('PANTALON BEIGE', '30', 2), ('PANTALON BEIGE', '32', 28), ('PANTALON BEIGE', '34', 75), ('PANTALON BEIGE', '36', 35), ('PANTALON BEIGE', '38', 41), ('PANTALON BEIGE', '40', 69), ('PANTALON BEIGE', '42', 42), ('PANTALON BEIGE', '44', 50), ('PANTALON BEIGE', '46', 35), ('PANTALON BEIGE', '48', 64), ('PANTALON BEIGE', '50', 4), ('PANTALON BEIGE', '52', 0), ('CAMISOLA AZUL', '28', 25), ('CAMISOLA AZUL', '30', 37), ('CAMISOLA AZUL', '32', 33), ('CAMISOLA AZUL', '34', 41), ('CAMISOLA AZUL', '36', 34), ('CAMISOLA AZUL', '38', 45), ('CAMISOLA AZUL', '40', 42), ('CAMISOLA AZUL', '42', 43), ('CAMISOLA AZUL', '44', 28), ('CAMISOLA AZUL', '46', 21), ('CAMISOLA AZUL', '48', 25), ('CAMISOLA AZUL', '50', 25), ('PANTALON AZUL', '28', 38), ('PANTALON AZUL', '30', 33), ('PANTALON AZUL', '32', 48), ('PANTALON AZUL', '34', 35), ('PANTALON AZUL', '36', 55), ('PANTALON AZUL', '38', 53), ('PANTALON AZUL', '40', 50), ('PANTALON AZUL', '42', 52), ('PANTALON AZUL', '44', 26), ('PANTALON AZUL', '46', 10), ('PANTALON AZUL', '48', 7), ('PANTALON AZUL', '50', 0), ('OVERALL', '28', 11), ('OVERALL', '30', 13), ('OVERALL', '32', 9), ('OVERALL', '34', 18), ('OVERALL', '36', 17), ('OVERALL', '38', 15), ('OVERALL', '40', 18), ('OVERALL', '42', 20), ('OVERALL', '44', 10), ('OVERALL', '46', 4), ('OVERALL', '48', 4), ('OVERALL', '50', 0), ('BOTAS MR', '22', 10), ('BOTAS MR', '23', 14), ('BOTAS MR', '24', 13), ('BOTAS MR', '25', 41), ('BOTAS MR', '26', 49), ('BOTAS MR', '27', 23), ('BOTAS MR', '28', 31), ('BOTAS MR', '29', 27), ('BOTAS MR', '30', 4), ('BOTAS MR', '31', 13)]
        df_nuevo = pd.DataFrame(stock_nuevo, columns=["Artículo", "Talla", "Stock en Excel"])
        st.dataframe(df_nuevo, hide_index=True, use_container_width=True, height=340)
        c1, c2, c3 = st.columns(3)
        c1.metric("Artículos", df_nuevo["Artículo"].nunique())
        c2.metric("Referencias", len(df_nuevo))
        c3.metric("Unidades del archivo", int(df_nuevo["Stock en Excel"].sum()))
        st.download_button("⬇️ Descargar stock nuevo (CSV)",
                           df_nuevo.to_csv(index=False).encode("utf-8-sig"),
                           file_name="TNG_stock_uniformes_nuevos.csv", mime="text/csv",
                           key="descarga_stock_nuevo")
        st.info("Consulta histórica solamente. Registra entradas y ajustes en el inventario central; este archivo no puede sobrescribir las existencias.")


# ============================================================
# ALMACÉN: ENTRADAS, SALIDAS Y FIRMA
# ============================================================

elif opcion == "🏭 Almacén":

    st.title("🏭 Almacén")
    st.write("Control de entradas, salidas y firma de trabajadores.")

    tab_ent, tab_sal, tab_mov = st.tabs([
        "📥 Entradas",
        "📤 Salidas / Entregas",
        "📋 Movimientos"
    ])

    with tab_ent:
        st.subheader("📥 Entrada de mercancía")
        conexion = conectar(); cursor = conexion.cursor()
        cursor.execute("SELECT id, nombre, talla, existencia FROM prendas WHERE activo = 1 ORDER BY nombre, talla")
        prendas = cursor.fetchall(); conexion.close()

        if not prendas:
            st.warning("⚠️ Primero registra prendas en Inventario.")
        else:
            opciones_prendas = {f"{p[1]} - Talla {p[2]} - Existencia: {p[3]}": p for p in prendas}
            with st.form("form_entrada_almacen"):
                prenda_txt = st.selectbox("Prenda *", list(opciones_prendas.keys()))
                cantidad_ent = st.number_input("Cantidad recibida *", min_value=1, value=1, step=1)
                fecha_ent = st.date_input("Fecha de entrada")
                referencia_ent = st.text_input("Referencia / folio")
                responsable_ent = st.text_input("Responsable de recepción *", value=st.session_state.usuario)
                obs_ent = st.text_area("Observaciones")
                guardar_ent = st.form_submit_button("📥 Registrar entrada", use_container_width=True)
            if guardar_ent:
                prenda = opciones_prendas[prenda_txt]
                if not responsable_ent.strip():
                    st.error("❌ Indica el responsable de recepción.")
                else:
                    conexion = conectar(); cursor = conexion.cursor()
                    try:
                        fecha_hora = f"{fecha_ent} {datetime.now().strftime('%H:%M:%S')}"
                        nueva = prenda[3] + cantidad_ent
                        cursor.execute("UPDATE prendas SET existencia = ? WHERE id = ?", (nueva, prenda[0]))
                        desc = f"Entrada de almacén | Ref: {referencia_ent.strip() or 'Sin referencia'} | {obs_ent.strip()}"
                        cursor.execute("""INSERT INTO movimientos (prenda_id,tipo,cantidad,fecha,usuario,descripcion) VALUES (?, 'ENTRADA', ?, ?, ?, ?)""", (prenda[0], cantidad_ent, fecha_hora, responsable_ent.strip(), desc))
                        conexion.commit()
                        st.success(f"✅ Entrada registrada. Existencia actual: {nueva}.")
                    except Exception as e:
                        conexion.rollback(); st.error(f"❌ Error: {e}")
                    finally: conexion.close()

    with tab_sal:
        st.info("Para registrar una salida con doble firma, abre Dotaciones → Solicitudes a Almacén.")

    with tab_mov:
        st.subheader("📋 Historial de movimientos")
        conexion=conectar(); cursor=conexion.cursor()
        cursor.execute("""SELECT m.id,m.fecha,m.tipo,p.nombre,p.talla,m.cantidad,m.usuario,m.descripcion FROM movimientos m INNER JOIN prendas p ON m.prenda_id=p.id ORDER BY m.fecha DESC""")
        movs=cursor.fetchall(); conexion.close()
        if movs:
            import pandas as pd
            st.dataframe(pd.DataFrame(movs,columns=["Folio","Fecha","Tipo","Prenda","Talla","Cantidad","Usuario","Descripción"]),use_container_width=True,hide_index=True)
        else: st.info("No hay movimientos registrados.")


# ============================================================
# ENTREGAS
# ============================================================
elif opcion == "📦 Entregas":

    st.title("📦 Registro de Entregas de Uniformes")
    st.info("Las nuevas entregas se registran en Dotaciones → Solicitudes a Almacén, con autorización previa y firma del trabajador.")
    st.divider()
    st.subheader("📋 Historial de entregas")
    conexion = conectar(); cursor = conexion.cursor()
    cursor.execute("SELECT DISTINCT talla FROM prendas WHERE activo=1 ORDER BY talla")
    tallas = [x[0] for x in cursor.fetchall() if x[0]]
    cursor.execute("SELECT DISTINCT disciplina FROM empleados WHERE activo=1 AND disciplina IS NOT NULL AND disciplina != '' ORDER BY disciplina")
    disciplinas = [x[0] for x in cursor.fetchall()]
    conexion.close()
    f1,f2,f3=st.columns(3)
    with f1: fecha_f = st.date_input("📅 Fecha", value=None, key="f_fecha")
    with f2: talla_f = st.selectbox("👕 Talla", ["Todas"]+tallas, key="f_talla")
    with f3: disciplina_f = st.selectbox("🎯 Disciplina", ["Todas"]+disciplinas, key="f_disciplina")
    conexion=conectar(); cursor=conexion.cursor()
    q="""SELECT en.id,e.numero_empleado,e.nombre,COALESCE(e.disciplina,''),p.nombre,p.talla,en.cantidad,en.fecha,en.responsable,CASE WHEN en.firma IS NOT NULL AND en.firma!='' THEN 'Sí' ELSE 'No' END FROM entregas en INNER JOIN empleados e ON en.empleado_id=e.id INNER JOIN prendas p ON en.prenda_id=p.id WHERE 1=1"""
    params=[]
    if fecha_f: q += " AND date(en.fecha)=?"; params.append(str(fecha_f))
    if talla_f!="Todas": q += " AND p.talla=?"; params.append(talla_f)
    if disciplina_f!="Todas": q += " AND e.disciplina=?"; params.append(disciplina_f)
    q += " ORDER BY en.fecha DESC"
    cursor.execute(q,params); historial=cursor.fetchall(); conexion.close()
    if historial:
        import pandas as pd
        df=pd.DataFrame(historial,columns=["Folio","Matrícula","Empleado","Disciplina","Prenda","Talla","Cantidad","Fecha","Responsable","Firma"])
        st.metric("📊 Registros encontrados",len(df))
        st.dataframe(df,use_container_width=True,hide_index=True)
    else: st.info("No hay entregas que coincidan con los filtros.")


# ============================================================
# ACUSES Y FIRMAS
# ============================================================

elif opcion == "✍️ Acuses y firmas":

    st.title("✍️ Acuses y firmas")
    st.write("Consulta las entregas y descarga el acuse con la firma del empleado.")

    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT en.id, e.numero_empleado, e.nombre, e.puesto, e.area, e.disciplina,
               p.nombre, p.talla, en.cantidad, en.fecha, en.responsable,
               en.observaciones, en.firma
        FROM entregas en
        INNER JOIN empleados e ON en.empleado_id = e.id
        INNER JOIN prendas p ON en.prenda_id = p.id
        WHERE en.id NOT IN (SELECT d.entrega_id FROM vales_detalle d JOIN vales_grupo g ON g.id=d.grupo_id WHERE d.entrega_id IS NOT NULL AND d.entrega_id != g.folio)
        ORDER BY en.fecha DESC
    """)
    filas = cursor.fetchall()
    conexion.close()

    if not filas:
        st.info("No hay entregas registradas.")
    else:
        opciones_acuse = {f"ENT-{x[0]:06d} | {x[1]} - {x[2]}": x for x in filas}
        seleccion = st.selectbox("Selecciona una entrega", list(opciones_acuse.keys()))
        x = opciones_acuse[seleccion]
        datos = {
            "folio": x[0], "matricula": x[1], "nombre": x[2], "puesto": x[3],
            "area": x[4], "disciplina": x[5], "prenda": x[6], "talla": x[7], "cantidad": x[8],
            "fecha": x[9], "responsable": x[10], "observaciones": x[11], "firma": x[12]
        }
        mostrar_acuse(datos)


# ============================================================
# REPOSICIONES
# ============================================================

elif opcion == "🔄 Reposiciones":

    st.title("🔄 Gestión de Reposiciones")

    conexion = conectar()
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT id, numero_empleado, nombre
        FROM empleados
        WHERE activo = 1
        ORDER BY nombre
    """)

    empleados = cursor.fetchall()

    cursor.execute("""
        SELECT id, nombre, talla, existencia
        FROM prendas
        WHERE activo = 1
        ORDER BY nombre, talla
    """)

    prendas = cursor.fetchall()

    conexion.close()

    if not empleados:

        st.warning("⚠️ Registra empleados primero.")

    elif not prendas:

        st.warning("⚠️ Registra prendas primero.")

    else:

        st.subheader("📝 Nueva solicitud")

        with st.form("form_reposicion"):

            empleados_dict = {
                f"{e[1]} - {e[2]}": e[0]
                for e in empleados
            }

            empleado_texto = st.selectbox(
                "Empleado",
                list(empleados_dict.keys())
            )

            prendas_dict = {
                f"{p[1]} - Talla {p[2]} - "
                f"Disponible: {p[3]}": p[0]
                for p in prendas
            }

            prenda_texto = st.selectbox(
                "Prenda",
                list(prendas_dict.keys())
            )

            cantidad = st.number_input(
                "Cantidad",
                min_value=1,
                value=1,
                step=1
            )

            with conectar() as cm:
                motivos_disponibles = [r[0] for r in cm.execute(
                    "SELECT motivo FROM catalogo_motivos_reposicion WHERE activo=1 ORDER BY motivo")]
            motivo = st.selectbox("Motivo", motivos_disponibles)

            observaciones = st.text_area(
                "Observaciones"
            )

            solicitar = st.form_submit_button(
                "🔄 Solicitar reposición",
                use_container_width=True
            )

            if solicitar:

                empleado_id = empleados_dict[empleado_texto]
                prenda_id = prendas_dict[prenda_texto]

                conexion = conectar()
                cursor = conexion.cursor()

                cursor.execute("""
                    INSERT INTO reposiciones
                    (empleado_id, prenda_id, cantidad, motivo,
                     fecha_solicitud, estado, observaciones)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    empleado_id,
                    prenda_id,
                    cantidad,
                    motivo,
                    ahora(),
                    "Pendiente",
                    observaciones.strip()
                ))

                conexion.commit()
                conexion.close()
                registrar_bitacora("Reposiciones", "Solicitud de reposición", f"Empleado ID: {empleado_id} | Prenda ID: {prenda_id} | Cantidad: {cantidad}")

                st.success(
                    "✅ Solicitud registrada como Pendiente."
                )

        st.divider()

        st.subheader("🟡 Solicitudes pendientes")

        conexion = conectar()
        cursor = conexion.cursor()

        cursor.execute("""
            SELECT
                r.id,
                r.empleado_id,
                r.prenda_id,
                e.numero_empleado,
                e.nombre,
                p.nombre,
                p.talla,
                r.cantidad,
                r.motivo,
                r.fecha_solicitud,
                r.observaciones
            FROM reposiciones r
            INNER JOIN empleados e
                ON r.empleado_id = e.id
            INNER JOIN prendas p
                ON r.prenda_id = p.id
            WHERE r.estado = 'Pendiente'
            ORDER BY r.fecha_solicitud DESC
        """)

        pendientes = cursor.fetchall()
        conexion.close()

        if not pendientes:

            st.info(
                "No existen solicitudes pendientes."
            )

        else:

            for solicitud in pendientes:

                (
                    reposicion_id,
                    empleado_id,
                    prenda_id,
                    numero_empleado,
                    nombre_empleado,
                    nombre_prenda,
                    talla,
                    cantidad,
                    motivo,
                    fecha_solicitud,
                    observaciones
                ) = solicitud

                with st.expander(
                    f"Solicitud #{reposicion_id} - "
                    f"{numero_empleado} - {nombre_empleado}"
                ):

                    st.write(
                        f"**Prenda:** {nombre_prenda}"
                    )

                    st.write(
                        f"**Talla:** {talla}"
                    )

                    st.write(
                        f"**Cantidad:** {cantidad}"
                    )

                    st.write(
                        f"**Motivo:** {motivo}"
                    )

                    st.write(
                        f"**Fecha:** {fecha_solicitud}"
                    )

                    if observaciones:

                        st.write(
                            f"**Observaciones:** {observaciones}"
                        )

                    col1, col2 = st.columns(2)

                    with col1:

                        autorizar = st.button(
                            "✅ Autorizar",
                            key=f"autorizar_{reposicion_id}"
                        )

                    with col2:

                        rechazar = st.button(
                            "❌ Rechazar",
                            key=f"rechazar_{reposicion_id}"
                        )

                    if autorizar:
                        st.warning("Para entregar una reposición con doble firma, crea una solicitud de Almacén con el motivo de reposición. Este registro no descuenta existencias.")

                    if rechazar:

                        conexion = conectar()
                        cursor = conexion.cursor()

                        cursor.execute("""
                            UPDATE reposiciones
                            SET
                                estado = ?,
                                autorizado_por = ?
                            WHERE id = ?
                        """, (
                            "Rechazada",
                            st.session_state.usuario,
                            reposicion_id
                        ))

                        conexion.commit()
                        conexion.close()
                        registrar_bitacora("Reposiciones", "Reposición rechazada", f"Solicitud: {reposicion_id}")

                        st.success(
                            "❌ Solicitud rechazada."
                        )

                        st.rerun()

        st.divider()

        st.subheader("📋 Historial de reposiciones")

        conexion = conectar()
        cursor = conexion.cursor()

        cursor.execute("""
            SELECT
                e.numero_empleado,
                e.nombre,
                p.nombre,
                p.talla,
                r.cantidad,
                r.motivo,
                r.fecha_solicitud,
                r.fecha_entrega,
                r.autorizado_por,
                r.entregado_por,
                r.estado
            FROM reposiciones r
            INNER JOIN empleados e
                ON r.empleado_id = e.id
            INNER JOIN prendas p
                ON r.prenda_id = p.id
            ORDER BY r.fecha_solicitud DESC
        """)

        historial = cursor.fetchall()
        conexion.close()

        if historial:

            import pandas as pd

            df = pd.DataFrame(
                historial,
                columns=[
                    "Matrícula",
                    "Empleado",
                    "Prenda",
                    "Talla",
                    "Cantidad",
                    "Motivo",
                    "Solicitud",
                    "Entrega",
                    "Autorizó",
                    "Entregó",
                    "Estado"
                ]
            )

            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info(
                "No existen reposiciones registradas."
            )


# ============================================================
# MATRIZ DE DOTACIÓN
# ============================================================

elif opcion == "📋 Matriz de Dotación":

    st.title("📋 Matriz de Dotación")

    st.write(
        "Permite definir qué prenda corresponde a cada puesto, "
        "cantidad y frecuencia."
    )

    conexion = conectar()
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT id, nombre, talla
        FROM prendas
        WHERE activo = 1
        ORDER BY nombre, talla
    """)

    prendas = cursor.fetchall()
    conexion.close()

    if not prendas:

        st.warning(
            "⚠️ Registra prendas en Inventario antes "
            "de crear la matriz."
        )

    else:

        with st.form("form_dotacion"):

            puesto = st.selectbox(
                "Puesto *", [""] + opciones_catalogo("puesto"),
                format_func=lambda v: v or "Selecciona un puesto",
                key="puesto_matriz_catalogo"
            )

            tipo_dotacion = st.selectbox(
                "Tipo de trabajador al que aplica *",
                ["Todos", "Sindicalizado", "No sindicalizado", "Base"],
                help="Usa 'Todos' solo si la misma regla aplica a ambos grupos."
            )

            prendas_dict = {
                f"{p[1]} - Talla {p[2]}": p[0]
                for p in prendas
            }

            prenda_texto = st.selectbox(
                "Prenda",
                list(prendas_dict.keys())
            )

            cantidad = st.number_input(
                "Cantidad autorizada",
                min_value=1,
                value=1,
                step=1
            )

            frecuencia = st.selectbox(
                "Frecuencia",
                [
                    "Al ingreso",
                    "Anual",
                    "Semestral",
                    "Según política",
                    "Otro"
                ]
            )

            observaciones = st.text_area(
                "Observaciones"
            )

            guardar = st.form_submit_button(
                "💾 Guardar regla de dotación",
                use_container_width=True
            )

            if guardar:

                if not puesto.strip():

                    st.error(
                        "❌ Indica el puesto."
                    )

                else:

                    conexion = conectar()
                    cursor = conexion.cursor()

                    cursor.execute("""
                        INSERT INTO dotaciones
                        (puesto, prenda_id, cantidad,
                         frecuencia, observaciones, tipo_trabajador)
                        VALUES (?, ?, ?, ?, ?, ?)
                    """, (
                        puesto.strip(),
                        prendas_dict[prenda_texto],
                        cantidad,
                        frecuencia,
                        observaciones.strip(),
                        tipo_dotacion
                    ))

                    conexion.commit()
                    conexion.close()
                    registrar_bitacora("Matriz de Dotación", "Alta de regla", f"Puesto: {puesto.strip()} | Tipo: {tipo_dotacion} | Prenda ID: {prendas_dict[prenda_texto]} | Cantidad: {cantidad} | Frecuencia: {frecuencia}")

                    st.success(
                        "✅ Regla de dotación guardada."
                    )

        st.divider()

        st.subheader("📋 Reglas registradas")

        conexion = conectar()
        cursor = conexion.cursor()

        cursor.execute("""
            SELECT
                d.puesto,
                p.nombre,
                p.talla,
                d.cantidad,
                d.frecuencia,
                d.observaciones,
                COALESCE(d.tipo_trabajador, 'Todos')
            FROM dotaciones d
            INNER JOIN prendas p
                ON d.prenda_id = p.id
            ORDER BY d.puesto, p.nombre
        """)

        datos = cursor.fetchall()
        conexion.close()

        if datos:

            import pandas as pd

            df = pd.DataFrame(
                datos,
                columns=[
                    "Puesto",
                    "Prenda",
                    "Talla",
                    "Cantidad",
                    "Frecuencia",
                    "Observaciones",
                    "Tipo de trabajador"
                ]
            )

            st.dataframe(
                df,
                use_container_width=True,
                hide_index=True
            )

        else:

            st.info(
                "No hay reglas de dotación registradas."
            )


# ============================================================
# FRECUENCIAS
# ============================================================

elif opcion == "📈 Frecuencias":
    st.title("📈 Frecuencias")
    st.write("Analiza cuántas entregas se realizan por mes, disciplina y talla, y consulta las frecuencias definidas en la matriz de dotación.")
    import pandas as pd
    conexion=conectar(); cursor=conexion.cursor()
    cursor.execute("SELECT substr(fecha,1,7),COUNT(*),COALESCE(SUM(cantidad),0) FROM entregas GROUP BY substr(fecha,1,7) ORDER BY substr(fecha,1,7) DESC")
    por_mes=cursor.fetchall()
    cursor.execute("SELECT COALESCE(e.disciplina,'Sin disciplina'),COUNT(*),COALESCE(SUM(en.cantidad),0) FROM entregas en INNER JOIN empleados e ON en.empleado_id=e.id GROUP BY COALESCE(e.disciplina,'Sin disciplina') ORDER BY COUNT(*) DESC")
    por_disc=cursor.fetchall()
    cursor.execute("SELECT p.talla,COUNT(*),COALESCE(SUM(en.cantidad),0) FROM entregas en INNER JOIN prendas p ON en.prenda_id=p.id GROUP BY p.talla ORDER BY COUNT(*) DESC")
    por_talla=cursor.fetchall()
    cursor.execute("SELECT frecuencia,COUNT(*),COALESCE(SUM(cantidad),0) FROM dotaciones GROUP BY frecuencia ORDER BY COUNT(*) DESC")
    por_frec=cursor.fetchall()
    conexion.close()
    a,b,c=st.columns(3)
    with a: st.metric("📦 Entregas",sum(x[1] for x in por_mes))
    with b: st.metric("👕 Unidades",sum(x[2] for x in por_mes))
    with c: st.metric("🎯 Disciplinas",len(por_disc))
    if por_mes:
        st.subheader("📅 Frecuencia por mes")
        st.dataframe(pd.DataFrame(por_mes,columns=["Mes","Entregas","Unidades"]),use_container_width=True,hide_index=True)
    c1,c2=st.columns(2)
    with c1:
        st.subheader("🎯 Frecuencia por disciplina")
        if por_disc: st.dataframe(pd.DataFrame(por_disc,columns=["Disciplina","Entregas","Unidades"]),use_container_width=True,hide_index=True)
        else: st.info("No hay disciplinas registradas.")
    with c2:
        st.subheader("👕 Frecuencia por talla")
        if por_talla: st.dataframe(pd.DataFrame(por_talla,columns=["Talla","Entregas","Unidades"]),use_container_width=True,hide_index=True)
        else: st.info("No hay entregas registradas.")
    st.subheader("🔄 Frecuencias de la Matriz de Dotación")
    if por_frec: st.dataframe(pd.DataFrame(por_frec,columns=["Frecuencia","Reglas","Unidades autorizadas"]),use_container_width=True,hide_index=True)
    else: st.info("No hay frecuencias configuradas en la Matriz de Dotación.")


# ============================================================
# DASHBOARD
# ============================================================
elif opcion == "📊 Dashboard":

    st.markdown("""
    <section class="tng-hero">
      <div class="tng-kicker">PANEL EJECUTIVO</div>
      <h1>Optimización del proceso de dotación, control y trazabilidad de uniformes</h1>
      <p>Visibilidad operativa de trabajadores, existencias, entregas y reposiciones.</p>
    </section>
    """, unsafe_allow_html=True)
    st.subheader("Resumen de operación")
    st.caption("Indicadores consolidados del sistema. La información se obtiene de los registros actuales.")

    conexion = conectar()
    cursor = conexion.cursor()

    # Empleados
    cursor.execute("""
        SELECT COUNT(*)
        FROM empleados
        WHERE activo = 1
    """)
    total_empleados = cursor.fetchone()[0]

    # Prendas
    cursor.execute("""
        SELECT COUNT(*)
        FROM prendas
        WHERE activo = 1
    """)
    total_prendas = cursor.fetchone()[0]

    # Existencias
    cursor.execute("""
        SELECT COALESCE(SUM(existencia), 0)
        FROM prendas
        WHERE activo = 1
    """)
    total_existencias = cursor.fetchone()[0]

    # Entregas
    cursor.execute("""
        SELECT COUNT(*)
        FROM entregas
    """)
    total_entregas = cursor.fetchone()[0]

    # Unidades entregadas
    cursor.execute("""
        SELECT COALESCE(SUM(cantidad), 0)
        FROM entregas
    """)
    unidades_entregadas = cursor.fetchone()[0]

    # Reposiciones
    cursor.execute("""
        SELECT COUNT(*)
        FROM reposiciones
    """)
    total_reposiciones = cursor.fetchone()[0]

    # Pendientes
    cursor.execute("""
        SELECT COUNT(*)
        FROM reposiciones
        WHERE estado = 'Pendiente'
    """)
    pendientes = cursor.fetchone()[0]

    # Rechazadas
    cursor.execute("""
        SELECT COUNT(*)
        FROM reposiciones
        WHERE estado = 'Rechazada'
    """)
    rechazadas = cursor.fetchone()[0]

    # Inventario bajo
    cursor.execute("""
        SELECT COUNT(*)
        FROM prendas
        WHERE activo = 1
        AND existencia <= minimo
    """)
    inventario_bajo = cursor.fetchone()[0]

    # Indicadores de ahorro de papel: se considera 1 hoja evitada por cada entrega digital.
    cursor.execute("SELECT COUNT(*) FROM entregas WHERE firma IS NOT NULL AND firma != ''")
    entregas_digitales = cursor.fetchone()[0]
    hojas_evitadas = entregas_digitales
    porcentaje_digital = (entregas_digitales / total_entregas * 100) if total_entregas else 0

    conexion.close()

    st.subheader("📌 Indicadores principales")

    col1, col2, col3, col4 = st.columns(4)

    with col1:
        st.metric(
            "👥 Empleados",
            total_empleados
        )

    with col2:
        st.metric(
            "👕 Prendas",
            total_prendas
        )

    with col3:
        st.metric(
            "📦 Existencias",
            total_existencias
        )

    with col4:
        st.metric(
            "🚚 Entregas",
            total_entregas
        )

    col5, col6, col7, col8 = st.columns(4)

    with col5:
        st.metric(
            "📦 Unidades entregadas",
            unidades_entregadas
        )

    with col6:
        st.metric(
            "🔄 Reposiciones",
            total_reposiciones
        )

    with col7:
        st.metric(
            "🟡 Pendientes",
            pendientes
        )

    with col8:
        st.metric(
            "⚠️ Inventario bajo",
            inventario_bajo
        )

    st.divider()

    st.subheader("♻️ Control sin papel")
    p1, p2, p3 = st.columns(3)
    with p1:
        st.metric("📄 Hojas evitadas", hojas_evitadas)
    with p2:
        st.metric("✍️ Acuses digitales", entregas_digitales)
    with p3:
        st.metric("♻️ Entregas digitales", f"{porcentaje_digital:.0f}%")
    st.caption("Cálculo estimado: 1 hoja evitada por cada entrega que cuenta con firma digital. El PDF se descarga únicamente cuando sea necesario.")

    st.divider()

    # Alertas
    st.subheader("⚠️ Alertas de inventario")

    conexion = conectar()
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT
            nombre,
            talla,
            existencia,
            minimo
        FROM prendas
        WHERE activo = 1
        AND existencia <= minimo
        ORDER BY existencia ASC
    """)

    alertas = cursor.fetchall()
    conexion.close()

    if alertas:

        for alerta in alertas:

            st.warning(
                f"⚠️ **{alerta[0]} - Talla {alerta[1]}** | "
                f"Existencia: {alerta[2]} | "
                f"Mínimo: {alerta[3]}"
            )

    else:

        st.success(
            "✅ No existen alertas de inventario."
        )

    st.divider()

    # Inventario
    st.subheader("👕 Existencias por prenda")

    conexion = conectar()
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT
            nombre,
            talla,
            existencia,
            minimo
        FROM prendas
        WHERE activo = 1
        ORDER BY nombre, talla
    """)

    inventario = cursor.fetchall()
    conexion.close()

    if inventario:

        import pandas as pd

        df_inventario = pd.DataFrame(
            inventario,
            columns=[
                "Prenda",
                "Talla",
                "Existencia",
                "Mínimo"
            ]
        )

        st.dataframe(
            df_inventario,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "No hay datos de inventario."
        )

    st.divider()

    # Gráfica
    st.subheader("📊 Existencias por prenda")

    conexion = conectar()
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT
            nombre,
            SUM(existencia)
        FROM prendas
        WHERE activo = 1
        GROUP BY nombre
        ORDER BY SUM(existencia) DESC
    """)

    grafica = cursor.fetchall()
    conexion.close()

    if grafica:

        import pandas as pd

        df_grafica = pd.DataFrame(
            grafica,
            columns=[
                "Prenda",
                "Existencia"
            ]
        ).set_index("Prenda")

        st.bar_chart(df_grafica)

    else:

        st.info(
            "No hay datos para mostrar la gráfica."
        )

    st.divider()

    # Últimas entregas
    st.subheader("📦 Últimas entregas")

    conexion = conectar()
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT
            e.numero_empleado,
            e.nombre,
            p.nombre,
            p.talla,
            en.cantidad,
            en.fecha,
            en.responsable
        FROM entregas en
        INNER JOIN empleados e
            ON en.empleado_id = e.id
        INNER JOIN prendas p
            ON en.prenda_id = p.id
        ORDER BY en.fecha DESC
        LIMIT 10
    """)

    ultimas = cursor.fetchall()
    conexion.close()

    if ultimas:

        import pandas as pd

        df_ultimas = pd.DataFrame(
            ultimas,
            columns=[
                "Matrícula",
                "Empleado",
                "Prenda",
                "Talla",
                "Cantidad",
                "Fecha",
                "Responsable"
            ]
        )

        st.dataframe(
            df_ultimas,
            use_container_width=True,
            hide_index=True
        )

    else:

        st.info(
            "Todavía no existen entregas."
        )

    st.divider()

    # KPI simple de entregas con acuse
    conexion = conectar()
    cursor = conexion.cursor()

    cursor.execute("""
        SELECT COUNT(*)
        FROM entregas
    """)
    total = cursor.fetchone()[0]

    cursor.execute("""
        SELECT COUNT(*)
        FROM entregas
        WHERE acuse = 1
    """)
    con_acuse = cursor.fetchone()[0]

    conexion.close()

    if total > 0:

        porcentaje_acuse = (
            con_acuse / total
        ) * 100

        st.metric(
            "📝 Entregas con acuse",
            f"{porcentaje_acuse:.1f}%"
        )

    else:

        st.metric(
            "📝 Entregas con acuse",
            "0%"
        )


# ============================================================
# KARDEX
# ============================================================
elif opcion == "📦 Kardex":

    st.title("📦 Kardex de movimientos")
    st.write("Consulta el historial de entradas, salidas y reposiciones de cada prenda y talla.")

    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT id, nombre, tipo, talla, existencia, minimo
        FROM prendas
        WHERE activo = 1
        ORDER BY nombre, talla
    """)
    prendas_k = cursor.fetchall()
    conexion.close()

    if not prendas_k:
        st.info("No hay prendas registradas.")
    else:
        opciones_k = {f"{p[1]} - Talla {p[3]}": p for p in prendas_k}
        seleccion_k = st.selectbox("Selecciona una prenda", list(opciones_k.keys()), key="kardex_prenda")
        p = opciones_k[seleccion_k]

        conexion = conectar()
        cursor = conexion.cursor()
        cursor.execute("""
            SELECT id, fecha, tipo, cantidad, usuario, descripcion
            FROM movimientos
            WHERE prenda_id = ?
            ORDER BY datetime(fecha) DESC, id DESC
        """, (p[0],))
        movimientos_k = cursor.fetchall()
        conexion.close()

        st.subheader(f"👕 {p[1]} — Talla {p[3]}")
        c1, c2, c3 = st.columns(3)
        c1.metric("Existencia actual", p[4])
        c2.metric("Stock mínimo", p[5])
        c3.metric("Movimientos", len(movimientos_k))

        if movimientos_k:
            # Reconstrucción aproximada del saldo histórico a partir de la existencia actual.
            saldo = p[4]
            filas = []
            for mov in movimientos_k:
                mov_id, fecha, tipo, cantidad, usuario, descripcion = mov
                saldo_despues = saldo
                if tipo == "ENTRADA":
                    saldo_antes = saldo - cantidad
                elif tipo in ("SALIDA", "REPOSICION"):
                    saldo_antes = saldo + cantidad
                else:
                    saldo_antes = saldo
                filas.append([mov_id, fecha, tipo, cantidad, saldo_antes, saldo_despues, usuario, descripcion or ""])
                saldo = saldo_antes

            import pandas as pd
            df_k = pd.DataFrame(filas, columns=["Folio", "Fecha", "Movimiento", "Cantidad", "Existencia antes", "Existencia después", "Usuario", "Descripción"])
            st.dataframe(df_k, use_container_width=True, hide_index=True)

            st.download_button(
                "📥 Descargar Kardex CSV",
                df_k.to_csv(index=False).encode("utf-8-sig"),
                file_name=f"kardex_{p[1]}_{p[3]}.csv".replace(" ", "_"),
                mime="text/csv",
                use_container_width=True
            )
        else:
            st.info("Esta prenda todavía no tiene movimientos registrados.")


# ============================================================
# ALERTAS
# ============================================================
elif opcion == "⚠️ Alertas":

    st.title("⚠️ Alertas de inventario")
    st.write("Identifica existencias iguales o inferiores al stock mínimo configurado.")

    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT id, nombre, tipo, talla, existencia, minimo
        FROM prendas
        WHERE activo = 1
        ORDER BY existencia ASC, nombre, talla
    """)
    alertas_data = cursor.fetchall()
    conexion.close()

    if not alertas_data:
        st.info("No hay prendas registradas.")
    else:
        criticas = [x for x in alertas_data if x[4] <= 0]
        bajas = [x for x in alertas_data if x[4] > 0 and x[4] <= x[5]]
        normales = [x for x in alertas_data if x[4] > x[5]]

        a1, a2, a3 = st.columns(3)
        a1.metric("🔴 Agotadas", len(criticas))
        a2.metric("🟠 Bajo mínimo", len(bajas))
        a3.metric("🟢 En nivel normal", len(normales))

        if criticas:
            st.subheader("🔴 Agotadas")
            import pandas as pd
            st.dataframe(pd.DataFrame(criticas, columns=["ID","Prenda","Tipo","Talla","Existencia","Mínimo"]), use_container_width=True, hide_index=True)

        if bajas:
            st.subheader("🟠 Existencia baja")
            import pandas as pd
            st.dataframe(pd.DataFrame(bajas, columns=["ID","Prenda","Tipo","Talla","Existencia","Mínimo"]), use_container_width=True, hide_index=True)

        if not criticas and not bajas:
            st.success("✅ Todas las prendas se encuentran por encima del stock mínimo configurado.")

        st.caption("Las alertas se calculan con el campo 'Mínimo' de cada prenda; no modifican el inventario.")


# ============================================================
# NUEVAS FUNCIONES DE CONTROL
# ============================================================
elif opcion == "🚦 Semáforo":
    st.title("🚦 Semáforo de inventario")
    st.caption("Control por prenda y talla. Configura el mínimo de cada referencia para recibir avisos preventivos.")
    with conectar() as con:
        filas = con.execute("SELECT nombre,talla,existencia,minimo FROM prendas WHERE activo=1 ORDER BY existencia,nombre,talla").fetchall()
    import pandas as pd
    df = pd.DataFrame(filas, columns=["Prenda","Talla","Existencia","Mínimo"])
    if df.empty:
        st.info("Registra prendas para consultar el semáforo.")
    else:
        df["Estado"] = [semaforo(f[2],f[3]) for f in filas]
        estados = ["🔴 Agotado","🟡 Bajo mínimo","🟢 Disponible"]
        for col, estado in zip(st.columns(3), estados):
            col.metric(estado, int((df["Estado"] == estado).sum()))
        c1,c2 = st.columns(2)
        filtro = c1.selectbox("Estado", ["Todos"]+estados)
        buscar = c2.text_input("Buscar prenda o talla", key="buscar_semaforo_tng")
        vista = df if filtro == "Todos" else df[df["Estado"] == filtro]
        if buscar.strip():
            vista = vista[vista["Prenda"].str.contains(buscar.strip(),case=False,regex=False) | vista["Talla"].astype(str).str.contains(buscar.strip(),case=False,regex=False)]
        colores = {estados[0]:"background-color:#fee2e2;color:#991b1b;font-weight:bold",estados[1]:"background-color:#fef3c7;color:#854d0e;font-weight:bold",estados[2]:"background-color:#dcfce7;color:#166534;font-weight:bold"}
        st.dataframe(vista.style.map(lambda x: colores.get(x,""),subset=["Estado"]),hide_index=True,use_container_width=True)
        pendientes = df[df["Estado"] != estados[2]]
        st.download_button("Descargar alertas de abastecimiento (CSV)",pendientes.to_csv(index=False).encode("utf-8-sig"),file_name="TNG_alertas_stock.csv",mime="text/csv")
    st.caption("Las alertas generales se actualizan cada 60 segundos mientras la aplicación está abierta. No se envían mensajes externos.")

elif opcion == "📅 Próximas dotaciones":
    st.title('📅 Próxima fecha de dotación')
    st.caption('Cálculo orientativo: anual = 12 meses, semestral = 6 meses; al ingreso se revisa hasta la primera entrega. Las políticas especiales requieren revisión manual.')
    con=conectar(); datos=calcular_proximas_dotaciones(con); con.close()
    import pandas as pd
    df=pd.DataFrame(datos)
    if df.empty: st.info('Registra empleados y reglas de Matriz de Dotación para calcular fechas.')
    else:
        matricula=st.text_input('Buscar por matrícula o empleado')
        if matricula: df=df[df['Matrícula'].astype(str).str.contains(matricula,case=False,regex=False)|df['Empleado'].str.contains(matricula,case=False,regex=False)]
        st.dataframe(df,hide_index=True,use_container_width=True)
        st.metric('Dotaciones vencidas o pendientes',int((df['Estado']=='Vencida / pendiente').sum()))

elif opcion == "📉 Pronóstico":
    st.title('📉 Pronóstico de abastecimiento')
    horizonte=st.slider('Horizonte de planeación (días)',30,180,90,30)
    con=conectar(); proximas=calcular_proximas_dotaciones(con)
    inventario=con.execute('SELECT id,nombre,talla,existencia,minimo FROM prendas WHERE activo=1').fetchall()
    pendientes=con.execute("""SELECT prenda_id,COALESCE(SUM(cantidad-cantidad_entregada),0)
        FROM solicitudes_almacen WHERE estado IN ('Pendiente','Preparada','Parcial') GROUP BY prenda_id""").fetchall()
    con.close()
    pend=dict(pendientes); limite=date.today()+timedelta(days=horizonte)
    # Se agrupa por nombre y talla; se cuenta la demanda programada de matriz, no una predicción estadística.
    demanda={}
    for fila in proximas:
        try: vence=date.fromisoformat(fila['Próxima fecha'])
        except ValueError: continue
        if vence<=limite:
            clave=(fila['Prenda'],fila['Talla']); demanda[clave]=demanda.get(clave,0)+fila['Cantidad']
    import pandas as pd
    filas=[]
    for pid,nombre,talla,existencia,minimo in inventario:
        programada=demanda.get((nombre,talla),0); solicitudes=pend.get(pid,0)
        # Una solicitud puede representar la dotación programada: usar el máximo evita sumarlas dos veces.
        necesidad=max(programada,solicitudes)
        filas.append({'Prenda':nombre,'Talla':talla,'Existencia':existencia,'Mínimo':minimo,
            'Demanda matriz':programada,'Solicitudes pendientes':solicitudes,'Necesidad estimada':necesidad,
            'Compra sugerida':max(0,necesidad+minimo-existencia)})
    df=pd.DataFrame(filas)
    if df.empty: st.info('No hay prendas activas.')
    else:
        st.metric('Unidades sugeridas para abastecer',int(df['Compra sugerida'].sum()))
        st.dataframe(df.sort_values('Compra sugerida',ascending=False),hide_index=True,use_container_width=True)
    st.caption('Estimación de planeación, no orden de compra. Se utiliza el mayor valor entre matriz y solicitudes para evitar una posible doble contabilización; validar manualmente necesidades no coincidentes.')

elif opcion == "↩️ Devoluciones":
    st.title('↩️ Devoluciones de uniformes')
    con=conectar()
    empleados=con.execute('SELECT id,numero_empleado,nombre FROM empleados WHERE activo=1 ORDER BY nombre').fetchall()
    prendas=con.execute('SELECT id,nombre,talla FROM prendas WHERE activo=1 ORDER BY nombre,talla').fetchall()
    con.close()
    if not empleados or not prendas: st.info('Se requieren empleados y prendas registradas.')
    else:
        with st.form('registrar_devolucion'):
            empleado=st.selectbox('Trabajador',empleados,format_func=lambda x:f'{x[1]} - {x[2]}')
            prenda=st.selectbox('Prenda devuelta',prendas,format_func=lambda x:f'{x[1]} - {x[2]}')
            cantidad=st.number_input('Cantidad',min_value=1,step=1)
            motivo=st.selectbox('Motivo',['Baja','Cambio de talla','Reposición','Otra causa'])
            condicion=st.selectbox('Condición',['Reutilizable','No reutilizable','Pendiente de revisión'])
            reintegrar=st.checkbox('Reintegrar unidades al inventario disponible',value=False)
            observaciones=st.text_area('Observaciones')
            guardar=st.form_submit_button('Registrar devolución')
        if guardar:
            if reintegrar and condicion!='Reutilizable': st.error('Solo las prendas reutilizables pueden reintegrarse al inventario.')
            else:
                con=conectar()
                try:
                    con.execute('BEGIN IMMEDIATE')
                    con.execute("""INSERT INTO devoluciones (empleado_id,prenda_id,cantidad,fecha,motivo,condicion,reintegrada,usuario,observaciones)
                        VALUES (?,?,?,?,?,?,?,?,?)""",(empleado[0],prenda[0],cantidad,ahora(),motivo,condicion,int(reintegrar),st.session_state.usuario,observaciones.strip()))
                    if reintegrar:
                        con.execute('UPDATE prendas SET existencia=existencia+? WHERE id=?',(cantidad,prenda[0]))
                        con.execute("""INSERT INTO movimientos (prenda_id,tipo,cantidad,fecha,usuario,descripcion)
                            VALUES (?,'ENTRADA',?,?,?,?)""",(prenda[0],cantidad,ahora(),st.session_state.usuario,f'Devolución reutilizable: {motivo}'))
                    con.commit(); registrar_bitacora('Devoluciones','Registro',f'{empleado[1]} | {prenda[1]} | {cantidad} | Reintegrada: {reintegrar}')
                    st.success('Devolución registrada correctamente.'); st.rerun()
                except Exception as exc: con.rollback(); st.error(str(exc))
                finally: con.close()
    con=conectar()
    historial=con.execute("""SELECT d.id,d.fecha,e.numero_empleado,e.nombre,p.nombre,p.talla,d.cantidad,d.motivo,d.condicion,d.reintegrada,d.usuario
        FROM devoluciones d JOIN empleados e ON e.id=d.empleado_id JOIN prendas p ON p.id=d.prenda_id ORDER BY d.id DESC""").fetchall()
    con.close()
    if historial:
        import pandas as pd
        st.dataframe(pd.DataFrame(historial,columns=['Folio','Fecha','Matrícula','Empleado','Prenda','Talla','Cantidad','Motivo','Condición','Reintegrada','Usuario']),hide_index=True,use_container_width=True)


# ============================================================
# REPORTES
# ============================================================
elif opcion == "📑 Reportes":

    st.title("📑 Reportes del sistema")
    st.write("Genera consultas descargables de inventario, entregas y movimientos.")

    import pandas as pd
    from datetime import date

    fecha_inicio = st.date_input("Fecha inicial", value=date.today().replace(day=1), key="rep_inicio")
    fecha_fin = st.date_input("Fecha final", value=date.today(), key="rep_fin")

    if fecha_inicio > fecha_fin:
        st.error("❌ La fecha inicial no puede ser posterior a la fecha final.")
    else:
        inicio_txt = str(fecha_inicio)
        fin_txt = str(fecha_fin) + " 23:59:59"

        conexion = conectar()
        cursor = conexion.cursor()

        cursor.execute("""
            SELECT e.numero_empleado AS Matricula, e.nombre AS Empleado,
                   e.area AS Area, e.puesto AS Puesto,
                   p.nombre AS Prenda, p.talla AS Talla,
                   en.cantidad AS Cantidad, en.fecha AS Fecha,
                   en.responsable AS Responsable
            FROM entregas en
            INNER JOIN empleados e ON en.empleado_id = e.id
            INNER JOIN prendas p ON en.prenda_id = p.id
            WHERE datetime(en.fecha) BETWEEN datetime(?) AND datetime(?)
            ORDER BY datetime(en.fecha) DESC
        """, (inicio_txt, fin_txt))
        entregas_rep = cursor.fetchall()

        cursor.execute("""
            SELECT m.id AS Folio, m.fecha AS Fecha, m.tipo AS Movimiento,
                   p.nombre AS Prenda, p.talla AS Talla, m.cantidad AS Cantidad,
                   m.usuario AS Usuario, m.descripcion AS Descripcion
            FROM movimientos m
            INNER JOIN prendas p ON m.prenda_id = p.id
            WHERE datetime(m.fecha) BETWEEN datetime(?) AND datetime(?)
            ORDER BY datetime(m.fecha) DESC
        """, (inicio_txt, fin_txt))
        movimientos_rep = cursor.fetchall()

        cursor.execute("""
            SELECT nombre AS Prenda, tipo AS Tipo, talla AS Talla,
                   existencia AS Existencia, minimo AS Minimo
            FROM prendas
            WHERE activo = 1
            ORDER BY nombre, talla
        """)
        inventario_rep = cursor.fetchall()
        conexion.close()

        df_ent = pd.DataFrame(entregas_rep, columns=["Matrícula","Empleado","Área","Puesto","Prenda","Talla","Cantidad","Fecha","Responsable"])
        df_mov = pd.DataFrame(movimientos_rep, columns=["Folio","Fecha","Movimiento","Prenda","Talla","Cantidad","Usuario","Descripción"])
        df_inv = pd.DataFrame(inventario_rep, columns=["Prenda","Tipo","Talla","Existencia","Mínimo"])

        t1, t2, t3 = st.tabs(["📦 Entregas", "🔄 Movimientos", "👕 Inventario"])
        with t1:
            st.metric("Entregas en periodo", len(df_ent))
            st.dataframe(df_ent, use_container_width=True, hide_index=True)
            if not df_ent.empty:
                st.download_button("📥 Descargar entregas CSV", df_ent.to_csv(index=False).encode("utf-8-sig"), "reporte_entregas.csv", "text/csv", use_container_width=True)
        with t2:
            st.metric("Movimientos en periodo", len(df_mov))
            st.dataframe(df_mov, use_container_width=True, hide_index=True)
            if not df_mov.empty:
                st.download_button("📥 Descargar movimientos CSV", df_mov.to_csv(index=False).encode("utf-8-sig"), "reporte_movimientos.csv", "text/csv", use_container_width=True)
        with t3:
            st.metric("Prendas activas", len(df_inv))
            st.dataframe(df_inv, use_container_width=True, hide_index=True)
            if not df_inv.empty:
                st.download_button("📥 Descargar inventario CSV", df_inv.to_csv(index=False).encode("utf-8-sig"), "reporte_inventario.csv", "text/csv", use_container_width=True)

        st.divider()
        st.subheader('📥 Reporte consolidado en CSV y PDF')
        hojas={'Entregas':df_ent,'Movimientos':df_mov,'Inventario':df_inv}
        csv_zip = generar_csv_reportes(hojas)
        st.download_button('📥 Descargar reportes CSV (ZIP)', csv_zip, f'reporte_{fecha_inicio}_{fecha_fin}.zip',
            mime='application/zip', use_container_width=True)
        try:
            pdf=generar_pdf_reporte(hojas,fecha_inicio,fecha_fin)
            st.download_button('📕 Descargar resumen PDF',pdf,f'TNG_reporte_{fecha_inicio}_{fecha_fin}.pdf',
                mime='application/pdf',use_container_width=True)
        except ImportError: st.warning('Para PDF instala: pip install reportlab')

        st.divider()
        st.subheader("📊 Resumen del periodo")
        r1, r2, r3, r4 = st.columns(4)
        r1.metric("Entregas", len(df_ent))
        r2.metric("Unidades entregadas", int(df_ent["Cantidad"].sum()) if not df_ent.empty else 0)
        r3.metric("Movimientos", len(df_mov))
        r4.metric("Prendas bajo mínimo", int((df_inv["Existencia"] <= df_inv["Mínimo"]).sum()) if not df_inv.empty else 0)


# ============================================================
# NUEVOS MÓDULOS (migraciones aditivas)
# ============================================================
elif opcion == "🗂️ Expediente y bajas":
    st.title("🗂️ Expediente digital y control de bajas")
    with conectar() as con:
        empleados=con.execute("SELECT id,numero_empleado,nombre,puesto,area,disciplina,tipo_trabajador,talla_camisa,talla_pantalon,fecha_ingreso,activo FROM empleados ORDER BY nombre").fetchall()
    if not empleados: st.info("No hay trabajadores registrados.")
    else:
        filtrado=st.text_input("Buscar por nombre o matrícula",key="exp_buscar").casefold().strip()
        candidatos=[e for e in empleados if filtrado in (e[1]+' '+e[2]).casefold()]
        if not candidatos: st.info("Sin coincidencias.")
        else:
            elegido=st.selectbox("Trabajador",candidatos,format_func=lambda e:f"{e[1]} — {e[2]} ({'Activo' if e[-1] else 'Inactivo'})")
            eid,mat,nombre,puesto,area,disc,tipo,cam,pant,ingreso,activo=elegido
            st.write({"Matrícula":mat,"Nombre":nombre,"Puesto":puesto,"Área":area,"Disciplina":disc,"Tipo":tipo,"Camisola":cam,"Pantalón":pant,"Ingreso":ingreso,"Estado":"Activo" if activo else "Inactivo"})
            with conectar() as con:
                for titulo,sql in [
                    ('Entregas',"SELECT e.fecha,p.nombre,p.talla,e.cantidad,e.responsable FROM entregas e JOIN prendas p ON p.id=e.prenda_id WHERE e.empleado_id=? ORDER BY e.fecha DESC"),
                    ('Solicitudes',"SELECT s.fecha_solicitud,p.nombre,p.talla,s.cantidad,s.estado FROM solicitudes_almacen s JOIN prendas p ON p.id=s.prenda_id WHERE s.empleado_id=? ORDER BY s.fecha_solicitud DESC"),
                    ('Reposiciones',"SELECT r.fecha_solicitud,p.nombre,p.talla,r.cantidad,r.motivo,r.estado FROM reposiciones r JOIN prendas p ON p.id=r.prenda_id WHERE r.empleado_id=? ORDER BY r.fecha_solicitud DESC"),
                    ('Devoluciones',"SELECT d.fecha,p.nombre,p.talla,d.cantidad,d.motivo FROM devoluciones d JOIN prendas p ON p.id=d.prenda_id WHERE d.empleado_id=? ORDER BY d.fecha DESC"),
                    ('Cambios de talla',"SELECT fecha,campo,anterior,nueva,motivo,usuario FROM cambios_talla WHERE empleado_id=? ORDER BY fecha DESC")]:
                    with st.expander(titulo):
                        st.dataframe(con.execute(sql,(eid,)).fetchall(),use_container_width=True)
            if activo:
                with st.form('baja_form'):
                    motivo_baja=st.text_area('Motivo de baja *')
                    confirmar=st.checkbox('Confirmo la baja del trabajador')
                    if st.form_submit_button('Registrar baja'):
                        if not motivo_baja.strip() or not confirmar: st.error('Indica el motivo y confirma la baja.')
                        else:
                            with conectar() as con:
                                con.execute('UPDATE empleados SET activo=0 WHERE id=? AND activo=1',(eid,))
                                con.execute('INSERT INTO bajas_trabajadores(empleado_id,fecha,motivo,usuario) VALUES(?,?,?,?)',(eid,ahora(),motivo_baja.strip(),st.session_state.usuario))
                            registrar_bitacora('Empleados','Baja',f'Matrícula {mat}: {motivo_baja.strip()}')
                            st.success('Trabajador desactivado; se conserva su historial.');st.rerun()
            else: st.info('Trabajador inactivo. Su expediente histórico permanece disponible.')

elif opcion == "📏 Cambios de talla":
    st.title('📏 Historial de cambios de talla')
    with conectar() as con:
        trabajadores=con.execute('SELECT id,numero_empleado,nombre,talla_camisa,talla_pantalon FROM empleados WHERE activo=1 ORDER BY nombre').fetchall()
    if trabajadores:
        with st.form('cambio_talla'):
            e=st.selectbox('Trabajador',trabajadores,format_func=lambda r:f'{r[1]} — {r[2]}')
            campo=st.selectbox('Prenda',['talla_camisa','talla_pantalon'],format_func=lambda c:'Camisola' if c=='talla_camisa' else 'Pantalón')
            nueva=st.selectbox('Nueva talla',[str(n) for n in range(28,53,2)])
            motivo=st.text_input('Motivo *')
            if st.form_submit_button('Guardar cambio'):
                anterior=e[3] if campo=='talla_camisa' else e[4]
                if not motivo.strip(): st.error('El motivo es obligatorio.')
                elif anterior==nueva: st.info('La talla seleccionada es igual a la actual.')
                else:
                    with conectar() as con:
                        con.execute(f'UPDATE empleados SET {campo}=? WHERE id=?',(nueva,e[0]))
                        con.execute('INSERT INTO cambios_talla(empleado_id,campo,anterior,nueva,motivo,fecha,usuario) VALUES(?,?,?,?,?,?,?)',(e[0],campo,anterior,nueva,motivo.strip(),ahora(),st.session_state.usuario))
                    registrar_bitacora('Empleados','Cambio de talla',f'{e[1]} {campo}: {anterior} -> {nueva}')
                    st.success('Cambio guardado.');st.rerun()
    else: st.info('No hay trabajadores activos.')

elif opcion == "⚙️ Motivos de reposición":
    st.title('⚙️ Catálogo de motivos de reposición')
    with conectar() as con:
        filas=con.execute('SELECT id,motivo,activo FROM catalogo_motivos_reposicion ORDER BY motivo').fetchall()
    st.dataframe([{'ID':i,'Motivo':m,'Activo':bool(a)} for i,m,a in filas],hide_index=True,use_container_width=True)
    with st.form('nuevo_motivo'):
        nombre=st.text_input('Nuevo motivo *')
        if st.form_submit_button('Agregar motivo'):
            if not nombre.strip(): st.error('Escribe un motivo.')
            else:
                try:
                    with conectar() as con: con.execute('INSERT INTO catalogo_motivos_reposicion(motivo) VALUES(?)',(nombre.strip(),))
                    registrar_bitacora('Reposiciones','Nuevo motivo',nombre.strip());st.rerun()
                except sqlite3.IntegrityError: st.error('Ese motivo ya existe.')
    if filas:
        seleccionado=st.selectbox('Activar/desactivar motivo',filas,format_func=lambda r:f'{r[1]} — {"Activo" if r[2] else "Inactivo"}')
        if st.button('Cambiar estado'):
            with conectar() as con: con.execute('UPDATE catalogo_motivos_reposicion SET activo=? WHERE id=?',(0 if seleccionado[2] else 1,seleccionado[0]))
            registrar_bitacora('Reposiciones','Estado motivo',seleccionado[1]);st.rerun()

elif opcion == "💾 Respaldos":
    st.title('💾 Respaldo de la base de datos')
    st.info('Se genera un respaldo diario en la carpeta respaldos_tng, junto a la base de datos. Mantén también copias en una ubicación segura distinta.')
    if st.button('Crear respaldo ahora'):
        destino=Path(DB_NAME).resolve().parent/'respaldos_tng';destino.mkdir(exist_ok=True)
        ruta=destino/('tng_uniformes_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'.db')
        with conectar() as origen, sqlite3.connect(str(ruta)) as copia: origen.backup(copia)
        st.success(f'Respaldo creado: {ruta.name}')
        registrar_bitacora('Respaldos','Respaldo manual',ruta.name)
    ruta=respaldo_automatico()
    st.caption(f'Respaldo diario: {ruta.name}')
    st.download_button('Descargar respaldo diario',data=ruta.read_bytes(),file_name=ruta.name,mime='application/octet-stream')

elif opcion == "🔔 Notificaciones":
    st.title('🔔 Centro de notificaciones')
    with conectar() as con:
        bajas=con.execute('SELECT nombre,talla,existencia,minimo FROM prendas WHERE activo=1 AND existencia<=minimo ORDER BY existencia').fetchall()
        solicitudes=con.execute("SELECT estado,COUNT(*) FROM solicitudes_almacen WHERE estado NOT IN ('Entregada','Rechazada','Cancelada') GROUP BY estado").fetchall()
        proximas=calcular_proximas_dotaciones(con)
    st.subheader('Existencias bajas')
    if bajas: st.dataframe([{'Prenda':n,'Talla':t,'Existencia':e,'Mínimo':m} for n,t,e,m in bajas],hide_index=True,use_container_width=True)
    else: st.success('Sin alertas de inventario bajo.')
    st.subheader('Solicitudes abiertas')
    st.write(dict(solicitudes) if solicitudes else 'No hay solicitudes abiertas.')
    st.subheader('Dotaciones vencidas o próximas en 30 días')
    limite=date.today()+timedelta(days=30)
    alertas=[r for r in proximas if r['Próxima fecha']!='Por definir' and r['Próxima fecha']<=limite.isoformat()]
    if alertas:
        st.dataframe(alertas, use_container_width=True, hide_index=True)
    else:
        st.success('Sin dotaciones próximas identificadas.')

elif opcion == "📊 Indicadores KPI":
    st.title('📊 Indicadores de gestión')
    with conectar() as con:
        activos=con.execute('SELECT COUNT(*) FROM empleados WHERE activo=1').fetchone()[0]
        prendas=con.execute('SELECT COUNT(*) FROM prendas WHERE activo=1').fetchone()[0]
        bajas=con.execute('SELECT COUNT(*) FROM prendas WHERE activo=1 AND existencia<=minimo').fetchone()[0]
        pendientes=con.execute("SELECT COUNT(*) FROM solicitudes_almacen WHERE estado NOT IN ('Entregada','Rechazada','Cancelada')").fetchone()[0]
        entregadas=con.execute('SELECT COALESCE(SUM(cantidad),0) FROM entregas').fetchone()[0]
        total=con.execute('SELECT COUNT(*) FROM solicitudes_almacen').fetchone()[0]
        completas=con.execute("SELECT COUNT(*) FROM solicitudes_almacen WHERE estado='Entregada'").fetchone()[0]
    c1,c2,c3=st.columns(3)
    c1.metric('Trabajadores activos',activos);c2.metric('Prendas en catálogo',prendas);c3.metric('Prendas con alerta',bajas)
    c4,c5,c6=st.columns(3)
    c4.metric('Solicitudes abiertas',pendientes);c5.metric('Unidades entregadas (histórico)',entregadas);c6.metric('Solicitudes completadas',f'{completas}/{total}')
    st.metric('Porcentaje de solicitudes completadas',f'{(100*completas/total):.1f}%' if total else 'Sin datos')
    st.caption('Los KPI se calculan a partir de los registros de la base de datos; no son valores simulados.')

# ============================================================
# BITÁCORA
# ============================================================
elif opcion == "📝 Bitácora":

    st.title("📝 Bitácora de acciones")
    st.write("Historial de acciones importantes realizadas dentro del sistema.")

    conexion = conectar()
    cursor = conexion.cursor()
    cursor.execute("""
        SELECT id, fecha, usuario, rol, modulo, accion, detalle
        FROM bitacora
        ORDER BY datetime(fecha) DESC, id DESC
        LIMIT 1000
    """)
    bitacora_data = cursor.fetchall()
    conexion.close()

    import pandas as pd
    df_b = pd.DataFrame(bitacora_data, columns=["Folio","Fecha","Usuario","Rol","Módulo","Acción","Detalle"])

    if df_b.empty:
        st.info("Todavía no hay acciones registradas en la bitácora.")
    else:
        usuarios = ["Todos"] + sorted(df_b["Usuario"].dropna().unique().tolist())
        modulos = ["Todos"] + sorted(df_b["Módulo"].dropna().unique().tolist())
        c1, c2 = st.columns(2)
        with c1:
            filtro_usuario = st.selectbox("Usuario", usuarios, key="bit_usuario")
        with c2:
            filtro_modulo = st.selectbox("Módulo", modulos, key="bit_modulo")

        vista = df_b.copy()
        if filtro_usuario != "Todos":
            vista = vista[vista["Usuario"] == filtro_usuario]
        if filtro_modulo != "Todos":
            vista = vista[vista["Módulo"] == filtro_modulo]

        st.metric("Acciones encontradas", len(vista))
        st.dataframe(vista, use_container_width=True, hide_index=True)
        st.download_button("📥 Descargar bitácora CSV", vista.to_csv(index=False).encode("utf-8-sig"), "bitacora.csv", "text/csv", use_container_width=True)
