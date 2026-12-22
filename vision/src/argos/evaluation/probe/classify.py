import argparse
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from argos.evaluation.probe.crops import SampleError
from argos.evaluation.probe.ports import ImageTextScorer
from argos.evaluation.probe.roof_cargo import run_roof_cargo
from argos.platform.config import load_settings
from argos.platform.downloads import IntegrityError
from argos.platform.models import ModelMissingError


def parse(arguments: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Classifies the T-02 crops with SigLIP 2")
    parser.add_argument("--crops", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--models", type=Path, help="where the model is kept, by default inside the data folder")
    parser.add_argument("--exclude-pairs", type=int, nargs="*", default=[], help="pair numbers left out of the sample")
    parser.add_argument("--exclusion-reason", default="", help="why the pairs are left out, decided before the result")
    return parser.parse_args(arguments)


def load_scorer(models: Path) -> ImageTextScorer:
    from argos.evaluation.adapters.siglip_scorer import SiglipScorer

    return SiglipScorer.load(models)


def main(arguments: Sequence[str], loader: Callable[[Path], ImageTextScorer] = load_scorer) -> int:
    options = parse(arguments)
    models = options.models or load_settings().data_dir / "models"
    try:
        report = run_roof_cargo(
            loader(models), options.crops, options.output, options.exclude_pairs, options.exclusion_reason
        )
    except (SampleError, IntegrityError, ModelMissingError) as error:
        print(error, file=sys.stderr)
        return 1
    print(f"wrote {report}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
