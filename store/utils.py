import json


def read_json(request):
    """Return the parsed JSON body as a dict, or None if it is missing or invalid."""
    try:
        data = json.loads(request.body or b"{}")
    except (ValueError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None
