def calculate_delay(cps_value):
    try:
        cps = float(cps_value)
    except (TypeError, ValueError):
        return 0.1

    return 1.0 / cps if cps > 0 else 0.1


def normalize_hotkey(value):
    if value is None:
        return ""

    normalized = str(value).strip().lower()
    return normalized
