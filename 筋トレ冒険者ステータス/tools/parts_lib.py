"""キャラづくり（パーツ方式）の共通処理：頭の位置（あご・中心・幅）を見つける、頭を消す など。"""
import numpy as np
from PIL import Image
from collections import deque

FRAMES = ['stand'] + [f'{k}-{i}' for k in ('pullup', 'pushup', 'squat') for i in range(4)]
def view_of(f): return 's' if f.startswith('pushup') else 'f'
def expr_of(f): return 'e' if f in ('pullup-2', 'pushup-2', 'squat-2') else 'n'

def rgba(path): return np.array(Image.open(path).convert('RGBA'))

def hsv(a):
    rgb = a[..., :3].astype(float) / 255
    mx, mn = rgb.max(-1), rgb.min(-1)
    v = mx; s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    d = np.maximum(mx - mn, 1e-6)
    h = np.where(mx == r, ((g - b) / d) % 6, np.where(mx == g, (b - r) / d + 2, (r - g) / d + 4)) / 6
    return h, s, v

def skin_mask(a):
    h, s, v = hsv(a)
    return (a[..., 3] > 128) & (h > 0.02) & (h < 0.13) & (s > 0.12) & (s < 0.62) & (v > 0.55)

def components(mask):
    H, W = mask.shape; lab = np.zeros((H, W), int); n = 0; out = []
    for y, x in zip(*np.nonzero(mask)):
        if lab[y, x]: continue
        n += 1; q = deque([(y, x)]); lab[y, x] = n; pts = []
        while q:
            cy, cx = q.popleft(); pts.append((cy, cx))
            for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                yy, xx = cy + dy, cx + dx
                if 0 <= yy < H and 0 <= xx < W and mask[yy, xx] and not lab[yy, xx]:
                    lab[yy, xx] = n; q.append((yy, xx))
        out.append(np.array(pts))
    return lab, out

def dilate(m, r):
    out = m.copy()
    for _ in range(r):
        o = out.copy()
        o[1:] |= out[:-1]; o[:-1] |= out[1:]; o[:, 1:] |= out[:, :-1]; o[:, :-1] |= out[:, 1:]
        out = o
    return out

def head_blob(a, ref_w=None):
    """肌色の いちばん大きい・まるい かたまり＝頭（はげ頭・顔レイヤー）。首までふくむ"""
    m = skin_mask(a)
    lab, comps = components(m)
    best, score = None, -1
    for k, pts in enumerate(comps):
        if len(pts) < 300: continue
        ys, xs = pts[:, 0], pts[:, 1]
        w, h = np.ptp(xs) + 1, np.ptp(ys) + 1
        fill = len(pts) / (w * h)
        sc = len(pts) * fill * (1.0 if 0.6 < w / h < 1.7 else 0.4)
        if ref_w: sc *= max(0.1, 1 - abs(w - ref_w) / ref_w)
        if sc > score: best, score = k + 1, sc
    return lab == best if best else None

def anchor_of(mask):
    """あご（はばが せまくなる所）・中心・はば"""
    ys = np.nonzero(mask.any(1))[0]
    widths = np.array([mask[y].sum() for y in range(ys.min(), ys.max() + 1)])
    top = ys.min(); imax = int(np.argmax(widths)); wmax = widths[imax]
    chin = top + len(widths) - 1
    for i in range(imax, len(widths)):
        if widths[i] < 0.62 * wmax: chin = top + i; break
    # 中心と はばは、耳より上（ひたいの 高さ）で はかる。耳が 片がわだけ 見えていても ずれない
    ys2 = [int(top + f * (chin - top)) for f in (0.3, 0.35, 0.4)]
    spans = []
    for y in ys2:
        xs = np.nonzero(mask[y])[0]
        if len(xs): spans.append((xs.min(), xs.max()))
    x0 = np.median([a for a, b in spans]); x1 = np.median([b for a, b in spans])
    return {'cx': float((x0 + x1) / 2), 'chin': int(chin), 'w': int(x1 - x0 + 1), 'wmax': int(wmax), 'top': int(top)}

