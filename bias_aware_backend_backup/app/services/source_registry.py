# services/source_registry.py

import importlib
import pkgutil
from types import ModuleType
from typing import Dict, Optional

FEEDS_PACKAGE = "bias_aware_backend.app.feeds"


def _extract_feeds_dict(config_module: ModuleType) -> Optional[Dict[str, str]]:
    """Given a feeds.<source>.config module, return its FEEDS dict.
    Supports either FEEDS or UPPERCASE_*_FEEDS variable names.
    """
    # Preferred: a generic FEEDS variable
    feeds = getattr(config_module, "FEEDS", None)
    if isinstance(feeds, dict):
        return feeds

    # Fallback: any UPPERCASE var ending with _FEEDS that is a dict
    for attr in dir(config_module):
        if attr.isupper() and attr.endswith("_FEEDS"):
            candidate = getattr(config_module, attr)
            if isinstance(candidate, dict):
                return candidate
    return None


def load_all_sources() -> Dict[str, Dict[str, str]]:
    """Auto-discover all feed configs under app/feeds and load their dicts.

    Returns a mapping: { source_name: { category: rss_url, ... }, ... }
    where source_name is the directory name under app/feeds.
    """
    sources: Dict[str, Dict[str, str]] = {}

    pkg = importlib.import_module(FEEDS_PACKAGE)

    for finder, name, ispkg in pkgutil.iter_modules(pkg.__path__):
        # skip private or cache dirs
        if not ispkg or name.startswith("__"):
            continue
        try:
            config_module = importlib.import_module(f"{FEEDS_PACKAGE}.{name}.config")
        except ModuleNotFoundError:
            # no config for this subpackage; skip
            continue

        feeds_dict = _extract_feeds_dict(config_module)
        if feeds_dict and isinstance(feeds_dict, dict) and feeds_dict:
            sources[name] = feeds_dict

    return sources


def get_feed_url(source: str, category: str) -> Optional[str]:
    """Lookup a feed URL by source and category (case-insensitive)."""
    all_sources = load_all_sources()
    src = all_sources.get(source.lower())
    if not src:
        return None
    return src.get(category.lower())

