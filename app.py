"""Reporte web del caso Recuperación de residuos."""
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

ARCHIVO = Path(__file__).parent / "datos" / "datos_limpios.csv"
UMBRAL = 40
MESES = {1: "Ene", 2: "Feb", 3: "Mar", 4: "Abr", 5: "May", 6: "Jun"}
# Cada sector conserva su color aunque cambien los filtros.
COLORES = alt.Scale(domain=["Centro", "Norte", "Sur"], range=["#2a78d6", "#eb6834", "#1baf7a"])

st.set_page_config(page_title="Recuperación de residuos", page_icon="♻️", layout="wide")
st.markdown(
    """
    <style>
      .portada {background: linear-gradient(120deg, #12553a, #1f7a4d); border-radius: 16px;
                padding: 28px 32px; margin-bottom: 8px;}
      .portada h1 {color: #ffffff; margin: 0; padding: 0; font-size: 2.1rem;}
      .portada p {color: #dcefe3; margin: 6px 0 0;}
      [data-testid="stMetric"] {background: #ffffff; border-radius: 14px;}
    </style>
    <div class="portada">
      <h1>♻️ Recuperación de residuos</h1>
      <p>¿Qué sector recuperó más kilos y qué material aportó más? ·
         Datos ficticios, enero a junio de 2026</p>
    </div>
    """,
    unsafe_allow_html=True,
)


@st.cache_data
def cargar(modificado: float) -> pd.DataFrame:
    return pd.read_csv(ARCHIVO, parse_dates=["fecha"])


def numero(valor: float) -> str:
    """Formato en español: 6.229,4"""
    return f"{valor:,.1f}".translate(str.maketrans(",.", ".,"))


datos = cargar(ARCHIVO.stat().st_mtime)
inicio, fin = datos["fecha"].min().date(), datos["fecha"].max().date()
sectores = sorted(datos["sector"].unique())
materiales = sorted(datos["material"].unique())

st.sidebar.header("Filtros")
rango = st.sidebar.date_input(
    "Rango de fechas", (inicio, fin), min_value=inicio, max_value=fin, format="DD/MM/YYYY"
)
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

por_sector = (
    filtrado.groupby("sector", as_index=False)["kilos_recuperados"].sum()
    .sort_values("kilos_recuperados", ascending=False)
)
por_sector["etiqueta"] = por_sector["kilos_recuperados"].map(lambda v: f"{numero(v)} kg")
lider = por_sector.iloc[0]
materiales_lider = filtrado[filtrado["sector"] == lider["sector"]].groupby("material")["kilos_recuperados"].sum()

c1, c2 = st.columns(2)  # dos por fila para que las cifras no se corten
c3, c4 = st.columns(2)
c1.metric("Kilos recuperados", f"{numero(filtrado['kilos_recuperados'].sum())} kg", border=True)
c2.metric("Recolecciones", len(filtrado), border=True)
c3.metric(
    f"Con {UMBRAL} kg o más",
    f"{(filtrado['kilos_recuperados'] >= UMBRAL).sum()} de {len(filtrado)}",
    border=True,
)
c4.metric("Sector con más kilos", lider["sector"], border=True)

st.success(
    f"**{lider['sector']}** suma {lider['etiqueta']} con los filtros actuales. "
    f"Su material principal es **{materiales_lider.idxmax()}**, "
    f"con {numero(materiales_lider.max())} kg."
)

resumen, detalle_tab = st.tabs(["📊 Resumen", "📋 Recolecciones y descargas"])

with resumen:
    izquierda, derecha = st.columns([2, 3], gap="large")

    with izquierda:
        st.subheader("Total por sector")
        base = alt.Chart(por_sector).encode(
            y=alt.Y("sector:N", sort=None, title=None),
            x=alt.X(
                "kilos_recuperados:Q", title="Kilos",
                scale=alt.Scale(domain=[0, float(lider["kilos_recuperados"]) * 1.6 or 1]),
            ),
            tooltip=[alt.Tooltip("sector:N", title="Sector"), alt.Tooltip("etiqueta:N", title="Total")],
        )
        barras = base.mark_bar(size=28, cornerRadiusEnd=4).encode(
            color=alt.Color("sector:N", scale=COLORES, legend=None)
        )
        textos = base.mark_text(align="left", dx=6, color="#16261d").encode(text="etiqueta:N")
        st.altair_chart((barras + textos).properties(height=300), width="stretch")

    with derecha:
        st.subheader("Kilos por mes y sector")
        mensual = (
            filtrado.assign(numero_mes=filtrado["fecha"].dt.month)
            .groupby(["numero_mes", "sector"], as_index=False)["kilos_recuperados"].sum()
        )
        mensual["mes"] = mensual["numero_mes"].map(MESES)
        grafico = (
            alt.Chart(mensual)
            .mark_bar(cornerRadiusEnd=4)
            .encode(
                x=alt.X("mes:N", sort=list(MESES.values()), title=None, axis=alt.Axis(labelAngle=0)),
                xOffset=alt.XOffset("sector:N", scale=alt.Scale(paddingInner=0.1)),
                y=alt.Y("kilos_recuperados:Q", title="Kilos"),
                color=alt.Color("sector:N", scale=COLORES, legend=alt.Legend(orient="top", title=None)),
                tooltip=[
                    alt.Tooltip("mes:N", title="Mes"),
                    alt.Tooltip("sector:N", title="Sector"),
                    alt.Tooltip("kilos_recuperados:Q", title="Kilos", format=".1f"),
                ],
            )
            .properties(height=300)
        )
        st.altair_chart(grafico, width="stretch")

    st.subheader("Kilos por sector y material")
    st.dataframe(
        filtrado.pivot_table(
            index="sector", columns="material", values="kilos_recuperados",
            aggfunc="sum", fill_value=0, margins=True, margins_name="Total",
        ).style.format(numero),
        width="stretch",
    )

with detalle_tab:
    st.subheader("Recolecciones filtradas")
    detalle = filtrado[["id", "fecha", "sector", "material", "kilos_recuperados"]].assign(
        fecha=filtrado["fecha"].dt.strftime("%Y-%m-%d")
    )
    st.dataframe(detalle, hide_index=True, width="stretch")

    html = '<!doctype html><meta charset="utf-8"><title>Resultado filtrado</title>' + detalle.to_html(index=False)
    col_html, col_json = st.columns(2)
    col_html.download_button(
        "⬇️ Descargar HTML", html, "resultado_filtrado.html", "text/html", width="stretch"
    )
    col_json.download_button(
        "⬇️ Descargar JSON",
        detalle.to_json(orient="records", force_ascii=False, indent=2),
        "resultado_filtrado.json",
        "application/json",
        width="stretch",
    )
