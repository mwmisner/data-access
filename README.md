# Personal Data Access API

Read-only FastAPI service that exposes your Google Takeout (YouTube) and Spotify data export over HTTP. Designed to be called by AI agents (e.g. OpenClaw / Claude).

## Prerequisites

- Docker + Docker Compose
- Google Takeout export extracted somewhere on your machine
- Spotify "Download your data" export extracted somewhere on your machine

---

## Quick Start

### 1. Copy and edit the env file

```bash
cp .env.example .env
# Edit .env and set TAKEOUT_PATH and SPOTIFY_PATH
```

### 2. Build and run

```bash
docker compose up --build
```

The API will be available at `http://localhost:8000`.

### 3. View the auto-generated API docs

Open `http://localhost:8000/docs` in your browser for the interactive Swagger UI.

---

## Data Directory Layout

### Google Takeout (YouTube)

When you extract the Takeout ZIP, it typically looks like:

```
Takeout/
  YouTube and YouTube Music/
    history/
      watch-history.json
      search-history.json
    playlists/
      Liked videos.json
      <Your Playlist>.json
    subscriptions/
      subscriptions.json
    comments/
      comments.json
    videos/
      videos.json
```

Set `TAKEOUT_PATH` to the folder that **contains** the `Takeout/` directory.

### Spotify Export

When you extract the Spotify ZIP it looks like:

```
MyData/
  Streaming_History_Audio_2023.json
  Streaming_History_Audio_2024.json
  Playlist1.json
  YourLibrary.json
  SearchQueries.json
  Follow.json
  Inferences.json
  UserData.json
```

Set `SPOTIFY_PATH` to the folder containing these files directly (e.g. the `MyData/` folder).

---

## Environment Variables

| Variable | Default | Description |
|---|---|---|
| `TAKEOUT_PATH` | `./data/takeout` | Host path to your Google Takeout folder |
| `SPOTIFY_PATH` | `./data/spotify` | Host path to your Spotify export folder |
| `YOUTUBE_SUBDIR` | `takeout/Takeout/YouTube and YouTube Music` | Path inside `/data` to YouTube data |
| `SPOTIFY_SUBDIR` | `spotify` | Path inside `/data` to Spotify data |

---

## API Endpoints

### Health
- `GET /health`

### YouTube
| Endpoint | Description |
|---|---|
| `GET /youtube/watch-history` | Watch history (`?q=`, `?limit=`, `?offset=`) |
| `GET /youtube/search-history` | Search history |
| `GET /youtube/playlists` | List all playlists |
| `GET /youtube/playlists/{name}` | Items in a specific playlist |
| `GET /youtube/liked-videos` | Liked videos |
| `GET /youtube/subscriptions` | Channel subscriptions |
| `GET /youtube/comments` | Your comments |
| `GET /youtube/videos` | Your uploaded videos |

### Spotify
| Endpoint | Description |
|---|---|
| `GET /spotify/streaming-history/audio` | Audio play history (`?q=`, `?min_ms_played=`) |
| `GET /spotify/streaming-history/video` | Video play history |
| `GET /spotify/library` | Full library object |
| `GET /spotify/library/tracks` | Saved tracks |
| `GET /spotify/library/albums` | Saved albums |
| `GET /spotify/library/artists` | Followed artists |
| `GET /spotify/library/podcasts` | Saved podcasts |
| `GET /spotify/playlists` | List all playlists |
| `GET /spotify/playlists/{filename}` | Items in a specific playlist |
| `GET /spotify/search-queries` | Search history |
| `GET /spotify/follows` | Followed artists/users |
| `GET /spotify/inferences` | Spotify's inferences about you |
| `GET /spotify/userdata` | Profile data |

All list endpoints support `?limit=` and `?offset=` for pagination.

---

## Running Without Docker Compose

```bash
# Build
docker build -t data-access-api .

# Run
docker run -p 8000:8000 \
  -v /path/to/takeout:/data/takeout:ro \
  -v /path/to/spotify:/data/spotify:ro \
  -e DATA_ROOT=/data \
  -e YOUTUBE_SUBDIR="takeout/Takeout/YouTube and YouTube Music" \
  -e SPOTIFY_SUBDIR="spotify" \
  data-access-api
```
