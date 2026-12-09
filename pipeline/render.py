"""Assemble scenes into a finished MP4 with ffmpeg + Pillow text cards."""
import random
import subprocess
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from .config import FORMATS, MUSIC_DIR
from . import media

FONT_PATHS = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/noto/NotoSans-Bold.ttf",
]


def font(size):
    for p in FONT_PATHS:
        if Path(p).exists():
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def _gradient(w, h, seed):
    rnd = random.Random(seed)
    top = (rnd.randint(5, 30), rnd.randint(60, 130), rnd.randint(30, 80))
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        k = y / h
        d.line([(0, y), (w, y)], fill=tuple(int(c * (1 - 0.7 * k)) for c in top))
    return img


def text_card(text, w, h, size) -> Image.Image:
    """Transparent PNG with bold caption box in the lower third."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    f = font(size)
    chars = max(10, int(w * 0.82 / (size * 0.55)))
    lines = textwrap.wrap(text.upper(), chars)
    lh = int(size * 1.25)
    box_h = lh * len(lines) + 50
    y0 = int(h * 0.68)
    d.rounded_rectangle([int(w * 0.05), y0, int(w * 0.95), y0 + box_h], 24, fill=(0, 0, 0, 170))
    y = y0 + 25
    for ln in lines:
        tw = d.textlength(ln, font=f)
        d.text(((w - tw) / 2, y), ln, font=f, fill=(255, 255, 255, 255),
               stroke_width=3, stroke_fill=(0, 0, 0, 255))
        y += lh
    return img


def render(script: dict, fmt: str, workdir: Path, out_path: Path) -> dict:
    cfg = FORMATS[fmt]
    w, h = cfg["w"], cfg["h"]
    workdir.mkdir(parents=True, exist_ok=True)
    portrait = fmt == "short"
    scene_files = []
    first_frame = None

    for i, sc in enumerate(script["scenes"]):
        wav = workdir / f"v{i}.mp3"
        dur = media.voiceover(sc["narration"], wav) + 0.35
        png = workdir / f"t{i}.png"
        text_card(sc.get("on_screen_text") or "", w, h, cfg["font"]).save(png)

        bg = media.stock_clip(sc.get("stock_query", "football stadium"), portrait)
        seg = workdir / f"s{i}.mp4"
        if first_frame is None:
            first_frame = bg
        if bg:
            vin = ["-stream_loop", "-1", "-i", str(bg)]
        else:
            g = workdir / f"g{i}.png"
            _gradient(w, h, i + len(script["title"])).save(g)
            if first_frame is None:
                first_frame = g
            vin = ["-loop", "1", "-i", str(g)]
        vf = (f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,"
              f"crop={w}:{h},setsar=1,fps=30,format=yuv420p[bg];"
              f"[bg][1:v]overlay=0:0[v]")
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", *vin, "-i", str(png), "-i", str(wav),
             "-filter_complex", vf, "-map", "[v]", "-map", "2:a",
             "-t", f"{dur:.2f}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
             "-c:a", "aac", "-ar", "44100", "-ac", "2", str(seg)], check=True)
        scene_files.append(seg)

    lst = workdir / "list.txt"
    lst.write_text("".join(f"file '{p.resolve()}'\n" for p in scene_files))
    joined = workdir / "joined.mp4"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0",
                    "-i", str(lst), "-c", "copy", str(joined)], check=True)

    # optional background music (royalty-free tracks YOU place in assets/music)
    tracks = [p for p in MUSIC_DIR.glob("*") if p.suffix.lower() in (".mp3", ".wav", ".m4a")]
    if tracks:
        music = random.choice(tracks)
        subprocess.run(
            ["ffmpeg", "-y", "-loglevel", "error", "-i", str(joined), "-stream_loop", "-1", "-i", str(music),
             "-filter_complex",
             "[1:a]volume=0.10[m];[0:a][m]amix=inputs=2:duration=first:dropout_transition=0[a]",
             "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-shortest", str(out_path)],
            check=True)
    else:
        joined.replace(out_path)

    thumb = None
    if fmt == "long":
        thumb = out_path.with_suffix(".jpg")
        make_thumbnail(script.get("thumbnail_text") or script["title"], first_frame, thumb)
    return {"video": out_path, "thumbnail": thumb, "seconds": media.duration(out_path)}


def make_thumbnail(text, frame_src, out):
    tmp = out.with_suffix(".frame.png")
    seek = ["-ss", "0.5"] if str(frame_src).endswith(".mp4") else []
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *seek, "-i", str(frame_src),
                    "-frames:v", "1", "-vf", "scale=1280:720:force_original_aspect_ratio=increase,crop=1280:720",
                    str(tmp)], check=True)
    img = Image.open(tmp).convert("RGB")
    ov = Image.new("RGBA", img.size, (0, 0, 0, 90))
    img = Image.alpha_composite(img.convert("RGBA"), ov)
    d = ImageDraw.Draw(img)
    f = font(150)
    lines = textwrap.wrap(text.upper(), 12)[:3]
    y = 360 - len(lines) * 90
    for ln in lines:
        tw = d.textlength(ln, font=f)
        d.text(((1280 - tw) / 2, y), ln, font=f, fill=(255, 221, 0, 255),
               stroke_width=8, stroke_fill=(0, 0, 0, 255))
        y += 175
    img.convert("RGB").save(out, quality=90)
    tmp.unlink(missing_ok=True)
