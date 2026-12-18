import random

SMOKE_SAMPLES = 10_000


def run_smoke(seed: int) -> dict[str, float]:
    generator = random.Random(seed)
    values = [generator.random() for _ in range(SMOKE_SAMPLES)]
    return {
        "smoke_mean": sum(values) / len(values),
        "smoke_minimum": min(values),
        "smoke_maximum": max(values),
    }
