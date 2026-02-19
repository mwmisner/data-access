"""
Spotify data export router.

Spotify "Download your data" produces a ZIP that, when extracted, contains
files like:
  Streaming_History_Audio_<year>.json   (or StreamingHistory0.json etc.)
  Streaming_History_Video_<year>.json
  Playlist1.json, Playlist2.json ...    (your playlists)
  YourLibrary.json                      (saved albums, artists, tracks, episodes)
  Follow.json                           (followed artists/users)
  SearchQueries.json
  Inferences.json
  UserData.json
  Payments.json
  Identity.json

File names vary slightly between export generations; the router tries
several known variants.
"""

import json
from pathlib import Path
from typing import Any, List

from fastapi import APIRouter, HTTPException, Query
from app.config import SPOTIFY_ROOT

router = APIRouter()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _load_json(path: Path) -> Any:
    if not path.exists():
        raise HTTPException(
            status_code=404,
            detail=f"File not found: {path.name} (looked in {SPOTIFY_ROOT})",
        )
    with path.open(encoding="utf-8") as f:
        return json.load(f)


def _find_files(pattern: str) -> List[Path]:
    """Glob for files matching pattern under SPOTIFY_ROOT."""
    if not SPOTIFY_ROOT.exists():
        raise HTTPException(status_code=404, detail=f"Spotify data directory not found at {SPOTIFY_ROOT}")
    return sorted(SPOTIFY_ROOT.glob(pattern))


def _merge_streaming_history(*glob_patterns: str) -> List[dict]:
    """Load and concatenate all matching streaming history files (tries each pattern in order)."""
    for pattern in glob_patterns:
        files = _find_files(pattern)
        if files:
            result = []
            for f in files:
                data = json.loads(f.read_text(encoding="utf-8"))
                if isinstance(data, list):
                    result.extend(data)
            return result
    return []


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@router.get("/streaming-history/audio")
def audio_streaming_history(
    limit: int = Query(100, ge=1, le=50000),
    offset: int = Query(0, ge=0),
    q: str = Query(None, description="Filter by track or artist name (case-insensitive)"),
    min_ms_played: int = Query(0, ge=0, description="Minimum milliseconds played"),
):
    """
    Return audio streaming history (songs, podcasts).
    Merges all Streaming_History_Audio_*.json files.
    """
    # Try all known Spotify export filename formats
    items = _merge_streaming_history(
        "StreamingHistory_music_*.json",   # current format
        "Streaming_History_Audio_*.json",  # alternate format
        "StreamingHistory*.json",          # legacy format
    )

    if min_ms_played > 0:
        items = [i for i in items if (i.get("msPlayed") or 0) >= min_ms_played]
    if q:
        q_lower = q.lower()
        items = [
            i for i in items
            if q_lower in (i.get("trackName") or i.get("master_metadata_track_name") or "").lower()
            or q_lower in (i.get("artistName") or i.get("master_metadata_album_artist_name") or "").lower()
        ]

    total = len(items)
    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "items": items[offset : offset + limit],
    }


@router.get("/streaming-history/video")
def video_streaming_history(
    limit: int = Query(100, ge=1, le=50000),
    offset: int = Query(0, ge=0),
):
    """Return video streaming history (Spotify video content)."""
    items = _merge_streaming_history(
        "StreamingHistory_podcast_*.json",
        "Streaming_History_Video_*.json",
    )
    total = len(items)
    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "items": items[offset : offset + limit],
    }


@router.get("/library")
def library():
    """
    Return your saved library: tracks, albums, artists, episodes, etc.
    From YourLibrary.json.
    """
    path = SPOTIFY_ROOT / "YourLibrary.json"
    data = _load_json(path)
    return data


@router.get("/library/tracks")
def saved_tracks(
    limit: int = Query(100, ge=1, le=10000),
    offset: int = Query(0, ge=0),
    q: str = Query(None, description="Filter by track or artist name"),
):
    """Return saved tracks from your library."""
    path = SPOTIFY_ROOT / "YourLibrary.json"
    data = _load_json(path)
    items = data.get("tracks", [])
    if q:
        q_lower = q.lower()
        items = [
            i for i in items
            if q_lower in (i.get("trackName") or i.get("track") or "").lower()
            or q_lower in (i.get("artist") or i.get("artistName") or "").lower()
        ]
    total = len(items)
    return {
        "total": total,
        "offset": offset,
        "limit": limit,
        "items": items[offset : offset + limit],
    }


