import copy
import json
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent / "config.json"
VALID_ORDERS = {"relevance", "viewCount", "date", "rating"}
VALID_DURATIONS = {"any", "short", "medium", "long"}

DEFAULT_CONFIG = {
    "search": {
        "query": "curiosidades de ciencia",
        "queries": [],
        "published_within_days": 90,
        "language": "es",
        "strict_language": True,
        "include_unknown_language": True,
        "order": "viewCount",
        "duration": "medium",
        "max_results": 100,
        "page_size": 50,
        "max_pages": 5,
    },
    "research": {
        "max_videos_per_channel": 50,
    },
    "filters": {
        "min_views": 100000,
        "min_subscribers": 0,
        "max_subscribers": 50000,
        "max_channel_age_days": None,
        "include_unknown_subscribers": False,
        "min_age_days": 7,
        "min_duration_seconds": 240,
        "max_duration_seconds": 1200,
    },
}


def get_default_config():
    """Return a fresh copy of the default configuration dictionary."""
    return copy.deepcopy(DEFAULT_CONFIG)


def _validate_int(value, field_name, *, min_value=None, max_value=None, allow_none=False):
    """Validate an integer config field with optional nullability and bounds."""
    if value is None:
        if allow_none:
            return
        raise ValueError(f"{field_name} cannot be null")

    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{field_name} must be an integer")

    if min_value is not None and value < min_value:
        raise ValueError(f"{field_name} must be at least {min_value}")

    if max_value is not None and value > max_value:
        raise ValueError(f"{field_name} must be at most {max_value}")


def validate_config(config):
    """Validate a configuration dictionary and raise ValueError on invalid fields."""
    if not isinstance(config, dict):
        raise ValueError("Config root must be a JSON object")

    for section in ("search", "research", "filters"):
        if not isinstance(config.get(section), dict):
            raise ValueError(f"Missing or invalid '{section}' section")

    search = config["search"]
    research = config["research"]
    filters = config["filters"]

    # Validate search parameters
    if not isinstance(search.get("query"), str) or not search["query"].strip():
        raise ValueError("Search query cannot be empty")

    # Validate pagination parameters
    _validate_int(search.get("max_results"), "search.max_results", min_value=1, max_value=500)
    _validate_int(search.get("page_size"), "search.page_size", min_value=1, max_value=50)
    _validate_int(search.get("max_pages"), "search.max_pages", min_value=1, max_value=20)
    _validate_int(
        search.get("published_within_days"),
        "search.published_within_days",
        min_value=1,
        allow_none=True,
    )

    if search.get("order") not in VALID_ORDERS:
        raise ValueError("Invalid search order")

    if search.get("duration") not in VALID_DURATIONS:
        raise ValueError("Invalid video duration filter")

    language = search.get("language")
    if language is not None and (not isinstance(language, str) or not language.strip()):
        raise ValueError("search.language must be a non-empty string or null")

    for flag in ("strict_language", "include_unknown_language"):
        if flag in search and not isinstance(search[flag], bool):
            raise ValueError(f"search.{flag} must be a boolean")

    if "queries" in search:
        queries = search["queries"]
        if not isinstance(queries, list) or not all(isinstance(q, str) for q in queries):
            raise ValueError("search.queries must be a list of strings")

    # Validate channel research and selection filter bounds (get_video_details expects <= 50)
    _validate_int(
        research.get("max_videos_per_channel"),
        "research.max_videos_per_channel",
        min_value=1,
        max_value=50,
    )
    _validate_int(filters.get("min_views"), "filters.min_views", min_value=0)
    _validate_int(filters.get("min_subscribers"), "filters.min_subscribers", min_value=0, allow_none=True)
    _validate_int(filters.get("max_subscribers"), "filters.max_subscribers", min_value=0, allow_none=True)
    _validate_int(filters.get("max_channel_age_days"), "filters.max_channel_age_days", min_value=0, allow_none=True)
    _validate_int(filters.get("min_age_days"), "filters.min_age_days", min_value=0)
    _validate_int(filters.get("min_duration_seconds"), "filters.min_duration_seconds", min_value=0, allow_none=True)
    _validate_int(filters.get("max_duration_seconds"), "filters.max_duration_seconds", min_value=0, allow_none=True)

    if "include_unknown_subscribers" in filters and not isinstance(filters["include_unknown_subscribers"], bool):
        raise ValueError("filters.include_unknown_subscribers must be a boolean")

    min_subs = filters.get("min_subscribers")
    max_subs = filters.get("max_subscribers")
    if min_subs is not None and max_subs is not None and min_subs > max_subs:
        raise ValueError("min_subscribers cannot exceed max_subscribers")

    min_dur = filters.get("min_duration_seconds")
    max_dur = filters.get("max_duration_seconds")
    if min_dur is not None and max_dur is not None and min_dur > max_dur:
        raise ValueError("min_duration_seconds cannot exceed max_duration_seconds")

    return config


# Load and validate the research configuration
def load_config():
    """Load and validate configuration settings from config.json."""
    try:
        with CONFIG_PATH.open(encoding="utf-8") as file:
            config = json.load(file)
    except FileNotFoundError:
        return get_default_config()
    except json.JSONDecodeError as error:
        raise SystemExit(f"Invalid JSON: {error}")

    try:
        return validate_config(config)
    except ValueError as error:
        raise SystemExit(str(error))


def save_config(config):
    """Validate and persist configuration settings to config.json."""
    validated = validate_config(config)
    with CONFIG_PATH.open("w", encoding="utf-8") as file:
        json.dump(validated, file, indent=4, ensure_ascii=False)
    return validated


if __name__ == "__main__":
    loaded = load_config()
    print("Configuration loaded and validated successfully.")
    print(json.dumps(loaded, indent=4, ensure_ascii=False))
