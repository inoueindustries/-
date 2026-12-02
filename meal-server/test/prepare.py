"""写真を アプリと 同じ 大きさ（長い辺 1024px・JPEG）に そろえる。test/photos/ → test/photos-small/"""
import sys
from pathlib import Path
from PIL import Image, ImageOps
src = Path(__file__).parent / "photos"; dst = Path(__file__).parent / "photos-small"; dst.mkdir(exist_ok=True)
n = 0
for p in sorted(src.iterdir()):
    if p.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp", ".heic"): continue
    try: im = ImageOps.exif_transpose(Image.open(p)).convert("RGB")
    except Exception as e: print("skip", p.name, e); continue
    im.thumbnail((1024, 1024), Image.LANCZOS)
    im.save(dst / (p.stem + ".jpg"), quality=85); n += 1
print(n, "photos ->", dst)
