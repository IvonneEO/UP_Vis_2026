import streamlit as st
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from statsbombpy import sb
from mplsoccer import Pitch


st.set_page_config(
    page_title="StatsBomb World Cup 2022",
    page_icon="⚽",
    layout="wide"
)

st.title("⚽ Análisis de pases con StatsBomb")
st.write(
    "App interactiva basada en datos abiertos de StatsBomb. "
    "Selecciona un partido y explora los pases por minuto sobre una cancha."
)


# -----------------------------
# Carga de datos
# -----------------------------
@st.cache_data(show_spinner="Cargando competencias...")
def load_competitions():
    return sb.competitions()


@st.cache_data(show_spinner="Cargando partidos...")
def load_matches(competition_id: int, season_id: int):
    return sb.matches(competition_id=competition_id, season_id=season_id)


@st.cache_data(show_spinner="Cargando eventos del partido...")
def load_events(match_id: int):
    return sb.events(match_id=match_id)


@st.cache_data
def prepare_passes(events: pd.DataFrame):
    columnas = [
        "location", "minute", "pass_end_location", "pass_recipient",
        "period", "player", "second", "team", "type"
    ]

    available_cols = [col for col in columnas if col in events.columns]
    df = events[available_cols].copy()
    df = df[df["type"] == "Pass"].reset_index(drop=True)

    if df.empty:
        return df

    xy = df["location"].apply(pd.Series)
    xy.columns = ["x", "y"]

    x1y1 = df["pass_end_location"].apply(pd.Series)
    x1y1.columns = ["x1", "y1"]

    df = pd.concat([df, xy, x1y1], axis=1)
    df = df.drop(columns=["location", "pass_end_location"], errors="ignore")

    return df


def plot_missing_values(events: pd.DataFrame):
    fig, ax = plt.subplots(figsize=(14, 5))
    sns.heatmap(
        events.isna(),
        vmin=0,
        vmax=1,
        cmap="Blues",
        cbar=False,
        ax=ax
    )
    ax.set_title("Valores faltantes en dataset")
    ax.set_xlabel("Columnas")
    ax.set_ylabel("Número de filas")
    return fig


def plot_pass_map(passes: pd.DataFrame, minute: int | None = None):
    if minute is not None:
        data = passes[passes["minute"] == minute].copy()
        title = f"Pases en el minuto {minute}"
    else:
        data = passes.copy()
        title = "Mapa de pases del partido"

    pitch = Pitch(pitch_color="grass", line_color="white", stripe=True)
    fig, ax = pitch.draw(figsize=(12, 8))

    if data.empty:
        ax.set_title(f"{title}\nNo hay pases para mostrar")
        return fig

    teams = data["team"].dropna().unique().tolist()

    # Paleta simple para mantener legible cualquier partido.
    palette = {}
    default_colors = ["blue", "white", "red", "yellow", "orange", "purple"]
    for i, team in enumerate(teams):
        palette[team] = default_colors[i % len(default_colors)]

    sns.scatterplot(
        data=data,
        x="x",
        y="y",
        hue="team",
        palette=palette,
        edgecolor="black",
        s=80,
        ax=ax
    )

    ax.set_title(title)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, 1.08), ncol=max(1, len(teams)))
    return fig


# -----------------------------
# Sidebar
# -----------------------------
st.sidebar.header("Filtros")

competitions = load_competitions()

# Para mantener la app igual al notebook, dejamos precargada la Copa Mundial 2022.
world_cup_rows = competitions[
    (competitions["competition_name"] == "FIFA World Cup") &
    (competitions["season_name"].astype(str).str.contains("2022", na=False))
]

if world_cup_rows.empty:
    st.error("No se encontró FIFA World Cup 2022 en StatsBomb.")
    st.stop()

competition_id = int(world_cup_rows.iloc[0]["competition_id"])
season_id = int(world_cup_rows.iloc[0]["season_id"])

matches = load_matches(competition_id, season_id)

teams = sorted(
    pd.concat([matches["home_team"], matches["away_team"]])
    .dropna()
    .unique()
    .tolist()
)

selected_team = st.sidebar.selectbox("Equipo", options=["Todos"] + teams, index=0)

if selected_team != "Todos":
    filtered_matches = matches[
        (matches["home_team"] == selected_team) |
        (matches["away_team"] == selected_team)
    ].copy()
else:
    filtered_matches = matches.copy()

filtered_matches["match_label"] = (
    filtered_matches["home_team"] + " " +
    filtered_matches["home_score"].astype(str) + " - " +
    filtered_matches["away_score"].astype(str) + " " +
    filtered_matches["away_team"]
)

match_label = st.sidebar.selectbox(
    "Partido",
    options=filtered_matches["match_label"].tolist()
)

selected_match = filtered_matches[filtered_matches["match_label"] == match_label].iloc[0]
match_id = int(selected_match["match_id"])

show_missing = st.sidebar.checkbox("Mostrar mapa de valores faltantes", value=False)


# -----------------------------
# Contenido principal
# -----------------------------
st.subheader(match_label)

col1, col2, col3, col4 = st.columns(4)
col1.metric("Competencia", "FIFA World Cup")
col2.metric("Temporada", "2022")
col3.metric("Match ID", match_id)
col4.metric("Fecha", str(selected_match.get("match_date", "N/D")))

events = load_events(match_id)
passes = prepare_passes(events)

with st.expander("Ver tabla de partidos filtrados"):
    st.dataframe(
        filtered_matches[[
            "match_id", "match_date", "home_team", "away_team",
            "home_score", "away_score"
        ]],
        use_container_width=True
    )

with st.expander("Ver eventos del partido"):
    st.write(f"Filas: {events.shape[0]} | Columnas: {events.shape[1]}")
    st.dataframe(events.head(200), use_container_width=True)

if show_missing:
    st.pyplot(plot_missing_values(events))

st.subheader("Mapa de pases")

if passes.empty:
    st.warning("No hay pases disponibles para este partido.")
    st.stop()

min_minute = int(passes["minute"].min())
max_minute = int(passes["minute"].max())

view_mode = st.radio(
    "Vista",
    options=["Todo el partido", "Por minuto"],
    horizontal=True
)

if view_mode == "Por minuto":
    minute = st.slider("Minuto", min_value=min_minute, max_value=max_minute, value=min_minute, step=1)
    fig = plot_pass_map(passes, minute=minute)
else:
    fig = plot_pass_map(passes, minute=None)

st.pyplot(fig)

st.subheader("Resumen de pases")

summary = (
    passes.groupby("team")
    .agg(
        total_pases=("type", "count"),
        jugadores=("player", "nunique"),
        minuto_inicial=("minute", "min"),
        minuto_final=("minute", "max")
    )
    .reset_index()
)

st.dataframe(summary, use_container_width=True)

st.caption("Fuente: StatsBomb Open Data vía statsbombpy.")
