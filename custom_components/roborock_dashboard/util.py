"""Small helpers without dependencies on the rest of the integration."""


def short_id(duid: str) -> str:
    """Return a short, non-secret label for a device id.

    Only the last 4 characters of a longer id are shown; an id of 4 characters
    or fewer is fully masked.
    """
    if len(duid) <= 4:
        return "***"
    return f"...{duid[-4:]}"
