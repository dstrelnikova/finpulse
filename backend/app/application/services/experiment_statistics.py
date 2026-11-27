"""Small, dependency-free fixed-horizon sample-size calculations for experiment planning."""

from math import ceil, sqrt
from statistics import NormalDist


def _z(probability: float) -> float:
    return NormalDist().inv_cdf(probability)


def continuous_sample_size(
    *, std_dev: float, mde: float, alpha: float, power: float, allocation_ratio: float = 1.0
) -> dict:
    if std_dev <= 0 or mde <= 0 or not 0 < alpha < 1 or not 0 < power < 1 or allocation_ratio <= 0:
        raise ValueError("invalid statistical parameters")
    z_sum = _z(1 - alpha / 2) + _z(power)
    control = ceil(((z_sum**2) * (std_dev**2) * (1 + 1 / allocation_ratio)) / (mde**2))
    treatment = ceil(control * allocation_ratio)
    return {
        "control": control,
        "treatment": treatment,
        "total": control + treatment,
        "method": "two-sample normal approximation",
    }


def proportion_sample_size(
    *, baseline: float, expected: float, alpha: float, power: float, allocation_ratio: float = 1.0
) -> dict:
    if not 0 < baseline < 1 or not 0 < expected < 1:
        raise ValueError("baseline and expected conversion must be between 0 and 1")
    return continuous_sample_size(
        std_dev=sqrt(baseline * (1 - baseline) + expected * (1 - expected)),
        mde=abs(expected - baseline), alpha=alpha, power=power, allocation_ratio=allocation_ratio,
    ) | {"method": "two-proportion normal approximation"}
