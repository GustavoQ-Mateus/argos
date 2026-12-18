from argos.platform.experiments.smoke import SMOKE_SAMPLES, run_smoke


def test_same_seed_gives_identical_metrics() -> None:
    assert run_smoke(7) == run_smoke(7)


def test_different_seeds_give_different_metrics() -> None:
    assert run_smoke(7) != run_smoke(8)


def test_metrics_are_numbers_between_zero_and_one() -> None:
    metrics = run_smoke(1)

    assert set(metrics) == {"smoke_mean", "smoke_minimum", "smoke_maximum"}
    assert all(0.0 <= value <= 1.0 for value in metrics.values())
    assert SMOKE_SAMPLES > 0
