from collections.abc import Mapping, Sequence


def choose_prop(heights: Mapping[str, float], candidates: Sequence[str], minimum_height: float) -> str:
    measured = [prop for prop in candidates if prop in heights]
    if not measured:
        raise ValueError("none of the candidate props could be measured")
    for prop in measured:
        if heights[prop] >= minimum_height:
            return prop
    return max(measured, key=lambda prop: heights[prop])
