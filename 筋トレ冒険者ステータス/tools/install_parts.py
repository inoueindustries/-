"""キャラづくり（パーツ方式）の絵を アプリ用に まとめる。
使い方: python3 tools/install_parts.py <作業フォルダ>
  作業フォルダ/body-{m,f}-{服}/out/{stand,pullup-0..3,pushup-0..3,squat-0..3}.png  … 髪なし・顔なしの体（Codex）
  作業フォルダ/split-{ID}/out/{squat-0,squat-2,pushup-0,pushup-2}-{face,hair,hairback}.png … 顔・髪の切り分け（Codex）
出力: images/parts/body/<体>-<服>/<コマ>.png（頭を けした体、210x230）と bar-<i>.png（けんすいの横棒）
      images/parts/{face,hair,hairback}/<ID>/<もとのコマ>.png（切りぬき）と images/parts/parts.json（位置）
すべて 420x460 で計算してから 半分（210x230）に する。顔と髪は 体の頭の はば（見る向きごとの中央値）に そろえる。
"""
import sys, json, shutil
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parent))
import parts_lib as L

src = Path(sys.argv[1])
root = Path(__file__).resolve().parent.parent / "images" / "parts"
if root.exists(): shutil.rmtree(root)
for d in ("body", "face", "hair", "hairback"): (root / d).mkdir(parents=True)

def half(a):
    im = Image.fromarray(a).resize((a.shape[1] // 2, a.shape[0] // 2), Image.LANCZOS)
    im.putalpha(im.getchannel("A").point(lambda v: 255 if v >= 110 else 0))
    return im

def skin_ref(a, mask):
    h, s, v = L.hsv(a); m = mask & L.skin_mask(a)
    return np.median(h[m]), np.median(s[m]), np.median(v[m])

def match_skin(a, ref):
    """顔の肌の色を 体の肌の色に そろえる（かげの こさは そのまま）"""
    h, s, v = L.hsv(a); m = L.skin_mask(a)
    if m.sum() < 20: return a
    mh, ms, mv = np.median(h[m]), np.median(s[m]), np.median(v[m])
    nh = (h + (ref[0] - mh)) % 1; ns = np.clip(s * ref[1] / max(ms, 1e-3), 0, 1); nv = np.clip(v * ref[2] / max(mv, 1e-3), 0, 1)
    i = np.floor(nh * 6).astype(int) % 6; f = nh * 6 - np.floor(nh * 6)
    p, q, t = nv * (1 - ns), nv * (1 - f * ns), nv * (1 - (1 - f) * ns)
    rgb = np.select([i[..., None] == k for k in range(6)],
                    [np.stack(x, -1) for x in ((nv, t, p), (q, nv, p), (p, nv, t), (p, q, nv), (t, p, nv), (nv, p, q))])
    out = a.copy(); out[m, :3] = (rgb[m] * 255).round().astype(np.uint8)
    return out

# ---- 体 ----
bodies, widths, skin = {}, {"f": [], "s": []}, None
for d in sorted(src.glob("body-*-*")):
    if not (d / "out" / "squat-3.png").exists(): continue
    key = d.name[5:]
    fr = {f: L.rgba(d / "out" / f"{f}.png") for f in L.FRAMES}
    A = L.body_anchors(fr)
    o = root / "body" / key; o.mkdir()
    info = {}
    # けんすいの 鉄棒＝4コマで おなじ 画素（道着の 白と まちがえないように）
    pu = [fr[f"pullup-{i}"] for i in range(4)]
    bar = np.all([(x == pu[0]).all(-1) for x in pu[1:]], axis=0) & (pu[0][..., 3] > 128)
    for f in L.FRAMES:
        an = A[f]
        body = L.erase_head(fr[f], an)
        if key.endswith("-gi"): body = L.gi_to_green(body, bar if f.startswith("pullup") else np.zeros(bar.shape, bool))
        half(body).save(o / f"{f}.png", optimize=True)
        if f.startswith("pullup"): half(L.bar_overlay(fr[f])).save(o / f"bar-{f[-1]}.png", optimize=True)
        info[f] = {"cx": round(an["cx"] / 2, 1), "chin": round(an["chin"] / 2, 1), "v": an["view"], "e": an["expr"]}
        if not an.get("cut"): widths[an["view"]].append(an["w"])
    if key == "m-tshirt": skin = skin_ref(fr["stand"], L.head_blob(fr["stand"]))
    bodies[key] = info
W = {v: float(np.median(widths[v])) for v in widths}
print("bodies", list(bodies), "head width", W)

# ---- 顔・髪 ----
faces, hairs = {}, {}
for d in sorted(src.glob("split-*")):
    if not (d / "out" / "pushup-2-hair.png").exists(): continue
    pid = d.name[6:]
    faces[pid], hairs[pid] = {}, {}
    for k in ("squat-0", "squat-2", "pushup-0", "pushup-2"):
        face = L.rgba(d / "out" / f"{k}-face.png")
        an = L.face_anchor(face)
        sc = W["s" if k.startswith("pushup") else "f"] / an["w"]
        if skin is not None: face = match_skin(face, skin)
        for kind, a in (("face", face), ("hair", L.rgba(d / "out" / f"{k}-hair.png")), ("hairback", L.rgba(d / "out" / f"{k}-hairback.png"))):
            bb = Image.fromarray(a).getbbox()
            entry = {"cx": round(an["cx"] * sc / 2, 1), "chin": round(an["chin"] * sc / 2, 1), "top": round(an["top"] * sc / 2, 1)}
            if bb:
                im = Image.fromarray(a).resize((round(a.shape[1] * sc / 2), round(a.shape[0] * sc / 2)), Image.LANCZOS)
                im.putalpha(im.getchannel("A").point(lambda v: 255 if v >= 110 else 0))
                bb2 = im.getbbox()
                if bb2:
                    (root / kind / pid).mkdir(exist_ok=True)
                    im.crop(bb2).save(root / kind / pid / f"{k}.png", optimize=True)
                    entry.update({"x": bb2[0], "y": bb2[1]})
            (faces if kind == "face" else hairs)[pid].setdefault(k, {})[kind] = entry
json.dump({"bodies": bodies, "faces": faces, "hairs": hairs}, open(root / "parts.json", "w"), ensure_ascii=False, separators=(",", ":"))
print("faces/hairs", list(faces))
