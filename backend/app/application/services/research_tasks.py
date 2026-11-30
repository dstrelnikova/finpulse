"""Versioned synthetic tasks; published versions must remain immutable."""
import hashlib
import random

TASK_ID = "research-bond-v1"
EXPERIMENT_ID = "FINPULSE-EXP-002"
MATERIAL = "Учебный пример: номинал облигации 1000 рублей, годовой купон 12%, два равных платежа в год."
QUESTION = "Каков размер одного купонного платежа до налогов?"
OPTIONS = ("120 рублей", "60 рублей", "1000 рублей")
ANALYSIS = "Годовой купон: 1000 × 12% = 120 рублей. Один платёж: 120 / 2 = 60 рублей."


def task_options(session_id: str) -> list[dict]:
    options = [{"id": hashlib.sha256(f"{session_id}:{TASK_ID}:{i}".encode()).hexdigest()[:32], "label": label}
               for i, label in enumerate(OPTIONS)]
    random.Random(session_id).shuffle(options)
    return options


def score(session_id: str, task_id: str, option_id: str) -> bool:
    if task_id != TASK_ID:
        raise ValueError("unsupported task version")
    options = task_options(session_id)
    if option_id not in {option["id"] for option in options}:
        raise ValueError("unknown answer option")
    return option_id == hashlib.sha256(f"{session_id}:{TASK_ID}:1".encode()).hexdigest()[:32]
