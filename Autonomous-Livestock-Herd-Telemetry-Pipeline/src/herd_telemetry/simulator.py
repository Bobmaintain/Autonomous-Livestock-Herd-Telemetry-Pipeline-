from __future__ import annotations
import csv, random, time
from datetime import datetime, timezone
from pathlib import Path

def generate_events(output: Path, count: int = 20, interval_seconds: float = 0.0, seed: int | None = 7) -> None:
    rng = random.Random(seed)
    output.parent.mkdir(parents=True, exist_ok=True)
    fields = ["animal_id", "log_timestamp", "rumination_time_mins", "step_count", "body_temp_c"]
    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields); writer.writeheader()
        for _ in range(count):
            writer.writerow({"animal_id": rng.randint(1001, 1010), "log_timestamp": datetime.now(timezone.utc).isoformat(), "rumination_time_mins": rng.randint(0, 60), "step_count": rng.randint(0, 900), "body_temp_c": round(rng.gauss(38.7, 0.35), 2)})
            f.flush()
            if interval_seconds: time.sleep(interval_seconds)

if __name__ == "__main__":
    import argparse
    p=argparse.ArgumentParser(); p.add_argument("--output", type=Path, default=Path("data/raw/simulated_telemetry.csv")); p.add_argument("--count", type=int, default=20); p.add_argument("--interval", type=float, default=0.0); a=p.parse_args()
    generate_events(a.output, a.count, a.interval)
