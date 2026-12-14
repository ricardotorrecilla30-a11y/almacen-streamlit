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

# La firma no debe impedir que toda la aplicación arranque si falta el frontend.
# La carpeta firma_component/index.html debe subirse completa a GitHub.
_SIGNATURE_FRONTEND = Path(__file__).resolve().parent / "firma_component"
_signature_pad = None