@router.get("/library/albums")
def saved_albums(
    limit: int = Query(100, ge=1, le=10000),
    offset: int = Query(0, ge=0),
):
    """Return saved albums from your library."""
    path = SPOTIFY_ROOT / "YourLibrary.json"
    data = _load_json(path)
    items = data.get("albums", [])
    total = len(items)
    return {"total": total, "offset": offset, "limit": limit, "items": items[offset : offset + limit]}


@router.get("/library/artists")
def saved_artists(
    limit: int = Query(100, ge=1, le=10000),
    offset: int = Query(0, ge=0),
):
    """Return followed artists from your library."""
    path = SPOTIFY_ROOT / "YourLibrary.json"
    data = _load_json(path)
    items = data.get("followedArtists", data.get("artists", []))
    total = len(items)
    return {"total": total, "offset": offset, "limit": limit, "items": items[offset : offset + limit]}


@router.get("/library/podcasts")
def saved_podcasts(
    limit: int = Query(100, ge=1, le=10000),
    offset: int = Query(0, ge=0),
):
    """Return saved podcasts/shows from your library."""
    path = SPOTIFY_ROOT / "YourLibrary.json"
    data = _load_json(path)
    items = data.get("shows", data.get("podcasts", []))
    total = len(items)
    return {"total": total, "offset": offset, "limit": limit, "items": items[offset : offset + limit]}


@router.get("/playlists")
def list_playlists():
    """List all exported playlists."""
    files = _find_files("Playlist*.json")
    result = []
    for f in files:
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
            name = data.get("name", f.stem)
            items = data.get("items", data.get("tracks", []))
            result.append({"name": name, "file": f.name, "count": len(items)})
        except Exception:
            result.append({"name": f.stem, "file": f.name, "count": None})
    return {"playlists": result}


@router.get("/playlists/{filename}")
def get_playlist(
    filename: str,
    limit: int = Query(100, ge=1, le=10000),
    offset: int = Query(0, ge=0),
):
    """
    Return tracks in a specific playlist.
    Use the 'file' value from /spotify/playlists (e.g. Playlist1.json).
    """
    path = SPOTIFY_ROOT / filename
    if not path.exists():
        # Try adding .json
        path = SPOTIFY_ROOT / f"{filename}.json"
    data = _load_json(path)
    name = data.get("name", path.stem)
    items = data.get("items", data.get("tracks", []))
    total = len(items)
    return {
        "name": name,
        "total": total,
        "offset": offset,
        "limit": limit,
        "items": items[offset : offset + limit],
    }


@router.get("/search-queries")
def search_queries(
    limit: int = Query(100, ge=1, le=10000),
    offset: int = Query(0, ge=0),
    q: str = Query(None, description="Filter by query text"),
):
    """Return your Spotify search history."""
    path = SPOTIFY_ROOT / "SearchQueries.json"
    data = _load_json(path)
    items = data if isinstance(data, list) else data.get("searches", data)
    if q:
        q_lower = q.lower()
        items = [i for i in items if q_lower in str(i).lower()]
    total = len(items)
    return {"total": total, "offset": offset, "limit": limit, "items": items[offset : offset + limit]}


@router.get("/follows")
def follows():
    """Return followed artists and users."""
    path = SPOTIFY_ROOT / "Follow.json"
    data = _load_json(path)
    return data


@router.get("/inferences")
def inferences(
    limit: int = Query(100, ge=1, le=10000),
    offset: int = Query(0, ge=0),
):
    """Return Spotify's inferences/interests about you."""
    path = SPOTIFY_ROOT / "Inferences.json"
    data = _load_json(path)
    items = data if isinstance(data, list) else data.get("inferences", data)
    total = len(items)
    return {"total": total, "offset": offset, "limit": limit, "items": items[offset : offset + limit]}


@router.get("/userdata")
def userdata():
    """Return your Spotify user profile data."""
    # Spotify uses "Userdata.json" (lowercase d) in current exports
    for name in ("Userdata.json", "UserData.json"):
        path = SPOTIFY_ROOT / name
        if path.exists():
            return _load_json(path)
    raise HTTPException(status_code=404, detail="Userdata.json not found")
