from dataclasses import dataclass
from pathlib import Path
import os

PROJECT_ROOT = Path(__file__).resolve().parents[2]

@dataclass(frozen=True)
class Settings:
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./herd_telemetry.db")
    input_csv: Path = Path(os.getenv("INPUT_CSV", str(PROJECT_ROOT / "data/raw/raw_iot_collars.csv")))
    min_temp_c: float = 35.0
    max_temp_c: float = 42.0
    max_rumination_minutes: int = 1440

settings = Settings()
