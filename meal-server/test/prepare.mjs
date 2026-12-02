// 写真を アプリと 同じ 大きさ（長い辺 1024px・JPEG）に そろえる。test/photos/ → test/photos-small/
// Mac は 最初から入っている sips を、それ以外は python3 + Pillow を つかう（iPhone の HEIC も OK）
import fs from "node:fs";
import path from "node:path";
import { execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";
const here = path.dirname(fileURLToPath(import.meta.url));
const src = path.join(here, "photos"), dst = path.join(here, "photos-small");
fs.mkdirSync(dst, { recursive: true });
const hasSips = (() => { try { execFileSync("sips", ["--help"], { stdio: "ignore" }); return true; } catch { return false; } })();
let n = 0;
for (const f of fs.readdirSync(src).sort()) {
  if (!/\.(jpe?g|png|webp|heic)$/i.test(f)) continue;
  const out = path.join(dst, f.replace(/\.[^.]+$/, "") + ".jpg");
  try {
    if (hasSips) execFileSync("sips", ["-Z", "1024", "-s", "format", "jpeg", "-s", "formatOptions", "85", path.join(src, f), "--out", out], { stdio: "ignore" });
    else execFileSync("python3", ["-c", "import sys;from PIL import Image,ImageOps;im=ImageOps.exif_transpose(Image.open(sys.argv[1])).convert('RGB');im.thumbnail((1024,1024));im.save(sys.argv[2],quality=85)", path.join(src, f), out]);
    n++;
  } catch (e) { console.log("skip", f); }
}
console.log(`${n}枚 → test/photos-small/`);
