"""Shared server-side rules for Branch Request Simulator and outputs."""
import math


def finite_number(value):
    if value is None or isinstance(value, bool) or value == "":
        return None
    try:
        number = float(value)
        return number if math.isfinite(number) else None
    except (TypeError, ValueError, OverflowError):
        return None


def resolve_ads(imported_ads, sales_3m):
    """Preserve imported positive ADS; recover from known positive 90-day sales."""
    ads, sales = finite_number(imported_ads), finite_number(sales_3m)
    if ads is not None and ads > 0:
        return ads, "imported"
    if sales is not None and sales > 0:
        return sales / 90, "sales_90d"
    if sales == 0 and (ads is None or ads == 0):
        return 0.0, "no_sales"
    if ads == 0 and sales is None:
        return 0.0, "no_ads"
    return None, "missing_ads"


def projected_doi(inventory, quantity, ads):
    """Return whole days rounded up, or None if no finite calculation exists."""
    inv, qty, rate = map(finite_number, (inventory, quantity, ads))
    if inv is None or qty is None or qty < 0 or rate is None or rate <= 0:
        return None
    days = max(0.0, inv + qty) / rate
    if not math.isfinite(days):
        return None
    nearest = round(days)
    # Avoid rounding floating-point noise above an exact whole day upward.
    return nearest if abs(days - nearest) <= 1e-9 else math.ceil(days)
