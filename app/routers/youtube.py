"""
YouTube Takeout router.

Handles both export formats Google Takeout may produce:
  - JSON format (newer exports)
  - HTML/CSV format (older or alternate exports)

Directory structure:
  history/
    watch-history.html  OR  watch-history.json
    search-history.html OR  search-history.json
  playlists/
    Liked videos.json
    <playlist name>.json
  subscriptions/
    subscriptions.csv   OR  subscriptions.json
  channels/
    channel.csv
  video metadata/
    videos.csv
"""

import csv
import json
import re
from io import StringIO
from pathlib import Path
from typing import Any, List

from fastapi import APIRouter, HTTPException, Query
from app.config import YOUTUBE_ROOT

router = APIRouter()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _require_dir(path: Path) -> Path:
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"Directory not found: {path.name}")
    return path


def _load_json(path: Path) -> Any:
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"File not found: {path.name}")
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def _load_csv(path: Path) -> List[dict]:
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"File not found: {path.name}")
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        return list(reader)


def _parse_watch_history_html(path: Path) -> List[dict]:
    """
    Parse Google Takeout watch-history.html into a list of dicts.
    Each entry looks like:
      <div class="content-cell ...">
        Watched <a href="https://www.youtube.com/watch?v=...">Title</a>
        <br>Channel <a href="...">Channel Name</a>
        <br>Jan 1, 2024, 12:00:00 PM EST
      </div>
    """
    html = path.read_text(encoding="utf-8")
    # Match each watch entry block
    blocks = re.findall(
        r'Watched\s*<a[^>]*href="([^"]*)"[^>]*>([^<]*)</a>'
        r'(?:.*?<a[^>]*href="([^"]*)"[^>]*>([^<]*)</a>)?'
        r'(?:.*?<br>([^<]+))?',
        html,
        re.DOTALL,
    )
    entries = []
    for b in blocks:
        video_url, title, channel_url, channel_name, timestamp = b
        entries.append({
            "title": title.strip() if title else None,
            "titleUrl": video_url.strip() if video_url else None,
            "channelName": channel_name.strip() if channel_name else None,
            "channelUrl": channel_url.strip() if channel_url else None,
            "time": timestamp.strip() if timestamp else None,
        })
    return entries


def _parse_search_history_html(path: Path) -> List[dict]:
    """Parse search-history.html into a list of dicts."""
    html = path.read_text(encoding="utf-8")
    blocks = re.findall(
        r'Searched for\s*<a[^>]*href="([^"]*)"[^>]*>([^<]*)</a>'
        r'(?:.*?<br>([^<]+))?',
        html,
        re.DOTALL,
    )
    entries = []
    for b in blocks:
        url, query, timestamp = b
        entries.append({
            "title": f"Searched for {query.strip()}" if query else None,
            "query": query.strip() if query else None,
            "titleUrl": url.strip() if url else None,
            "time": timestamp.strip() if timestamp else None,
        })
    return entries


def _history_dir() -> Path:
    return YOUTUBE_ROOT / "history"


def _playlists_dir() -> Path:
    return YOUTUBE_ROOT / "playlists"


def _subscriptions_dir() -> Path:
    return YOUTUBE_ROOT / "subscriptions"


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/watch-history")
def watch_history(
    limit: int = Query(100, ge=1, le=10000),
    offset: int = Query(0, ge=0),
    q: str = Query(None, description="Filter by title substring (case-insensitive)"),
):
    """Return YouTube watch history. Supports both JSON and HTML export formats."""
    hdir = _history_dir()

    json_path = hdir / "watch-history.json"
    html_path = hdir / "watch-history.html"

    if json_path.exists():
        data = _load_json(json_path)
        items = data if isinstance(data, list) else []
    elif html_path.exists():
        items = _parse_watch_history_html(html_path)
    else:
        raise HTTPException(status_code=404, detail="watch-history.json or watch-history.html not found")

    if q:
        q_lower = q.lower()
        items = [e for e in items if q_lower in (e.get("title") or "").lower()]

    total = len(items)
    return {"total": total, "offset": offset, "limit": limit, "items": items[offset: offset + limit]}


@router.get("/search-history")
def search_history(
    limit: int = Query(100, ge=1, le=10000),
    offset: int = Query(0, ge=0),
    q: str = Query(None, description="Filter by query substring (case-insensitive)"),
):
    """Return YouTube search history. Supports both JSON and HTML export formats."""
    hdir = _history_dir()

    json_path = hdir / "search-history.json"
    html_path = hdir / "search-history.html"

    if json_path.exists():
        data = _load_json(json_path)
        items = data if isinstance(data, list) else []
    elif html_path.exists():
        items = _parse_search_history_html(html_path)
    else:
        raise HTTPException(status_code=404, detail="search-history.json or search-history.html not found")

    if q:
        q_lower = q.lower()
        items = [e for e in items if q_lower in (e.get("title") or e.get("query") or "").lower()]

    total = len(items)
    return {"total": total, "offset": offset, "limit": limit, "items": items[offset: offset + limit]}


