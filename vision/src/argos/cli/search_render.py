from argos.cli.texts import feature_name, outcome_name, reason_name, text, value_name
from argos.matching.domain.comparison import Comparison, Outcome
from argos.matching.domain.query import RequestedFeatures
from argos.matching.domain.ranking import Candidate
from argos.matching.domain.search import SearchOutcome
from argos.vision import Feature

CONFIDENCE_FORMAT = ".2f"
SECONDS_FORMAT = ".1f"


def render(outcome: SearchOutcome, language: str) -> list[str]:
    lines: list[str] = []
    for candidate in outcome.candidates:
        lines += candidate_lines(candidate, language)
    if not outcome.candidates:
        lines.append(text(language, "search.no_candidates"))
    lines.append(understood_line(outcome.parsed.requested, language))
    if outcome.parsed.unrecognized:
        parts = ", ".join(outcome.parsed.unrecognized)
        lines.append(text(language, "search.unrecognized").format(parts=parts))
    return lines


def candidate_lines(candidate: Candidate, language: str) -> list[str]:
    passage = candidate.passage
    lines = [
        text(language, "search.candidate").format(
            position=candidate.position,
            passage=passage.passage_id,
            camera=passage.camera_id,
            start=format(passage.start_seconds, SECONDS_FORMAT),
            end=format(passage.end_seconds, SECONDS_FORMAT),
            confidence=format(candidate.confidence, CONFIDENCE_FORMAT),
        )
    ]
    if candidate.similarity is not None:
        similarity = format(candidate.similarity, CONFIDENCE_FORMAT)
        lines.append(text(language, "search.similarity").format(similarity=similarity))
    return lines + [comparison_line(comparison, language) for comparison in candidate.comparisons]


def comparison_line(comparison: Comparison, language: str) -> str:
    detail = detail_of(comparison, language)
    return text(language, "search.comparison").format(
        feature=feature_name(language, comparison.feature),
        outcome=outcome_name(language, comparison.outcome),
        detail=f" ({detail})" if detail else "",
    )


def detail_of(comparison: Comparison, language: str) -> str:
    if comparison.outcome == Outcome.NOT_OBSERVED:
        return reason_name(language, comparison.not_observed_reason) if comparison.not_observed_reason else ""
    if comparison.observed_value is None or comparison.confidence is None:
        return ""
    return text(language, "search.seen").format(
        value=value_name(language, comparison.observed_value),
        confidence=format(comparison.confidence, CONFIDENCE_FORMAT),
    )


def understood_line(requested: RequestedFeatures, language: str) -> str:
    items = [
        text(language, "search.understood_item").format(
            feature=feature_name(language, feature), value=value_name(language, value)
        )
        for feature, value in (
            (Feature.VEHICLE_TYPE, requested.vehicle_type),
            (Feature.BODY_STYLE, requested.body_style),
            (Feature.COLOR, requested.color),
            (Feature.CARGO, requested.roof_cargo),
        )
        if value is not None
    ]
    others = set(requested.unsupported)
    if requested.license_plate is not None:
        others.add(Feature.LICENSE_PLATE)
    items += [feature_name(language, feature) for feature in Feature if feature in others]
    if not items:
        return text(language, "search.nothing_understood")
    return text(language, "search.understood").format(features=", ".join(items))
