"""Central settings. Edit this file to change upload times, voice, formats."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "output"
STATE = ROOT / "state"
ASSETS = ROOT / "assets"
MUSIC_DIR = ASSETS / "music"
QUEUE_JSON = ROOT / "docs" / "data" / "queue.json"
HISTORY_JSON = STATE / "history.json"

# ---- Upload slots (UTC). Sri Lanka = UTC+5:30 --------------------------------
# 16:30 SL = 11:00 UTC | 20:30 SL = 15:00 UTC | 23:30 SL = 18:00 UTC
# Pipeline runs once a day, renders all slots, and uploads them as PRIVATE
# with publishAt so YouTube itself publishes at the exact time.
SLOTS = [
    {"name": "slot1_short", "format": "short", "publish_utc": "11:00"},
    {"name": "slot2_long", "format": "long", "publish_utc": "15:00"},
    {"name": "slot3_short", "format": "short", "publish_utc": "18:00"},
]

# ---- Formats -----------------------------------------------------------------
FORMATS = {
    "short": {"w": 1080, "h": 1920, "scenes": 6, "words": 120, "font": 78},
    "long": {"w": 1920, "h": 1080, "scenes": 12, "words": 800, "font": 64},
}

# ---- Voice (free Microsoft Edge TTS, no API key) -----------------------------
VOICE = os.getenv("TTS_VOICE", "en-GB-RyanNeural")
VOICE_RATE = os.getenv("TTS_RATE", "+5%")

# ---- Claude ------------------------------------------------------------------
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-sonnet-5-5")

# ---- Feeds for trending topics (facts only; never re-use article text) -------
FEEDS = [
    "https://feeds.bbci.co.uk/sport/football/rss.xml",
    "https://www.espn.com/espn/rss/soccer/news",
    "https://news.google.com/rss/search?q=football+OR+soccer+when:1d&hl=en-GB&gl=GB&ceid=GB:en",
    "https://news.google.com/rss/search?q=transfer+news+football+when:1d&hl=en-GB&gl=GB&ceid=GB:en",
]

CATEGORY_ID = "17"  # YouTube category: Sports
CHANNEL_TAGLINE = os.getenv("CHANNEL_TAGLINE", "")
