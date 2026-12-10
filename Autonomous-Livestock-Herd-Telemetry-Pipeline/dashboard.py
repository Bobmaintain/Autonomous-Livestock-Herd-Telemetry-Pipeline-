"""Optional Streamlit dashboard for the local SQLite database."""
import sqlite3
from pathlib import Path
import pandas as pd
import streamlit as st

st.set_page_config(page_title="Herd Telemetry Monitor", layout="wide")
st.title("Autonomous Livestock Herd Telemetry")
db = st.sidebar.text_input("SQLite database", "herd_telemetry.db")
if not Path(db).exists():
    st.info("Run `herd-telemetry run` first to create the database.")
else:
    with sqlite3.connect(db) as conn:
        df = pd.read_sql_query("SELECT * FROM fact_sensor_logs ORDER BY log_timestamp DESC", conn)
    c1,c2,c3=st.columns(3)
    c1.metric("Telemetry events", len(df))
    c2.metric("Animals", df.animal_id.nunique() if not df.empty else 0)
    c3.metric("Temperature anomalies", int(df.temperature_anomaly.sum()) if not df.empty else 0)
    if not df.empty:
        st.subheader("Temperature by animal")
        st.line_chart(df.pivot_table(index="log_timestamp", columns="animal_id", values="body_temp_c", aggfunc="mean"))
        st.subheader("Latest telemetry")
        st.dataframe(df.head(100), use_container_width=True)
