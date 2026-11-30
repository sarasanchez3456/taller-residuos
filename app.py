"""Reporte web del caso Recuperación de residuos."""
from pathlib import Path

import pandas as pd
import streamlit as st

ARCHIVO = Path(__file__).parent / "datos" / "datos_limpios.csv"

st.set_page_config(page_title="Recuperación de residuos", layout="wide")
st.title("Recuperación de residuos")
st.caption("Datos ficticios · recolecciones de enero a junio de 2026")


@st.cache_data
def cargar(modificado: float) -> pd.DataFrame:
    return pd.read_csv(ARCHIVO, parse_dates=["fecha"])


datos = cargar(ARCHIVO.stat().st_mtime)
inicio, fin = datos["fecha"].min().date(), datos["fecha"].max().date()
sectores = sorted(datos["sector"].unique())
materiales = sorted(datos["material"].unique())

st.sidebar.header("Filtros")
rango = st.sidebar.date_input("Rango de fechas", (inicio, fin), min_value=inicio, max_value=fin)
sel_sectores = st.sidebar.multiselect("Sector", sectores, default=sectores)
sel_materiales = st.sidebar.multiselect("Material", materiales, default=materiales)

if len(rango) != 2:
    st.info("Selecciona la fecha inicial y la fecha final.")
    st.stop()

filtrado = datos[
    datos["fecha"].between(pd.Timestamp(rango[0]), pd.Timestamp(rango[1]))
    & datos["sector"].isin(sel_sectores)
    & datos["material"].isin(sel_materiales)
]

if filtrado.empty:
    st.warning("No hay recolecciones con esos filtros.")
    st.stop()

total, cantidad, sobre = st.columns(3)
total.metric("Kilos recuperados", f"{filtrado['kilos_recuperados'].sum():,.1f} kg")
cantidad.metric("Recolecciones", len(filtrado))
sobre.metric("Con 40 kg o más", f"{(filtrado['kilos_recuperados'] >= 40).sum()} de {len(filtrado)}")

st.subheader("Kilos por mes y sector")
mensual = filtrado.assign(mes=filtrado["fecha"].dt.strftime("%Y-%m")).pivot_table(
    index="mes", columns="sector", values="kilos_recuperados", aggfunc="sum", fill_value=0
)
st.bar_chart(mensual, x_label="Mes", y_label="Kilos", stack=False)

st.subheader("Kilos por sector y material")
st.dataframe(
    filtrado.pivot_table(
        index="sector", columns="material", values="kilos_recuperados",
        aggfunc="sum", fill_value=0, margins=True, margins_name="Total",
    ).round(1),
    width="stretch",
)

st.subheader("Recolecciones filtradas")
detalle = filtrado[["id", "fecha", "sector", "material", "kilos_recuperados"]].assign(
    fecha=filtrado["fecha"].dt.strftime("%Y-%m-%d")
)
st.dataframe(detalle, hide_index=True, width="stretch")

html = '<!doctype html><meta charset="utf-8"><title>Resultado filtrado</title>' + detalle.to_html(index=False)
col_html, col_json = st.columns(2)
col_html.download_button("Descargar HTML", html, "resultado_filtrado.html", "text/html")
col_json.download_button(
    "Descargar JSON",
    detalle.to_json(orient="records", force_ascii=False, indent=2),
    "resultado_filtrado.json",
    "application/json",
)
