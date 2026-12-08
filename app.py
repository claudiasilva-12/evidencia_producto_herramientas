import streamlit as st
import requests
import pandas as pd
import matplotlib.pyplot as plt

st.set_page_config(page_title="Asteroides Cercanos a la Tierra", layout="wide")

# Paleta oficial del curso
GRIS = "#B9C3D1"
AZUL = "#1C4C9A"
NARANJA = "#E69F00"
CIAN = "#56B4E9"
VERDE = "#009E73"

# 1. Validar que exista el token
try:
    TOKEN = st.secrets["mi_token"]
    if not TOKEN or TOKEN == "AQUI_VA_TU_TOKEN":
        st.error("Configura tu llave real de la NASA en .streamlit/secrets.toml.")
        st.stop()
except Exception:
    st.error("No se encontró el archivo .streamlit/secrets.toml o la clave 'mi_token'.")
    st.stop()


# 2. Consulta a la API con caché (12 páginas x 20 asteroides = 240 registros)
@st.cache_data(ttl=3600)
def cargar_asteroides(api_key: str) -> pd.DataFrame:
    registros = []
    for page in range(12):
        url = f"https://api.nasa.gov/neo/rest/v1/neo/browse?page={page}&size=20&api_key={api_key}"
        resp = requests.get(url, timeout=15)
        resp.raise_for_status()
        data = resp.json()

        for obj in data.get("near_earth_objects", []):
            diam = obj.get("estimated_diameter", {}).get("meters", {})
            orbital = obj.get("orbital_data", {})
            clase = orbital.get("orbit_class", {}).get("orbit_class_type", "Desconocida")
            fecha_obs = orbital.get("first_observation_date")

            registros.append({
                "nombre": obj.get("name", "Sin nombre"),
                "diametro_min_m": diam.get("estimated_diameter_min"),
                "diametro_max_m": diam.get("estimated_diameter_max"),
                "magnitud_h": obj.get("absolute_magnitude_h"),
                "peligroso": "Potencialmente peligroso" if obj.get("is_potentially_hazardous_asteroid") else "No peligroso",
                "clase_orbital": clase,
                "anio_descubrimiento": pd.to_datetime(fecha_obs, errors="coerce").year if fecha_obs else None,
            })

    df = pd.DataFrame(registros).dropna(subset=["diametro_max_m", "magnitud_h", "anio_descubrimiento"])
    df["anio_descubrimiento"] = df["anio_descubrimiento"].astype(int)
    return df


try:
    with st.spinner("Consultando catálogo de asteroides de la NASA..."):
        df_raw = cargar_asteroides(TOKEN)
except requests.exceptions.RequestException as e:
    st.error(f"Error al conectar con la API de la NASA: {e}")
    st.stop()

# 3. Barra lateral con controles funcionales
st.sidebar.header("Filtros de exploración")

clases_disponibles = sorted(df_raw["clase_orbital"].unique().tolist())
clases_sel = st.sidebar.multiselect(
    "Clasificación orbital",
    options=clases_disponibles,
    default=clases_disponibles,
)

diam_max_limite = float(df_raw["diametro_max_m"].max())
rango_diametro = st.sidebar.slider(
    "Diámetro máximo estimado (metros)",
    min_value=0.0,
    max_value=diam_max_limite,
    value=(0.0, diam_max_limite),
)

df = df_raw[
    (df_raw["clase_orbital"].isin(clases_sel))
    & (df_raw["diametro_max_m"].between(rango_diametro[0], rango_diametro[1]))
]

if df.empty:
    st.warning("No hay asteroides que coincidan con los filtros seleccionados. Ajusta la barra lateral.")
    st.stop()

# 4. Encabezado e indicadores principales (st.metric)
st.title("Monitoreo de Asteroides Cercanos a la Tierra (NASA NeoWs)")
st.caption(f"Mostrando {len(df)} de {len(df_raw)} asteroides catalogados.")

col1, col2, col3 = st.columns(3)
col1.metric("Asteroides filtrados", f"{len(df):,}")
col2.metric("Diámetro máximo promedio", f"{df['diametro_max_m'].mean():,.1f} m")
pct_peligrosos = (df["peligroso"] == "Potencialmente peligroso").mean() * 100
col3.metric("Potencialmente peligrosos", f"{pct_peligrosos:.1f} %")

st.divider()

# 5. Cuatro gráficas (Distribución, Comparación, Relación, Evolución)
fila1_col1, fila1_col2 = st.columns(2)

# Gráfica 1: Distribución
with fila1_col1:
    fig1, ax1 = plt.subplots(figsize=(6, 4))
    mediana_d = df["diametro_max_m"].median()
    ax1.hist(df["diametro_max_m"], bins=25, color=GRIS, edgecolor="white")
    ax1.axvline(mediana_d, color=AZUL, linestyle="--", linewidth=2, label=f"Mediana: {mediana_d:,.0f} m")
    ax1.set_title("La mayoría de los asteroides mide menos de 1,000 metros", fontsize=11, fontweight="bold")
    ax1.set_xlabel("Diámetro máximo estimado (metros)")
    ax1.set_ylabel("Cantidad de asteroides (unidades)")
    ax1.legend(frameon=False)
    st.pyplot(fig1)

# Gráfica 2: Comparación
with fila1_col2:
    fig2, ax2 = plt.subplots(figsize=(6, 4))
    conteo_clase = df["clase_orbital"].value_counts().sort_values(ascending=True)
    colores_barras = [AZUL if i == len(conteo_clase) - 1 else GRIS for i in range(len(conteo_clase))]
    ax2.barh(conteo_clase.index, conteo_clase.values, color=colores_barras)
    ax2.set_title(f"La órbita {conteo_clase.index[-1]} concentra la mayor cantidad de objetos", fontsize=11, fontweight="bold")
    ax2.set_xlabel("Cantidad de asteroides (unidades)")
    ax2.set_ylabel("Clasificación orbital")
    st.pyplot(fig2)

fila2_col1, fila2_col2 = st.columns(2)

# Gráfica 3: Relación
with fila2_col1:
    fig3, ax3 = plt.subplots(figsize=(6, 4))
    no_pel = df[df["peligroso"] == "No peligroso"]
    pel = df[df["peligroso"] == "Potencialmente peligroso"]
    ax3.scatter(no_pel["magnitud_h"], no_pel["diametro_max_m"], color=GRIS, alpha=0.7, label="No peligroso")
    ax3.scatter(pel["magnitud_h"], pel["diametro_max_m"], color=NARANJA, alpha=0.85, label="Potencialmente peligroso")
    ax3.set_title("A menor magnitud absoluta (más brillo), mayor tamaño del asteroide", fontsize=11, fontweight="bold")
    ax3.set_xlabel("Magnitud absoluta H (unidades mag)")
    ax3.set_ylabel("Diámetro máximo estimado (metros)")
    ax3.legend(frameon=False)
    st.pyplot(fig3)

# Gráfica 4: Evolución
with fila2_col2:
    fig4, ax4 = plt.subplots(figsize=(6, 4))
    por_anio = df.groupby("anio_descubrimiento").size().sort_index()
    ax4.plot(por_anio.index, por_anio.values, color=AZUL, marker="o", linewidth=2)
    ax4.set_title("Los descubrimientos se aceleraron a partir de la década de 1990", fontsize=11, fontweight="bold")
    ax4.set_xlabel("Año de primera observación (año)")
    ax4.set_ylabel("Asteroides registrados (unidades)")
    st.pyplot(fig4)