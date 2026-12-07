"""Render a week of Ovelo Instagram content from a plan file.

Usage:
  python3 tools/render.py media/<week>/plan.json            # render everything missing
  python3 tools/render.py media/<week>/plan.json --force    # re-render all
  python3 tools/render.py media/<week>/plan.json --only ID  # one item

The plan is a JSON list of items. Each item:
  id        unique, e.g. "d1-post1"
  date      YYYY-MM-DD (Tallinn)
  time      HH:MM (Tallinn)
  format    post | carousel | reel | story
  caption   text for posts, carousels and reels (stories have none)
  file      (optional) an existing file in the repo to use as-is, e.g. "launch/01-intro.jpg"
  slides    list of slide specs (one for post/story, 2-10 for carousel, 3-6 frames for reel)

A slide spec has "t" (template) plus fields. Templates:
  panel    photo on top, white panel below: h, sub?, photo, pos?
  overlay  full photo with dark fade, white text at the bottom: h, sub?, photo, pos?
  type     text only: h, sub?, bg? (white|black|sand|sage|sky)
  list     heading and numbered rows: h, items [[title, detail?], ...], bg?, photo?
  quote    big quote: q, by?, bg?
  share    (story only) shows another item's image as "New post": ref (item id), h?
  cta      call to action: h, sub?, button, photo?
Post/carousel slides are 1080x1350, stories and reel frames 1080x1920.
Outputs go next to the plan: <id>.jpg, <id>-<n>.jpg for carousels, <id>.mp4 for reels.
"""
import asyncio, json, sys, subprocess, shutil
from pathlib import Path
from html import escape

ROOT = Path(__file__).resolve().parent.parent
FONTS = ROOT / "tools" / "fonts"
PHOTOS = ROOT / "library" / "photos"

BG = {"white": ("#ffffff", "#000000", "#5f5f5f"), "black": ("#0c0c0c", "#ffffff", "#bdbdbd"),
      "sand": ("#efe6da", "#1d1a16", "#6b6256"), "sage": ("#dfe7dc", "#16201a", "#55645a"),
      "sky": ("#dde8f2", "#111c26", "#52606d")}

CSS = f"""
@font-face {{ font-family: 'Familjen'; src: url('{FONTS.as_uri()}/familjen-grotesk-latin-wght-normal.woff2') format('woff2'); font-weight: 400 700; }}
@font-face {{ font-family: 'Familjen'; src: url('{FONTS.as_uri()}/familjen-grotesk-latin-ext-wght-normal.woff2') format('woff2'); font-weight: 400 700; unicode-range: U+0100-02BA; }}
@font-face {{ font-family: 'InterV'; src: url('{FONTS.as_uri()}/inter-latin-wght-normal.woff2') format('woff2'); font-weight: 100 900; }}
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
body {{ overflow: hidden; font-family: 'Familjen', sans-serif; }}
.c {{ position: relative; overflow: hidden; }}
.photo {{ position: absolute; inset: 0; background-size: cover; background-position: center; }}
.mark {{ position: absolute; display: flex; align-items: center; gap: 12px; font-family: 'InterV'; font-weight: 800; font-size: 34px; letter-spacing: -1.2px; }}
.mark svg {{ width: 40px; height: 40px; }}
h1 {{ font-weight: 600; letter-spacing: -0.03em; line-height: 1.03; text-wrap: balance; }}
p {{ font-weight: 400; line-height: 1.35; text-wrap: pretty; }}
.shade {{ position: absolute; inset: 0; background: linear-gradient(180deg, rgba(0,0,0,0) 35%, rgba(0,0,0,0.66) 100%); }}
.rows li {{ list-style: none; display: grid; grid-template-columns: 72px 1fr; padding: 28px 0; border-bottom: 2px solid var(--line); }}
.rows li:first-child {{ border-top: 2px solid var(--line); }}
.rows .n {{ font-size: 40px; opacity: .55; font-weight: 500; }}
.rows b {{ display: block; font-size: 46px; font-weight: 600; letter-spacing: -0.02em; line-height: 1.12; }}
.rows span {{ display: block; margin-top: 8px; font-size: 31px; opacity: .72; line-height: 1.3; }}
.btn {{ display: inline-block; font-size: 42px; font-weight: 600; padding: 26px 42px; border-radius: 16px; }}
"""

def ring(color):
    return (f'<svg viewBox="0 0 100 100"><circle cx="50" cy="50" r="40" fill="none" stroke="{color}" stroke-width="10" '
            f'stroke-dasharray="243.3 8" transform="rotate(-40 50 50)"/></svg>')

def mark(color, story):
    pos = "right:72px; bottom:250px;" if story else "right:72px; bottom:64px;"
    return f'<div class="mark" style="color:{color}; {pos}">{ring(color)}ovelo</div>'

def photo(name, pos="center"):
    path = PHOTOS / name
    if not path.exists():
        raise SystemExit(f"missing photo {name}")
    return f'<div class="photo" style="background-image:url(\'{path.resolve().as_uri()}\'); background-position:{pos};"></div>'

