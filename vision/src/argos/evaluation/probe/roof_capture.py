import json
from dataclasses import asdict
from pathlib import Path

from argos.evaluation.probe.context import ProbeContext
from argos.evaluation.probe.crops import INDEX_NAME
from argos.evaluation.probe.report import ProbeReport, write_report
from argos.evaluation.probe.roof_cargo import MINIMUM_VEHICLE_WIDTH_PX, REQUIRED_CROPS

PAIRS = REQUIRED_CROPS // 2
ROOF_PROPS = (
    "static.prop.travelcase",
    "static.prop.guitarcase",
    "static.prop.creasedbox01",
    "static.prop.briefcase",
)
VISIBLE_SHARE_LIMIT = 0.3
REQUIRED_VISIBLE_PAIRS_SHARE = 0.9
QUESTION = "Can a box be attached to a vehicle roof and cropped from the simulator boxes, in pairs with and without it?"


def run_roof_capture(context: ProbeContext) -> Path:
    folder = context.output / "t02-capture"
    capture = context.simulator.capture_roof_pairs(PAIRS, folder, ROOF_PROPS)
    crops = [asdict(crop) for crop in capture.crops]
    folder.mkdir(parents=True, exist_ok=True)
    (folder / INDEX_NAME).write_text(json.dumps({"crops": crops}, indent=2) + "\n", encoding="utf-8")
    widths = [crop.vehicle_width_px for crop in capture.crops]
    with_box = sum(1 for crop in capture.crops if crop.has_box)
    visible_pairs = sum(1 for share in capture.visible_shares if share >= VISIBLE_SHARE_LIMIT)
    measure: dict[str, object] = {
        "prop": capture.prop,
        "attachment": capture.attachment,
        "prop_height_meters": capture.prop_height_meters,
        "prop_sizes_meters": {prop: list(size) for prop, size in capture.prop_sizes_meters.items()},
        "visible_share_limit": VISIBLE_SHARE_LIMIT,
        "pairs_with_a_visible_box": visible_pairs,
        "smallest_visible_share": min(capture.visible_shares, default=0.0),
        "camera_distance_meters": capture.camera_distance_meters,
        "crops": len(crops),
        "crops_with_box": with_box,
        "smallest_vehicle_width_px": min(widths, default=0),
        "skipped": list(capture.skipped),
    }
    passed = (
        len(crops) == REQUIRED_CROPS
        and with_box == PAIRS
        and min(widths, default=0) >= MINIMUM_VEHICLE_WIDTH_PX
        and visible_pairs >= PAIRS * REQUIRED_VISIBLE_PAIRS_SHARE
    )
    report = ProbeReport(
        test="t02-capture",
        question=QUESTION,
        measure=measure,
        result=f"{len(crops)} crops, {with_box} with a box, {visible_pairs} of {PAIRS} pairs with a visible box",
        passed=passed,
        versions=context.simulator.versions(),
    )
    return write_report(folder, report)
