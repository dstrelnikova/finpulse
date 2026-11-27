"""SYNTHETIC DATA — SIMULATED EXPERIMENT. Reproducible teaching data, never production telemetry."""
import csv
import random
from datetime import UTC, datetime, timedelta
from pathlib import Path

RANDOM_SEED = 20261124
SCENARIOS = {
    "positive_effect": (300, 72, 60, 0.78, 0.80, 0.50),
    "no_effect": (300, 72, 72, 0.78, 0.78, 0.50),
    "underpowered": (20, 72, 60, 0.78, 0.80, 0.50),
    "sample_ratio_mismatch": (300, 72, 60, 0.78, 0.80, 0.68),
    "speed_accuracy_tradeoff": (300, 72, 52, 0.82, 0.67, 0.50),
    "missing_data": (300, 72, 60, 0.78, 0.80, 0.50),
}


def main() -> None:
    random.seed(RANDOM_SEED)
    output = Path(__file__).parent / "data"
    output.mkdir(exist_ok=True)
    for scenario, (n, control_time, treatment_time, control_accuracy, treatment_accuracy, treatment_share) in SCENARIOS.items():
        rows = []
        for i in range(n):
            treatment = random.random() < treatment_share
            variant = "treatment" if treatment else "control"
            complete = not (scenario == "missing_data" and i % 17 == 0)
            mean = treatment_time if treatment else control_time
            accuracy = treatment_accuracy if treatment else control_accuracy
            rows.append({"participant_id": f"sim-{scenario}-{i:04d}", "variant": variant, "task_id": "rate-decision-01", "completion_time_seconds": "" if not complete else round(max(10, random.gauss(mean, 18)), 2), "answer_correct": int(random.random() < accuracy), "task_completed": int(complete), "usefulness_rating": random.randint(2, 5), "technical_error": 0, "timestamp": (datetime(2026, 1, 1, tzinfo=UTC) + timedelta(minutes=i)).isoformat(), "data_label": "SYNTHETIC DATA — SIMULATED EXPERIMENT"})
        with (output / f"{scenario}.csv").open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=rows[0].keys())
            writer.writeheader(); writer.writerows(rows)


if __name__ == "__main__":
    main()
