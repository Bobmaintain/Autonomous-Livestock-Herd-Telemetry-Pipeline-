import argparse
import json
import logging
from pathlib import Path
from .pipeline import run_pipeline
from .config import settings, PROJECT_ROOT

def main() -> None:
    parser = argparse.ArgumentParser(description="Livestock IoT telemetry ETL pipeline")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="Run ingestion, validation, transformation and database loading")
    run.add_argument("--input", type=Path, default=settings.input_csv)
    run.add_argument("--database-url", default=settings.database_url)
    run.add_argument("--output-dir", type=Path, default=PROJECT_ROOT / "data")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    result = run_pipeline(args.input, args.database_url, args.output_dir)
    print(json.dumps(result, indent=2))

if __name__ == "__main__":
    main()
