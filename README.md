# Autonomous Livestock Herd Telemetry Pipeline

An auditable, locally runnable Precision Livestock Farming (PLF) data engineering project. It ingests cattle-collar CSV telemetry, validates events, quarantines structurally invalid records, flags (rather than silently overwrites) sensor anomalies, and loads accepted events into SQLite or optional PostgreSQL.

## Architecture

`IoT collar CSV / simulator -> validation & transformation -> accepted + quarantine CSV -> SQLite/PostgreSQL -> optional Streamlit dashboard`

## What is included

- Reproducible ETL with path-independent package imports and CLI.
- Required-column and type validation; invalid identifiers/timestamps and impossible activity values go to quarantine with reasons.
- Temperature readings outside 35–42 °C are retained and flagged for investigation. These thresholds are configurable in `src/herd_telemetry/config.py` and are demo rules, not veterinary diagnosis thresholds.
- Idempotent database loading using a unique event key.
- Indexed animal/time fact table and animal dimension.
- Deterministic telemetry simulator, tests, Dockerfile, and optional dashboard.
- SQLite works without a database server; PostgreSQL is optional.

## Quick start (Python 3.10+)

### Windows PowerShell

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev,dashboard]"
herd-telemetry run
```

### macOS / Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -e '.[dev,dashboard]'
herd-telemetry run
```

The default command reads `data/raw/raw_iot_collars.csv`, creates `herd_telemetry.db`, writes accepted rows to `data/processed/telemetry_cleaned.csv`, and rejected rows to `data/quarantine/telemetry_quarantine.csv`.

## Run without installing the CLI

```bash
python -m pip install -e .
python -m herd_telemetry.cli run
```

## Generate sample telemetry

```bash
python -m herd_telemetry.simulator --count 100 --output data/raw/simulated_telemetry.csv
herd-telemetry run --input data/raw/simulated_telemetry.csv
```

## PostgreSQL (optional)

Install the extra and set a connection URL: `pip install -e '.[postgres]'`. Then set `DATABASE_URL=postgresql+psycopg://USER:PASSWORD@HOST:5432/DB` (or pass `--database-url`). The pipeline creates the two tables and index automatically. Use secrets/environment variables; do not commit credentials.

## Dashboard (optional)

```bash
streamlit run dashboard.py
```

## Tests

```bash
pytest -q
```

## Data model

- `dim_animal`: one row per animal identifier.
- `fact_sensor_logs`: timestamped rumination, step count and temperature event, anomaly status, and unique event key.

## Important design choices

1. Missing animal IDs and invalid timestamps are quarantined, not silently discarded.
2. Temperature anomalies are flagged and preserved. Replacing them with a herd mean could conceal a sick animal or sensor fault.
3. Re-running the same input does not create duplicate fact rows.
4. This is a batch ETL reference implementation with a streaming-style simulator. It does not claim to be a production MQTT/Kafka consumer or a clinically validated animal-health alert system.

## Next production extensions

Add authenticated MQTT/Kafka ingestion, schema registry, dead-letter queue, device identity, event-time windowing, orchestration, observability/metrics, role-based access, and validated farm-specific thresholds.
