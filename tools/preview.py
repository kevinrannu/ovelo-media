"""Contact sheet per day for review: python3 tools/preview.py media/<week>/plan.json -> media/<week>/preview-<date>.jpg"""
import json, sys, subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
ROOT = Path(__file__).resolve().parent.parent
plan = Path(sys.argv[1]).resolve(); out = plan.parent
items = json.loads(plan.read_text(encoding="utf-8"))
try:
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
except Exception:
    font = ImageFont.load_default()
def thumb(it):
    fmt = it["format"]
    if it.get("file"):
        f = ROOT / it["file"]
        if f.suffix == ".mp4":
            tmp = out / f"_{it['id']}.jpg"; subprocess.run(["ffmpeg","-v","error","-y","-ss","1","-i",str(f),"-frames:v","1",str(tmp)],check=True); return [Image.open(tmp)]
        return [Image.open(f)]
    if fmt == "carousel": return [Image.open(out / f"{it['id']}-{n+1}.jpg") for n in range(len(it["slides"]))]
    if fmt == "reel": return [Image.open(out / "frames" / f"{it['id']}-{n+1}.jpg") for n in range(len(it["slides"]))]
    return [Image.open(out / f"{it['id']}.jpg")]
for date in sorted({i["date"] for i in items}):
    day = sorted([i for i in items if i["date"] == date], key=lambda i: i["time"])
    cells = []
    for it in day:
        for n, im in enumerate(thumb(it)):
            im = im.convert("RGB"); im.thumbnail((270, 480)); cells.append((f"{it['time']} {it['format']}" + (f" {n+1}" if n else ""), im))
    cols = 8; W, H = 280, 520; rows = (len(cells) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * W, rows * H + 10), "white"); d = ImageDraw.Draw(sheet)
    for k, (label, im) in enumerate(cells):
        x, y = (k % cols) * W + 5, (k // cols) * H + 5
        sheet.paste(im, (x, y)); d.text((x, y + 485), label, fill="black", font=font)
    sheet.save(out / f"preview-{date}.jpg", quality=82)
    for f in out.glob("_*.jpg"): f.unlink()
    print("preview", date)
