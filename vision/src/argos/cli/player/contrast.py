Color = tuple[int, int, int]

CHANNEL_MAXIMUM = 255
LINEAR_THRESHOLD = 0.03928
LINEAR_DIVISOR = 12.92
GAMMA_OFFSET = 0.055
GAMMA_DIVISOR = 1.055
GAMMA_EXPONENT = 2.4
LUMINANCE_WEIGHTS = (0.2126, 0.7152, 0.0722)
FLARE = 0.05


def linear(channel: int) -> float:
    value = channel / CHANNEL_MAXIMUM
    if value <= LINEAR_THRESHOLD:
        return value / LINEAR_DIVISOR
    return float(((value + GAMMA_OFFSET) / GAMMA_DIVISOR) ** GAMMA_EXPONENT)


def luminance(color: Color) -> float:
    return sum(weight * linear(channel) for weight, channel in zip(LUMINANCE_WEIGHTS, color, strict=True))


def contrast_ratio(first: Color, second: Color) -> float:
    lighter, darker = sorted((luminance(first), luminance(second)), reverse=True)
    return (lighter + FLARE) / (darker + FLARE)
