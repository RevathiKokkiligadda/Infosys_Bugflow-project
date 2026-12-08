


def int_arg(name, default, minimum=1, maximum=None):
    """Read a whole number from the URL. Bad or missing values fall back to the default."""
    from flask import request
    try:
        value = int(request.args.get(name, default))
    except (TypeError, ValueError):
        value = default
    value = max(minimum, value)
    if maximum is not None:
        value = min(maximum, value)
    return value

