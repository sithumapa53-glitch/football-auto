"""Ask Claude for an original script, title, description and hashtags."""
import json
import os
import re

import requests

from .config import CLAUDE_MODEL, FORMATS

GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")

SYSTEM = """You write scripts for an original English football (soccer) news/explainer YouTube channel.
HARD RULES:
- Use ONLY facts present in the provided headlines/summaries. Never invent scores, quotes, stats or transfer fees.
- Rumours must be worded as reports/claims ("reportedly", "according to reports"), never as confirmed.
- Write fully in your own words. Do not copy sentences from the sources.
- No match footage, no broadcaster/league logos, no real commentary. Visual ideas must be generic
  (stadium, crowd, ball, pitch, boots, training) so free stock footage can match them.
- Energetic, clear, confident tone. Hook in the first sentence. No filler, no 'smash that like button' spam;
  one short call-to-action at the end is fine.
- Title: max 70 chars, curiosity + keyword, no clickbait lies, no ALL CAPS sentences.
Return ONLY valid JSON."""

SCHEMA = """{
 "chosen_headline": "exact headline text you picked from the list",
 "title": "...",
 "description": "2-4 short paragraphs, ends with a line asking viewers to subscribe",
 "hashtags": ["#Football", "..."],   // 3-5 items, most relevant first
 "tags": ["keyword", "..."],          // 8-15 search keywords, no # sign
 "thumbnail_text": "max 4 words",
 "scenes": [
   {"narration": "spoken text for this scene",
    "on_screen_text": "max 8 words shown on screen",
    "stock_query": "2-3 generic words for stock footage, e.g. 'football stadium night'"}
 ]
}"""


def _ask(system: str, user: str) -> str:
    """Use Claude if ANTHROPIC_API_KEY is set, otherwise free Gemini."""
    if os.getenv("ANTHROPIC_API_KEY"):
        import anthropic
        msg = anthropic.Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"]).messages.create(
            model=CLAUDE_MODEL, max_tokens=6000, system=system,
            messages=[{"role": "user", "content": user}])
        return "".join(b.text for b in msg.content if b.type == "text")
    return _gemini(system, user)


_GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"
_GEMINI_FALLBACKS = ["gemini-3.5-flash", "gemini-3.1-flash-lite", "gemini-3-flash-preview",
                     "gemini-2.5-flash", "gemini-2.5-flash-lite"]


def _gemini_call(name, system, user, headers):
    return requests.post(
        f"{_GEMINI_BASE}/models/{name}:generateContent",
        headers=headers,
        json={"systemInstruction": {"parts": [{"text": system}]},
              "contents": [{"role": "user", "parts": [{"text": user}]}],
              "generationConfig": {"temperature": 0.8, "responseMimeType": "application/json"}},
        timeout=180)


def _gemini(system: str, user: str) -> str:
    headers = {"x-goog-api-key": os.environ["GEMINI_API_KEY"], "Content-Type": "application/json"}
    tried, last = [], None
    candidates = [GEMINI_MODEL] + _GEMINI_FALLBACKS
    while candidates:
        name = candidates.pop(0)
        if name in tried:
            continue
        tried.append(name)
        r = _gemini_call(name, system, user, headers)
        if r.status_code in (404, 429, 503):  # model missing / quota / busy: try the next one
            print(f"[gemini] {name} -> HTTP {r.status_code}, trying next")
            last = r
        else:
            r.raise_for_status()
            print(f"[gemini] using {name}")
            return r.json()["candidates"][0]["content"]["parts"][0]["text"]
        if not candidates:  # nothing left: ask the API which flash models this key can use
            try:
                lst = requests.get(f"{_GEMINI_BASE}/models", headers=headers,
                                   params={"pageSize": 200}, timeout=30).json().get("models", [])
                candidates = [m["name"].split("/")[-1] for m in lst
                              if "generateContent" in m.get("supportedGenerationMethods", [])
                              and "flash" in m["name"]
                              and not any(x in m["name"] for x in ("image", "tts", "live", "audio", "robotics"))]
                candidates = [c for c in candidates if c not in tried][:6]
                print(f"[gemini] discovered models: {candidates}")
            except Exception as e:
                print(f"[gemini] model discovery failed: {e}")
    last.raise_for_status()


def generate(fmt: str, candidates: list[dict], already_today: list[str]) -> dict:
    f = FORMATS[fmt]
    heads = "\n".join(f"- {c['title']} :: {c['summary']}" for c in candidates)
    avoid = "\n".join(f"- {t}" for t in already_today) or "(none)"
    kind = (
        "a YouTube SHORT (vertical, under 55 seconds when spoken)"
        if fmt == "short"
        else "a LONG YouTube video (about 5-6 minutes when spoken) with an intro hook, clear sections and outro"
    )
    user = f"""Pick the single most engaging, widely-searched story from the list and write {kind}.
Target: exactly {f['scenes']} scenes, about {f['words']} spoken words in total.
Do NOT choose these (already covered today):
{avoid}

HEADLINES:
{heads}

Return JSON in this shape:
{SCHEMA}"""
    text = _ask(SYSTEM, user)
    m = re.search(r"\{.*\}", text, re.S)
    try:
        data = json.loads(m.group(0))
    except json.JSONDecodeError:  # model copied the // comments from the schema
        data = json.loads(re.sub(r"\s//[^\n\"]*$", "", m.group(0), flags=re.M))
    _validate(data)
    if fmt == "short" and "#Shorts" not in data["hashtags"]:
        data["hashtags"].append("#Shorts")
    return data


def _validate(d):
    for k in ("title", "description", "hashtags", "scenes", "chosen_headline"):
        if k not in d:
            raise ValueError(f"script missing {k}")
    if not d["scenes"]:
        raise ValueError("no scenes")
    d["title"] = d["title"][:95]