def crossbar_rows(a):
    """けんすいの横棒の行（灰色が横に長く つづく行）"""
    h, s, v = hsv(a)
    gray = (a[..., 3] > 128) & (s < 0.12) & (v > 0.25)
    W = a.shape[1]; rows = [y for y in range(a.shape[0]) if gray[y].sum() > 0.45 * W]
    return (min(rows), max(rows)) if rows else None

def crossbar_band(a):
    h, s_, v = hsv(a)
    gray = (a[..., 3] > 128) & (s_ < 0.15)
    W = a.shape[1]; rows = [y for y in range(int(a.shape[0] * 0.4)) if gray[y].sum() > 0.3 * W]
    return (min(rows) - 3, max(rows) + 3) if rows else None

def body_anchors(frames_rgba):
    """体の13コマの 頭の位置。棒で 頭が 切れている コマは、立ち姿の 頭の たて横の比で あごを きめる"""
    out = {}
    st = anchor_of(head_blob(frames_rgba['stand']))
    ratio_f = (st['chin'] - st['top']) / st['w']
    sd = anchor_of(head_blob(frames_rgba['pushup-0'], st['w']))
    ratio_s = (sd['chin'] - sd['top']) / sd['w']
    for f, a in frames_rgba.items():
        m = head_blob(a, st['w']); an = anchor_of(m)
        if f.startswith('pullup'):
            cb = crossbar_band(a)
            if cb and cb[0] - 4 <= an['chin'] <= cb[1] + 6:
                an['chin'] = int(round(an['top'] + ratio_f * st['w'])); an['w'] = st['w']; an['wmax'] = st['wmax']; an['cut'] = True
        an['view'] = view_of(f); an['expr'] = expr_of(f)
        out[f] = an
    return out

SRC_OF = {('f', 'n'): 'squat-0', ('f', 'e'): 'squat-2', ('s', 'n'): 'pushup-0', ('s', 'e'): 'pushup-2'}

