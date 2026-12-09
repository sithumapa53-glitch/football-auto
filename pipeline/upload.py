"""YouTube Data API v3 upload with scheduled publishing."""
import os

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

from .config import CATEGORY_ID

SCOPES = ["https://www.googleapis.com/auth/youtube.upload"]


def _service():
    creds = Credentials(
        None,
        refresh_token=os.environ["YT_REFRESH_TOKEN"],
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YT_CLIENT_ID"],
        client_secret=os.environ["YT_CLIENT_SECRET"],
        scopes=SCOPES,
    )
    creds.refresh(Request())
    return build("youtube", "v3", credentials=creds, cache_discovery=False)


def upload(video_path, thumb_path, script, publish_at_iso: str) -> str:
    yt = _service()
    desc = script["description"].strip() + "\n\n" + " ".join(script["hashtags"])
    body = {
        "snippet": {
            "title": script["title"],
            "description": desc[:4900],
            "tags": script.get("tags", [])[:15],
            "categoryId": CATEGORY_ID,
        },
        "status": {
            "privacyStatus": "private",      # required for scheduled publishing
            "publishAt": publish_at_iso,     # e.g. 2026-12-09T15:00:00Z
            "selfDeclaredMadeForKids": False,
            "containsSyntheticMedia": True,  # honest AI-voice disclosure
        },
    }
    media = MediaFileUpload(str(video_path), chunksize=8 * 1024 * 1024, resumable=True)
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    vid = resp["id"]
    if thumb_path and os.path.exists(thumb_path):
        try:
            yt.thumbnails().set(videoId=vid, media_body=MediaFileUpload(str(thumb_path))).execute()
        except Exception as e:  # thumbnails need a verified channel
            print(f"[upload] thumbnail skipped: {e}")
    return vid
