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
    key = os.environ["GEMINI_API_KEY"]
    r = requests.post(
        f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
        headers={"x-goog-api-key": key, "Content-Type": "application/json"},
        json={"systemInstruction": {"parts": [{"text": system}]},
              "contents": [{"role": "user", "parts": [{"text": user}]}],
              "generationConfig": {"temperature": 0.8, "responseMimeType": "application/json"}},
        timeout=180)
    r.raise_for_status()
    return r.json()["candidates"][0]["content"]["parts"][0]["text"]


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
