from pathlib import Path

from argos.platform.models import PinnedFile, PinnedModel

SIGLIP2_REPOSITORY = "https://huggingface.co/google/siglip2-base-patch16-256"
SIGLIP2_REVISION = "3f9f96cb90da5dbc758b01813f2f6f1aee24c1ab"
SIGLIP2_HASHES = Path(__file__).with_name("siglip2-base-patch16-256.sha256")
DETECTOR_ADDRESS = "https://repo.roboflow.com/rfdetr"
DETECTOR_WEIGHTS = "checkpoint_best_regular.pth"
APACHE_LICENSE = "Apache-2.0"


def read_checksums(path: Path) -> tuple[tuple[str, str], ...]:
    lines = path.read_text(encoding="utf-8").split("\n")
    return tuple(sorted((name, digest) for digest, name in (line.split() for line in lines if line.strip())))


def siglip2_model() -> PinnedModel:
    files = tuple(
        PinnedFile(name, f"{SIGLIP2_REPOSITORY}/resolve/{SIGLIP2_REVISION}/{name}", digest)
        for name, digest in read_checksums(SIGLIP2_HASHES)
    )
    return PinnedModel("siglip2-base-patch16-256", SIGLIP2_REVISION, APACHE_LICENSE, "Google, SigLIP 2", files)


def detector(size: str, sha256: str) -> PinnedModel:
    weights = PinnedFile(DETECTOR_WEIGHTS, f"{DETECTOR_ADDRESS}/{size}_coco/{DETECTOR_WEIGHTS}", sha256)
    return PinnedModel(f"rfdetr-{size}", sha256[:8], APACHE_LICENSE, "Roboflow, RF-DETR trained on COCO", (weights,))


SIGLIP2_BASE_256 = siglip2_model()
DETECTORS = (
    detector("nano", "d8d6b9ee57d4d0ed2b1f305163624712a0532cb7bce0c747317984fc5457440d"),
    detector("small", "d81979a9213a2109345158ce9232668df4c1ae52e9b8db3f2ec0a8cbad959b33"),
    detector("medium", "749ff6071828aaffac63e204c4f4135ed3d6cdae4d702e086c360edc3b5768c8"),
)
PINNED_MODELS = (*DETECTORS, SIGLIP2_BASE_256)
