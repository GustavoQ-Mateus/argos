import argparse
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from argos.evaluation.probe.ports import ProbeSimulator
from argos.evaluation.probe.smoke import run_smoke

CARLA_PORT = 2000
CONNECT_DEADLINE_SECONDS = 900
PROBES: dict[str, Callable[[ProbeSimulator, Path], Path]] = {"smoke": run_smoke}


def parse(arguments: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Runs one CARLA probe against a running server")
    parser.add_argument("--test", choices=sorted(PROBES), required=True)
    parser.add_argument("--host", required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args(arguments)


def connect(host: str) -> ProbeSimulator:
    from argos.evaluation.adapters.carla_simulation import CarlaSimulation

    return CarlaSimulation.connect(host, CARLA_PORT, CONNECT_DEADLINE_SECONDS)


def main(arguments: Sequence[str], connector: Callable[[str], ProbeSimulator] = connect) -> int:
    options = parse(arguments)
    report = PROBES[options.test](connector(options.host), options.output)
    print(f"wrote {report.name} for {options.test}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
