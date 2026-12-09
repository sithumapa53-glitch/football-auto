"""Daily run: pick topics -> script -> voice -> render -> schedule upload.

  python -m pipeline.main            # full run
  python -m pipeline.main --dry-run  # everything except the YouTube upload
  python -m pipeline.main --only 1   # only slot index 1
"""
import argparse
import datetime as dt
import json
import sys
import traceback

from . import render, scriptgen, topics
from .config import OUTPUT, QUEUE_JSON, SLOTS


def publish_time(hhmm: str) -> dt.datetime:
    now = dt.datetime.now(dt.timezone.utc)
    h, m = map(int, hhmm.split(":"))
    t = now.replace(hour=h, minute=m, second=0, microsecond=0)
    if t <= now + dt.timedelta(minutes=20):  # YouTube needs a future time
        t += dt.timedelta(days=1)
    return t


def load_queue():
    try:
        return json.loads(QUEUE_JSON.read_text())
    except Exception:
        return []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--only", type=int)
    args = ap.parse_args()

    items = topics.fetch_items()
    cands = topics.rank(items)
    print(f"[main] {len(items)} headlines, {len(cands)} candidates")
    if not cands:
        raise SystemExit("no candidate headlines")

    queue = load_queue()
    chosen_today = []
    for idx, slot in enumerate(SLOTS):
        if args.only is not None and idx != args.only:
            continue
        entry = {"slot": slot["name"], "format": slot["format"], "status": "failed"}
        try:
            script = scriptgen.generate(slot["format"], cands, chosen_today)
            chosen_today.append(script["chosen_headline"])
            when = publish_time(slot["publish_utc"])
            work = OUTPUT / f"{when:%Y%m%d}_{slot['name']}"
            res = render.render(script, slot["format"], work, work.with_suffix(".mp4"))
            entry.update(title=script["title"], hashtags=script["hashtags"],
                         publish_at=when.strftime("%Y-%m-%dT%H:%M:%SZ"),
                         seconds=round(res["seconds"]), headline=script["chosen_headline"])
            if args.dry_run:
                entry["status"] = "rendered (dry run)"
            else:
                from . import upload
                vid = upload.upload(res["video"], res["thumbnail"], script, entry["publish_at"])
                entry.update(video_id=vid, url=f"https://youtu.be/{vid}", status="scheduled")
                topics.mark_used([script["chosen_headline"]])
        except Exception as e:
            traceback.print_exc()
            entry["error"] = str(e)[:300]
        queue.append(entry)
        print("[main]", entry)

    QUEUE_JSON.parent.mkdir(parents=True, exist_ok=True)
    QUEUE_JSON.write_text(json.dumps(queue[-60:], indent=1))
    if any(e.get("status") == "failed" for e in queue[-len(SLOTS):]):
        sys.exit(1)  # make the GitHub run red so failures are visible


if __name__ == "__main__":
    main()
