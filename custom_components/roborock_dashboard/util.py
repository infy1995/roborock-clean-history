"""Small helpers without dependencies on the rest of the integration."""

_SHOWN_CHARS = 4


def short_id(duid: str) -> str:
    """Return a short, non-secret label for a device id.

    Only the last 4 characters of a longer id are shown; an id of 4 characters
    or fewer is fully masked.
    """
    if len(duid) <= _SHOWN_CHARS:
        return "***"
    return f"...{duid[-_SHOWN_CHARS:]}"
