"""Collect today's football headlines and rank them by 'trendiness'.

Trend signal = how many different feeds mention the same story words,
plus recency. Only headlines/short summaries are used as FACT inputs.
"""
import json
import re
import time
import xml.etree.ElementTree as ET
from collections import Counter
from email.utils import parsedate_to_datetime

import requests

from .config import FEEDS, HISTORY_JSON

STOP = set("the a an and or of to in on for with at by from is are was were be as it its this that his her their after before over into vs v new says say could will".split())


def _words(t):
    return {w for w in re.findall(r"[a-z']{3,}", t.lower()) if w not in STOP}


def fetch_items():
    items = []
    for url in FEEDS:
        try:
            r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0"})
            r.raise_for_status()
            root = ET.fromstring(r.content)
        except Exception as e:  # one bad feed must not kill the run
            print(f"[topics] feed failed {url}: {e}")
            continue
        for it in root.iter("item"):
            title = (it.findtext("title") or "").strip()
            desc = re.sub(r"<[^>]+>", "", it.findtext("description") or "").strip()
            pub = it.findtext("pubDate")
            try:
                ts = parsedate_to_datetime(pub).timestamp() if pub else time.time()
            except Exception:
                ts = time.time()
            if title:
                items.append({"title": title, "summary": desc[:300], "ts": ts, "src": url})
    return items


def load_used():
    try:
        return set(json.loads(HISTORY_JSON.read_text())["used"])
    except Exception:
        return set()


def rank(items, limit=25):
    used = load_used()
    wsets = [_words(i["title"]) for i in items]
    freq = Counter(w for ws in wsets for w in ws)
    now = time.time()
    scored = []
    for it, ws in zip(items, wsets):
        if it["title"] in used:
            continue
        overlap = sum(freq[w] - 1 for w in ws)  # shared with other headlines
        age_h = max((now - it["ts"]) / 3600, 0)
        recency = max(0, 24 - age_h) / 24
        scored.append((overlap * 0.6 + recency * 10, it))
    scored.sort(key=lambda x: x[0], reverse=True)
    out, seen = [], []
    for _, it in scored:  # drop near-duplicates
        ws = _words(it["title"])
        if any(len(ws & s) / max(len(ws | s), 1) > 0.6 for s in seen):
            continue
        seen.append(ws)
        out.append(it)
        if len(out) >= limit:
            break
    return out


def mark_used(titles):
    used = list(load_used()) + list(titles)
    HISTORY_JSON.write_text(json.dumps({"used": used[-500:]}, indent=1))