def t(s):
    return escape(s or "").replace("\n", "<br>")

def size(h, base, story):
    """Shrink headline size for long text."""
    n = len(h or "")
    k = 1.0 if n < 40 else 0.86 if n < 70 else 0.74 if n < 100 else 0.64
    return int(base * k * (1.12 if story else 1))

def slide_html(s, story, items_by_id, outdir):
    W, H = 1080, (1920 if story else 1350)
    top = 250 if story else 96          # story safe area
    bottom = 300 if story else 150
    tp = s["t"]
    bg, fg, muted = BG.get(s.get("bg", "white"), BG["white"])
    body = ""
    if tp == "panel":
        ph = 720 if story else 520
        body = (photo(s["photo"], s.get("pos", "center")) +
                f'<div style="position:absolute; left:0; right:0; bottom:0; height:{ph}px; background:{bg}; color:{fg}; padding:64px 72px 72px">'
                f'<h1 style="font-size:{size(s["h"], 74, story)}px">{t(s["h"])}</h1>'
                + (f'<p style="font-size:{34 if story else 32}px; margin-top:24px; color:{muted}; max-width:880px">{t(s.get("sub"))}</p>' if s.get("sub") else "")
                + '</div>' + mark(fg, story))
    elif tp == "overlay":
        body = (photo(s["photo"], s.get("pos", "center")) + '<div class="shade"></div>'
                f'<div style="position:absolute; left:72px; right:72px; bottom:{bottom + (40 if story else 0)}px; color:#fff">'
                f'<h1 style="font-size:{size(s["h"], 90, story)}px">{t(s["h"])}</h1>'
                + (f'<p style="font-size:{36 if story else 34}px; margin-top:24px; opacity:.92">{t(s.get("sub"))}</p>' if s.get("sub") else "")
                + '</div>' + mark("#fff", story))
    elif tp == "type":
        body = (f'<div style="position:absolute; inset:0; background:{bg}; color:{fg}; padding:{top}px 72px {bottom}px; display:flex; flex-direction:column; justify-content:center">'
                f'<h1 style="font-size:{size(s["h"], 104, story)}px">{t(s["h"])}</h1>'
                + (f'<p style="font-size:{40 if story else 36}px; margin-top:36px; color:{muted}; max-width:900px">{t(s.get("sub"))}</p>' if s.get("sub") else "")
                + '</div>' + mark(fg, story))
    elif tp == "list":
        photo_h = 0
        extra = ""
        if s.get("photo"):
            photo_h = 520 if story else 380
            extra = f'<div style="position:absolute; left:0; right:0; bottom:0; height:{photo_h}px; background:url(\'{(PHOTOS / s["photo"]).resolve().as_uri()}\') {s.get("pos", "center")}/cover"></div>'
        rows = "".join(
            f'<li><span class="n">{i + 1}</span><div><b>{t(r[0])}</b>' + (f'<span>{t(r[1])}</span>' if len(r) > 1 and r[1] else "") + '</div></li>'
            for i, r in enumerate(s["items"]))
        body = (f'<div style="position:absolute; inset:0; background:{bg}; color:{fg}; --line:{"rgba(255,255,255,.22)" if fg == "#ffffff" else "rgba(0,0,0,.12)"}; padding:{top}px 72px 0">'
                f'<h1 style="font-size:{size(s["h"], 84, story)}px">{t(s["h"])}</h1>'
                f'<ol class="rows" style="margin-top:56px">{rows}</ol></div>' + extra
                + mark("#fff" if s.get("photo") else fg, story))
    elif tp == "quote":
        body = (f'<div style="position:absolute; inset:0; background:{bg}; color:{fg}; padding:{top}px 80px {bottom}px; display:flex; flex-direction:column; justify-content:center">'
                f'<h1 style="font-size:{size(s["q"], 84, story)}px; font-weight:500">“{t(s["q"])}”</h1>'
                + (f'<p style="font-size:34px; margin-top:40px; color:{muted}">{t(s.get("by"))}</p>' if s.get("by") else "")
                + '</div>' + mark(fg, story))
    elif tp == "share":
        ref = items_by_id[s["ref"]]
        img = outdir / (f'{ref["id"]}-1.jpg' if ref["format"] == "carousel" else (ref.get("file") and (ROOT / ref["file"])) or f'{ref["id"]}.jpg')
        img = Path(img) if not isinstance(img, Path) else img
        if not img.is_absolute():
            img = outdir / img
        body = (f'<div style="position:absolute; inset:0; background:{bg}; color:{fg}"></div>'
                f'<div style="position:absolute; left:72px; right:72px; top:{top}px; color:{fg}"><h1 style="font-size:64px">{t(s.get("h") or "New post")}</h1></div>'
                f'<img src="{img.resolve().as_uri()}" style="position:absolute; left:120px; top:{top + 170}px; width:840px; height:1050px; object-fit:cover; border-radius:18px; box-shadow:0 30px 80px rgba(0,0,0,.18)">'
                + mark(fg, story))
    elif tp == "cta":
        has_photo = bool(s.get("photo"))
        body = ((photo(s["photo"], s.get("pos", "center")) + '<div class="shade" style="background:linear-gradient(180deg, rgba(0,0,0,.15), rgba(0,0,0,.7))"></div>') if has_photo
                else f'<div style="position:absolute; inset:0; background:{bg}"></div>')
        col = "#fff" if has_photo else fg
        btn_bg, btn_fg = ("#fff", "#000") if (has_photo or fg == "#ffffff") else ("#000", "#fff")
        body += (f'<div style="position:absolute; left:72px; right:72px; bottom:{bottom + 60}px; color:{col}">'
                 f'<h1 style="font-size:{size(s["h"], 92, story)}px">{t(s["h"])}</h1>'
                 + (f'<p style="font-size:38px; margin-top:28px; opacity:.9">{t(s.get("sub"))}</p>' if s.get("sub") else "")
                 + f'<div class="btn" style="margin-top:48px; background:{btn_bg}; color:{btn_fg}">{t(s["button"])}</div></div>'
                 + (f'<div class="mark" style="color:{col}; left:72px; top:{top}px">{ring(col)}ovelo</div>'))
    else:
        raise SystemExit(f"unknown template {tp}")
    return W, H, f"<html><head><style>{CSS}</style></head><body style='width:{W}px;height:{H}px'><div class='c' style='width:{W}px;height:{H}px'>{body}</div></body></html>"

