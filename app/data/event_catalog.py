from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Dict, List, Optional

LIBRARY_PATH = Path(__file__).resolve().parent / "event_library.json"

MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]


@lru_cache(maxsize=1)
def load_event_library() -> List[Dict]:
    if not LIBRARY_PATH.exists():
        return []
    return json.loads(LIBRARY_PATH.read_text(encoding="utf-8"))


def get_events_by_month(month: Optional[int] = None, search: Optional[str] = None) -> List[Dict]:
    events = load_event_library()
    if month is not None and 1 <= month <= 12:
        events = [e for e in events if e.get("month_num") == month]
    if search and search.strip():
        q = search.strip().lower()
        events = [
            e for e in events
            if q in e.get("name", "").lower()
            or q in e.get("region", "").lower()
            or q in e.get("visual_theme", "").lower()
        ]
    return events


def find_event_by_id(event_id: str) -> Optional[Dict]:
    for e in load_event_library():
        if e.get("id") == event_id:
            return e
    # Allow matching by slug/name substring (e.g. "bathukamma", "sankranti", "diwali")
    key = event_id.strip().lower().replace("_", " ")
    for e in load_event_library():
        if key in e.get("short_name", "").lower() or key in e.get("name", "").lower():
            return e
    return None
