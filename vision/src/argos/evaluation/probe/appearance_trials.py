from dataclasses import asdict
from pathlib import Path

from argos.evaluation.probe.appearance import ITEM_KEYWORDS, REQUIRED_PLATE_MODELS, is_supported
from argos.evaluation.probe.context import ProbeContext
from argos.evaluation.probe.ports import AppearanceTrial
from argos.evaluation.probe.report import ProbeReport, write_report

PLATE_ITEMS = ("plate",)
APPEARANCE_ITEMS = tuple(item for item in ITEM_KEYWORDS if item not in PLATE_ITEMS)
DOCUMENTATION = "https://carla-ue5.readthedocs.io/en/latest/python_api/"


def run_plates(context: ProbeContext) -> Path:
    models, trials = trial_all(context, PLATE_ITEMS, "t03")
    supported = sorted(model for model in models if supported_items(trials, model))
    report = ProbeReport(
        test="t03",
        question="Can a different fictitious plate be put on each vehicle and read up close?",
        measure={
            "models_tried": models,
            "models_with_a_localized_change": supported,
            "trials": [asdict(trial) for trial in trials],
            "documentation": DOCUMENTATION,
        },
        result=f"{len(supported)} of {len(models)} models took a localized plate change"
        if supported
        else "not supported: nothing in the API changes only the plate",
        passed=len(supported) >= REQUIRED_PLATE_MODELS,
        versions=context.simulator.versions(),
    )
    return write_report(context.output / "t03", report)


def run_appearance(context: ProbeContext) -> Path:
    models, trials = trial_all(context, APPEARANCE_ITEMS, "t04")
    table = {model: {item: supported_item(trials, model, item) for item in APPEARANCE_ITEMS} for model in models}
    per_item = {item: sorted(model for model in models if table[model][item]) for item in APPEARANCE_ITEMS}
    report = ProbeReport(
        test="t04",
        question="Can wheels, tint, dirt and stickers be changed?",
        measure={
            "table": table,
            "models_per_item": per_item,
            "trials": [asdict(trial) for trial in trials],
            "documentation": DOCUMENTATION,
        },
        result="; ".join(f"{item}: {len(found)} of {len(models)} models" for item, found in per_item.items()),
        passed=any(per_item.values()),
        versions=context.simulator.versions(),
    )
    return write_report(context.output / "t04", report)


def trial_all(context: ProbeContext, items: tuple[str, ...], name: str) -> tuple[list[str], list[AppearanceTrial]]:
    simulator = context.simulator
    models = sorted(simulator.models_with_four_wheels())
    trials: list[AppearanceTrial] = []
    for model in models:
        trials.extend(simulator.trial_appearance(model, items, context.output / name / "images"))
    return models, trials


def supported_items(trials: list[AppearanceTrial], model: str) -> list[str]:
    return [trial.item for trial in trials if trial.model == model and is_supported(trial)]


def supported_item(trials: list[AppearanceTrial], model: str, item: str) -> bool:
    return any(is_supported(trial) for trial in trials if trial.model == model and trial.item == item)