def make_reel(frames, out):
    """Slideshow reel: each frame 2.6 s with a slow push-in, 0.4 s crossfades, silent, 1080x1920, 30 fps."""
    tmp = out.with_suffix(".tmp.mp4")
    d, xf = 2.6, 0.4
    inputs, filters = [], []
    for i, f in enumerate(frames):
        inputs += ["-i", str(f)]
        filters.append(f"[{i}:v]scale=1188:2112,zoompan=z='min(zoom+0.0011,1.08)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={int(d*30)}:s=1080x1920:fps=30,setsar=1,format=yuv420p[v{i}]")
    last = "v0"
    for i in range(1, len(frames)):
        off = round(i * (d - xf), 2)
        filters.append(f"[{last}][v{i}]xfade=transition=fade:duration={xf}:offset={off}[x{i}]")
        last = f"x{i}"
    cmd = ["ffmpeg", "-v", "error", "-y", *inputs, "-f", "lavfi", "-i", "anullsrc=r=44100:cl=stereo",
           "-filter_complex", ";".join(filters), "-map", f"[{last}]", "-map", f"{len(frames)}:a", "-shortest",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "96k",
           "-movflags", "+faststart", str(tmp)]
    subprocess.run(cmd, check=True)
    tmp.replace(out)

async def main():
    args = sys.argv[1:]
    plan_path = Path(args[0]).resolve()
    force = "--force" in args
    only = args[args.index("--only") + 1] if "--only" in args else None
    outdir = plan_path.parent
    items = json.loads(plan_path.read_text(encoding="utf-8"))
    by_id = {i["id"]: i for i in items}
    from playwright.async_api import async_playwright
    async with async_playwright() as p:
        try:
            browser = await p.chromium.launch()
        except Exception:
            browser = await p.chromium.launch(channel="chrome")
        page = await browser.new_page()
        # stories that share another item go last, so the shared image exists
        order = sorted(items, key=lambda i: any(s.get("t") == "share" for s in i.get("slides", [])))
        for it in order:
            if only and it["id"] != only:
                continue
            if it.get("file"):
                continue
            fmt = it["format"]
            story = fmt in ("story", "reel")
            if fmt == "carousel":
                targets = [outdir / f'{it["id"]}-{n + 1}.jpg' for n in range(len(it["slides"]))]
            elif fmt == "reel":
                targets = [outdir / "frames" / f'{it["id"]}-{n + 1}.jpg' for n in range(len(it["slides"]))]
            else:
                targets = [outdir / f'{it["id"]}.jpg']
            final = outdir / f'{it["id"]}.mp4' if fmt == "reel" else targets[-1]
            if final.exists() and not force:
                continue
            for s, target in zip(it["slides"], targets):
                W, H, html = slide_html(s, story, by_id, outdir)
                target.parent.mkdir(parents=True, exist_ok=True)
                src = outdir / "html" / (target.stem + ".html")
                src.parent.mkdir(exist_ok=True)
                src.write_text(html, encoding="utf-8")
                await page.set_viewport_size({"width": W, "height": H})
                await page.goto(src.resolve().as_uri())
                await page.evaluate("document.fonts.ready")
                await page.wait_for_timeout(150)
                await page.screenshot(path=str(target), type="jpeg", quality=90)
            if fmt == "reel":
                make_reel(targets, final)
            print("rendered", it["id"])
        await browser.close()
    shutil.rmtree(outdir / "html", ignore_errors=True)

if __name__ == "__main__":
    asyncio.run(main())