@router.get("/subscriptions")
def subscriptions(
    limit: int = Query(500, ge=1, le=10000),
    offset: int = Query(0, ge=0),
    q: str = Query(None, description="Filter by channel name substring"),
):
    """Return channel subscriptions. Supports both CSV and JSON export formats."""
    sdir = _subscriptions_dir()

    csv_path = sdir / "subscriptions.csv"
    json_path = sdir / "subscriptions.json"

    if csv_path.exists():
        items = _load_csv(csv_path)
    elif json_path.exists():
        data = _load_json(json_path)
        items = data if isinstance(data, list) else data.get("items", [])
    else:
        raise HTTPException(status_code=404, detail="subscriptions.csv or subscriptions.json not found")

    if q:
        q_lower = q.lower()
        items = [i for i in items if q_lower in str(i).lower()]

    total = len(items)
    return {"total": total, "offset": offset, "limit": limit, "items": items[offset: offset + limit]}


@router.get("/playlists")
def list_playlists():
    """List all playlist files available in the Takeout export."""
    pl_dir = _playlists_dir()
    if not pl_dir.exists():
        raise HTTPException(status_code=404, detail="Playlists directory not found")
    playlists = []
    for f in sorted(pl_dir.glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            items = data if isinstance(data, list) else data.get("items", [])
            playlists.append({"name": f.stem, "count": len(items), "file": f.name})
        except Exception:
            playlists.append({"name": f.stem, "count": None, "file": f.name})
    return {"playlists": playlists}


@router.get("/playlists/{name}")
def get_playlist(
    name: str,
    limit: int = Query(100, ge=1, le=10000),
    offset: int = Query(0, ge=0),
):
    """Return items in a specific playlist."""
    pl_dir = _playlists_dir()
    candidate = pl_dir / f"{name}.json"
    if not candidate.exists():
        matches = [f for f in pl_dir.glob("*.json") if f.stem.lower() == name.lower()]
        if not matches:
            raise HTTPException(status_code=404, detail=f"Playlist '{name}' not found")
        candidate = matches[0]

    raw = _load_json(candidate)
    items = raw if isinstance(raw, list) else raw.get("items", raw)
    total = len(items)
    return {"name": candidate.stem, "total": total, "offset": offset, "limit": limit, "items": items[offset: offset + limit]}


@router.get("/liked-videos")
def liked_videos(
    limit: int = Query(100, ge=1, le=10000),
    offset: int = Query(0, ge=0),
    q: str = Query(None),
):
    """Return liked videos."""
    pl_dir = _playlists_dir()
    if not pl_dir.exists():
        raise HTTPException(status_code=404, detail="Playlists directory not found")
    candidate = pl_dir / "Liked videos.json"
    if not candidate.exists():
        matches = list(pl_dir.glob("*iked*.json"))
        if not matches:
            raise HTTPException(status_code=404, detail="Liked videos file not found")
        candidate = matches[0]

    raw = _load_json(candidate)
    items = raw if isinstance(raw, list) else raw.get("items", raw)
    if q:
        q_lower = q.lower()
        items = [i for i in items if q_lower in str(i).lower()]
    total = len(items)
    return {"total": total, "offset": offset, "limit": limit, "items": items[offset: offset + limit]}


@router.get("/channels")
def channels(
    limit: int = Query(100, ge=1, le=10000),
    offset: int = Query(0, ge=0),
):
    """Return your channel info from channel.csv."""
    path = YOUTUBE_ROOT / "channels" / "channel.csv"
    items = _load_csv(path)
    total = len(items)
    return {"total": total, "offset": offset, "limit": limit, "items": items[offset: offset + limit]}


@router.get("/videos")
def my_videos(
    limit: int = Query(100, ge=1, le=10000),
    offset: int = Query(0, ge=0),
):
    """Return your uploaded videos from videos.csv."""
    # Try CSV first (this export format), then JSON
    csv_path = YOUTUBE_ROOT / "video metadata" / "videos.csv"
    json_path = YOUTUBE_ROOT / "videos" / "videos.json"

    if csv_path.exists():
        items = _load_csv(csv_path)
    elif json_path.exists():
        data = _load_json(json_path)
        items = data if isinstance(data, list) else data.get("videos", [])
    else:
        raise HTTPException(status_code=404, detail="videos.csv or videos.json not found")

    total = len(items)
    return {"total": total, "offset": offset, "limit": limit, "items": items[offset: offset + limit]}
