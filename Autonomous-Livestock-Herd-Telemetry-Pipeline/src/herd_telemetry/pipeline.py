from __future__ import annotations
import logging
import sqlite3
from pathlib import Path
from typing import Any
import pandas as pd
from .config import settings

LOG = logging.getLogger(__name__)
REQUIRED = ["animal_id", "log_timestamp", "rumination_time_mins", "step_count", "body_temp_c"]

def read_source(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Input CSV not found: {path.resolve()}")
    df = pd.read_csv(path)
    missing = sorted(set(REQUIRED) - set(df.columns))
    if missing:
        raise ValueError(f"CSV is missing required columns: {missing}")
    return df[REQUIRED].copy()

def transform(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    df = raw.copy()
    df["source_row"] = range(2, len(df) + 2)
    df["animal_id"] = pd.to_numeric(df["animal_id"], errors="coerce")
    df["log_timestamp"] = pd.to_datetime(df["log_timestamp"], errors="coerce", utc=True)
    for col in ("rumination_time_mins", "step_count", "body_temp_c"):
        df[col] = pd.to_numeric(df[col], errors="coerce")

    reasons: list[list[str]] = [[] for _ in range(len(df))]
    for i, row in enumerate(df.itertuples(index=False)):
        if pd.isna(row.animal_id): reasons[i].append("missing_animal_id")
        if pd.isna(row.log_timestamp): reasons[i].append("invalid_timestamp")
        if pd.isna(row.rumination_time_mins) or not 0 <= row.rumination_time_mins <= settings.max_rumination_minutes:
            reasons[i].append("invalid_rumination_time")
        if pd.isna(row.step_count) or row.step_count < 0:
            reasons[i].append("invalid_step_count")
    df["quarantine_reason"] = [";".join(x) for x in reasons]
    quarantine = df[df["quarantine_reason"] != ""].copy()
    valid = df[df["quarantine_reason"] == ""].copy()
    valid["animal_id"] = valid["animal_id"].astype("int64")
    valid["rumination_time_mins"] = valid["rumination_time_mins"].astype("int64")
    valid["step_count"] = valid["step_count"].astype("int64")

    # Keep original sensor value. Flag out-of-range readings rather than silently imputing them.
    valid["temperature_anomaly"] = valid["body_temp_c"].isna() | ~valid["body_temp_c"].between(settings.min_temp_c, settings.max_temp_c)
    valid["temperature_status"] = valid["temperature_anomaly"].map({True: "ANOMALY", False: "NORMAL"})
    valid["event_key"] = valid["animal_id"].astype(str) + "|" + valid["log_timestamp"].astype(str)
    duplicate_mask = valid.duplicated(subset=["event_key"], keep="first")
    duplicates = int(duplicate_mask.sum())
    quarantine = pd.concat([quarantine, valid[duplicate_mask].assign(quarantine_reason="duplicate_event")], ignore_index=True)
    valid = valid[~duplicate_mask].copy()
    valid = valid.drop(columns=["quarantine_reason"])
    metrics = {"input_rows": len(raw), "accepted_rows": len(valid), "quarantined_rows": len(quarantine), "temperature_anomalies": int(valid["temperature_anomaly"].sum()), "duplicate_rows": duplicates}
    return valid, quarantine, metrics

def _sqlite_path(url: str) -> str:
    if not url.startswith("sqlite:///"):
        raise ValueError("SQLite URL must start with sqlite:///; use the optional PostgreSQL extra for PostgreSQL.")
    return url.removeprefix("sqlite:///")

def load_sqlite(df: pd.DataFrame, database_url: str) -> int:
    db_path = _sqlite_path(database_url)
    if db_path != ":memory:":
        Path(db_path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS dim_animal (animal_id INTEGER PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS fact_sensor_logs (
          log_id INTEGER PRIMARY KEY AUTOINCREMENT, animal_id INTEGER NOT NULL,
          log_timestamp TEXT NOT NULL, rumination_time_mins INTEGER NOT NULL,
          step_count INTEGER NOT NULL, body_temp_c REAL, temperature_anomaly INTEGER NOT NULL,
          temperature_status TEXT NOT NULL, event_key TEXT NOT NULL UNIQUE,
          FOREIGN KEY(animal_id) REFERENCES dim_animal(animal_id));
        CREATE INDEX IF NOT EXISTS idx_sensor_animal_time ON fact_sensor_logs(animal_id, log_timestamp);
        """)
        ids = [(int(x),) for x in df["animal_id"].drop_duplicates().tolist()]
        conn.executemany("INSERT OR IGNORE INTO dim_animal(animal_id) VALUES (?)", ids)
        rows = []
        for r in df.itertuples(index=False):
            rows.append((int(r.animal_id), r.log_timestamp.isoformat(), int(r.rumination_time_mins), int(r.step_count), None if pd.isna(r.body_temp_c) else float(r.body_temp_c), int(r.temperature_anomaly), r.temperature_status, r.event_key))
        conn.executemany("""INSERT OR IGNORE INTO fact_sensor_logs
          (animal_id, log_timestamp, rumination_time_mins, step_count, body_temp_c, temperature_anomaly, temperature_status, event_key)
          VALUES (?, ?, ?, ?, ?, ?, ?, ?)""", rows)
        conn.commit()
        return len(rows)

def run_pipeline(input_csv: Path | None = None, database_url: str | None = None, output_dir: Path = Path("data")) -> dict[str, Any]:
    path = input_csv or settings.input_csv
    url = database_url or settings.database_url
    LOG.info("Reading telemetry from %s", path)
    raw = read_source(path)
    accepted, quarantine, metrics = transform(raw)
    processed_dir = output_dir / "processed"; quarantine_dir = output_dir / "quarantine"
    processed_dir.mkdir(parents=True, exist_ok=True); quarantine_dir.mkdir(parents=True, exist_ok=True)
    accepted.to_csv(processed_dir / "telemetry_cleaned.csv", index=False)
    quarantine.to_csv(quarantine_dir / "telemetry_quarantine.csv", index=False)
    if url.startswith("sqlite:///"):
        metrics["database_rows_submitted"] = load_sqlite(accepted, url)
    elif url.startswith(("postgresql://", "postgresql+psycopg://")):
        try:
            from sqlalchemy import create_engine, text
        except ImportError as exc:
            raise RuntimeError("PostgreSQL support requires: pip install -e '.[postgres]'") from exc
        engine = create_engine(url)
        with engine.begin() as conn:
            conn.execute(text("CREATE TABLE IF NOT EXISTS dim_animal (animal_id BIGINT PRIMARY KEY)"))
            conn.execute(text("""CREATE TABLE IF NOT EXISTS fact_sensor_logs (log_id BIGSERIAL PRIMARY KEY, animal_id BIGINT NOT NULL REFERENCES dim_animal(animal_id), log_timestamp TIMESTAMPTZ NOT NULL, rumination_time_mins INTEGER NOT NULL, step_count INTEGER NOT NULL, body_temp_c DOUBLE PRECISION, temperature_anomaly BOOLEAN NOT NULL, temperature_status TEXT NOT NULL, event_key TEXT NOT NULL UNIQUE)"""))
            conn.execute(text("CREATE INDEX IF NOT EXISTS idx_sensor_animal_time ON fact_sensor_logs(animal_id, log_timestamp)"))
            conn.execute(text("INSERT INTO dim_animal(animal_id) SELECT DISTINCT animal_id FROM (SELECT unnest(:ids) AS animal_id) s ON CONFLICT DO NOTHING"), {"ids": accepted["animal_id"].drop_duplicates().astype(int).tolist()})
            payload = accepted.assign(log_timestamp=accepted["log_timestamp"].astype(str)).rename(columns={"temperature_anomaly":"temperature_anomaly"})
            records = payload[["animal_id","log_timestamp","rumination_time_mins","step_count","body_temp_c","temperature_anomaly","temperature_status","event_key"]].where(pd.notna(payload), None).to_dict("records")
            for record in records:
                conn.execute(text("""INSERT INTO fact_sensor_logs(animal_id,log_timestamp,rumination_time_mins,step_count,body_temp_c,temperature_anomaly,temperature_status,event_key) VALUES (:animal_id,:log_timestamp,:rumination_time_mins,:step_count,:body_temp_c,:temperature_anomaly,:temperature_status,:event_key) ON CONFLICT(event_key) DO NOTHING"""), record)
        metrics["database_rows_submitted"] = len(accepted)
    else:
        raise ValueError("Unsupported DATABASE_URL. Use sqlite:///... or postgresql+psycopg://...")
    LOG.info("Pipeline completed: %s", metrics)
    return metrics
