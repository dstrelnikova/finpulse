# SYNTHETIC DATA — SIMULATED EXPERIMENT

This folder is an offline learning case, not FinPulse production telemetry. `generate_synthetic_data.py` deterministically creates six labelled scenarios: positive effect, no effect, underpowered, sample-ratio mismatch, speed with lower accuracy, and missing data. It contains no user data and must never be merged with `product_events`.

Run with Python 3.11+: `python generate_synthetic_data.py`. The generated CSV files are intentionally ignored until a local analyst runs the script.
