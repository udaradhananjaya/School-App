from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal, localcontext

DISPLAY_STEP = Decimal("0.01")


def direct_percentage(score: Decimal, maximum: Decimal) -> Decimal:
    if not maximum.is_finite() or maximum <= 0:
        raise ValueError("Maximum must be finite and positive.")
    if not score.is_finite() or not 0 <= score <= maximum:
        raise ValueError("Score is outside the valid range.")
    with localcontext(prec=40):
        return score * 100 / maximum


def mean_percentage(scores: Iterable[Decimal], maximum: Decimal) -> Decimal | None:
    values = list(scores)
    if not values:
        return None
    with localcontext(prec=40):
        return sum((direct_percentage(score, maximum) for score in values), Decimal()) / len(values)


def display_percentage(value: Decimal) -> Decimal:
    return value.quantize(DISPLAY_STEP, rounding=ROUND_HALF_UP)
