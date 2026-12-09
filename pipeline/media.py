"""Voiceover (edge-tts) and royalty-free stock footage (Pexels API)."""
import asyncio
import hashlib
import os
import subprocess
from pathlib import Path

import requests

from .config import ASSETS, VOICE, VOICE_RATE

CACHE = ASSETS / "cache"
CACHE.mkdir(parents=True, exist_ok=True)


def duration(path: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", str(path)])
    return float(out.strip())


# ---------------------------------------------------------------- voiceover
async def _tts(text, out):
    import edge_tts
    await edge_tts.Communicate(text, VOICE, rate=VOICE_RATE).save(str(out))


def voiceover(text: str, out: Path) -> float:
    """Create narration mp3, return seconds."""
    try:
        asyncio.run(_tts(text, out))
    except Exception as e:
        print(f"[tts] edge-tts failed ({e}); using silent placeholder")
        secs = max(2.0, len(text.split()) / 2.6)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i",
                        "anullsrc=r=24000:cl=mono", "-t", str(secs), "-q:a", "9", str(out)], check=True)
    return duration(out)


# ------------------------------------------------------------ stock footage
def stock_clip(query: str, portrait: bool):
    """Return path to a free-licence Pexels video for the query, or None."""
    key = os.getenv("PEXELS_API_KEY")
    if not key:
        return None
    tag = hashlib.md5(f"{query}{portrait}".encode()).hexdigest()[:12]
    dest = CACHE / f"{tag}.mp4"
    if dest.exists():
        return dest
    try:
        r = requests.get(
            "https://api.pexels.com/videos/search",
            headers={"Authorization": key},
            params={"query": query, "per_page": 8,
                    "orientation": "portrait" if portrait else "landscape"},
            timeout=20)
        r.raise_for_status()
        for v in r.json().get("videos", []):
            files = sorted(v["video_files"], key=lambda x: x.get("width", 0))
            files = [f for f in files if f.get("file_type") == "video/mp4" and f.get("width", 0) >= 720]
            if not files:
                continue
            url = files[0]["link"]
            with requests.get(url, stream=True, timeout=60) as resp:
                resp.raise_for_status()
                with open(dest, "wb") as fh:
                    for chunk in resp.iter_content(1 << 20):
                        fh.write(chunk)
            return dest
    except Exception as e:
        print(f"[stock] {query!r} failed: {e}")
    return None
