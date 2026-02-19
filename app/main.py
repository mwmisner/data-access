from fastapi import FastAPI
from app.routers import youtube, spotify

app = FastAPI(
    title="Personal Data Access API",
    description="Read-only API over Google Takeout (YouTube) and Spotify export data.",
    version="1.0.0",
)

app.include_router(youtube.router, prefix="/youtube", tags=["YouTube"])
app.include_router(spotify.router, prefix="/spotify", tags=["Spotify"])


@app.get("/health")
def health():
    return {"status": "ok"}
