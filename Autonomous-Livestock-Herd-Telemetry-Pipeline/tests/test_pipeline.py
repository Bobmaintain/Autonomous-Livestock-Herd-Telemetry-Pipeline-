import pandas as pd
from herd_telemetry.pipeline import transform, load_sqlite

def sample():
    return pd.DataFrame([
      {"animal_id": 1, "log_timestamp":"2026-10-31 10:00:00", "rumination_time_mins":30, "step_count":100, "body_temp_c":38.5},
      {"animal_id": None, "log_timestamp":"2026-10-31 10:01:00", "rumination_time_mins":20, "step_count":90, "body_temp_c":38.4},
      {"animal_id": 2, "log_timestamp":"2026-10-31 10:02:00", "rumination_time_mins":20, "step_count":90, "body_temp_c":99.9},
      {"animal_id": 3, "log_timestamp":"bad-date", "rumination_time_mins":20, "step_count":90, "body_temp_c":38.4},
    ])

def test_transform_quarantines_bad_ids_and_timestamps_and_flags_temperature():
    accepted, quarantine, metrics = transform(sample())
    assert len(accepted) == 2
    assert len(quarantine) == 2
    assert accepted.iloc[1].temperature_anomaly
    assert accepted.iloc[1].body_temp_c == 99.9
    assert metrics["temperature_anomalies"] == 1

def test_sqlite_loader_is_idempotent(tmp_path):
    accepted, _, _ = transform(sample())
    db = tmp_path / "test.db"
    assert load_sqlite(accepted, f"sqlite:///{db}") == 2
    assert load_sqlite(accepted, f"sqlite:///{db}") == 2
    import sqlite3
    with sqlite3.connect(db) as conn:
        assert conn.execute("select count(*) from fact_sensor_logs").fetchone()[0] == 2