def erase_head(a, an):
    """体のコマから はげ頭を けす（棒と手は のこす）"""
    out = a.copy(); H, W = a.shape[:2]
    m = head_blob(a, an.get('wmax', an['w']))
    m = dilate(m, 3) if m is not None else np.zeros((H, W), bool)
    yy, xx = np.mgrid[0:H, 0:W]
    cy = (an['top'] + an['chin']) / 2; ry = (an['chin'] - an['top']) / 2 + 4; rx = an.get('wmax', an['w']) / 2 + 9
    ell = ((xx - an['cx']) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1
    h, s, v = hsv(a)
    keep = (s < 0.15) & (v > 0.3)            # 棒（灰色）は のこす
    m = (m | ell) & ~keep & (yy <= an['chin'] + 3)
    # あごの下に のこる はげ頭の ふちの線（こい色）も けす。首の 肌は のこす
    side = an.get('view') == 's'
    depth = 16 if side else 9
    xr = (xx >= an['cx'] - an['w'] / 2) & (xx <= an['cx'] + an['w'] * (0.9 if side else 0.5))
    green = (h >= 0.25) & (h <= 0.49) & (s > 0.2)
    low = (yy > an['chin'] + 3) & (yy <= an['chin'] + depth) & xr & (v < 0.42) & ~keep & ~skin_mask(a) & ~green
    out[m | low] = 0
    return out

def bar_overlay(a):
    """けんすいの横棒（灰色の所だけ）。頭の あとに かさねる"""
    band = crossbar_band(a)
    o = np.zeros_like(a)
    if not band: return o
    h, s, v = hsv(a)
    g = (a[..., 3] > 128) & (s < 0.15)
    y0, y1 = max(0, band[0]), band[1]
    o[y0:y1 + 1][g[y0:y1 + 1]] = a[y0:y1 + 1][g[y0:y1 + 1]]
    return o

def paste(dst, src, dx, dy, scale=1.0):
    im = Image.fromarray(src)
    if abs(scale - 1) > 0.04:
        im = im.resize((round(im.width * scale), round(im.height * scale)), Image.NEAREST)
    base = Image.fromarray(dst); base.alpha_composite(im, (int(round(dx)), int(round(dy))))
    return np.array(base)

def erode(m, r):
    return ~dilate(~m, r)

def face_anchor(a):
    """顔レイヤー（頭だけの絵）の あご・中心・はば。目や まゆで 肌が とぎれても いいように、ふちを 2px けずった 形で はかる"""
    m = erode(a[..., 3] > 128, 2)
    lab, comps = components(m)
    big = max(comps, key=len)
    mm = np.zeros_like(m); mm[big[:, 0], big[:, 1]] = True
    return anchor_of(mm)

def fill_holes(m):
    """外がわから つながっていない すきまを うめる（髪の 内がわ＝頭の上の 部分）"""
    H, W = m.shape; out = np.zeros((H + 2, W + 2), bool); mm = np.zeros((H + 2, W + 2), bool); mm[1:-1, 1:-1] = m
    q = deque([(0, 0)]); out[0, 0] = True
    while q:
        y, x = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            yy, xx = y + dy, x + dx
            if 0 <= yy < H + 2 and 0 <= xx < W + 2 and not out[yy, xx] and not mm[yy, xx]:
                out[yy, xx] = True; q.append((yy, xx))
    return ~out[1:-1, 1:-1]

def hair_hull(hair):
    """髪で おおわれる 頭の上の 部分（髪＋その内がわ）と、そこより下は 切らない 線（髪の 横の いちばん下）"""
    a = hair[..., 3] > 128
    if a.sum() < 30: return None, None
    # 髪の下の ふちを 左右で むすんで、内がわを うめる
    ys, xs = np.nonzero(a); x0, x1 = xs.min(), xs.max()
    m = dilate(a, 1).copy()
    cols = [x for x in range(x0, x1 + 1) if a[:, x].any()]
    # 左右の はしの 列の 下の ふちの 高さ
    def low(x): return np.nonzero(a[:, x])[0].max()
    k = max(3, (x1 - x0) // 8)
    yl = min(low(x) for x in range(x0, x0 + k) if a[:, x].any())
    yr = min(low(x) for x in range(x1 - k + 1, x1 + 1) if a[:, x].any())
    yline = min(yl, yr)
    m[yline, x0:x1 + 1] = True   # ふたを して 内がわを うめる
    hull = fill_holes(m)
    return hull, int(yline)

def to_hsv_rgb(h, s, v):
    i = np.floor(h * 6).astype(int) % 6; f = h * 6 - np.floor(h * 6)
    p, q, t = v * (1 - s), v * (1 - f * s), v * (1 - (1 - f) * s)
    return np.select([i[..., None] == k for k in range(6)],
                     [np.stack(x, -1) for x in ((v, t, p), (q, v, p), (p, v, t), (p, q, v), (t, p, v), (v, p, q))])

def gi_to_green(a, bar):
    """道着：白い布を 緑に（アプリの 色えらびで ぬりかえられるように）、緑の帯は 黒帯に"""
    out = a.copy(); h, s, v = hsv(a); al = a[..., 3] > 128
    belt = al & (h >= 0.25) & (h <= 0.49) & (s >= 0.28)
    g = np.clip(v * 0.32, 0, 1)
    out[belt, :3] = (np.stack([g, g, g * 1.05], -1)[belt] * 255).clip(0, 255).astype(np.uint8)
    white = al & (s < 0.18) & (v > 0.52) & ~bar & ~skin_mask(a) & ~belt
    nh = np.full(h.shape, 0.405); ns = np.full(h.shape, 0.72); nv = np.clip(v * 0.78, 0, 1)
    rgb = to_hsv_rgb(nh, ns, nv)
    out[white, :3] = (rgb[white] * 255).round().astype(np.uint8)
    return out
