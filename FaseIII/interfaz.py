"""Interfaz de demostración conectada al servicio local de VidaSegura."""

import json
import os
from urllib.error import URLError

import streamlit as st

from pipeline import solicitar

base = os.environ.get("VIDASEGURA_API", "http://127.0.0.1:8003")
st.title("VidaSegura ES V3")
try:
    codigo, salud = solicitar(base, "/salud")
    if codigo != 200 or salud.get("estado") != "listo":
        st.error("El servicio de clasificación no está disponible.")
        st.stop()
    st.caption(f"Revisión {salud['revision']} · Modelo {salud['modelo_version']}")
    with st.form("clasificacion"):
        texto = st.text_area("Consulta sobre seguros de vida", max_chars=1000)
        enviar = st.form_submit_button("Clasificar")
    if enviar:
        cuerpo = json.dumps({"texto": texto}).encode()
        codigo, resultado = solicitar(base, "/clasificar", cuerpo)
        if codigo != 200:
            st.error(resultado.get("error", "La consulta no pudo procesarse."))
        elif resultado["categoria"] is None:
            st.info("No se identificó una categoría para esta consulta.")
        else:
            st.success(resultado["categoria"])
except URLError:
    st.error("El servicio de clasificación no está disponible.")
