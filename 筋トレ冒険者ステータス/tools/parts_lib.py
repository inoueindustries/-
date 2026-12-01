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
    rows = [top + i for i in range(len(widths)) if widths[i] >= 0.9 * wmax]
    xs = np.concatenate([np.nonzero(mask[y])[0] for y in rows])
    return {'cx': float((xs.min() + xs.max()) / 2), 'chin': int(chin), 'w': int(wmax), 'top': int(top)}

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
                an['chin'] = int(round(an['top'] + ratio_f * st['w'])); an['w'] = st['w']; an['cut'] = True
        an['view'] = view_of(f); an['expr'] = expr_of(f)
        out[f] = an
    return out

SRC_OF = {('f', 'n'): 'squat-0', ('f', 'e'): 'squat-2', ('s', 'n'): 'pushup-0', ('s', 'e'): 'pushup-2'}

def erase_head(a, an):
    """体のコマから はげ頭を けす（棒と手は のこす）"""
    out = a.copy(); H, W = a.shape[:2]
    m = head_blob(a, an['w'])
    m = dilate(m, 3) if m is not None else np.zeros((H, W), bool)
    yy, xx = np.mgrid[0:H, 0:W]
    cy = (an['top'] + an['chin']) / 2; ry = (an['chin'] - an['top']) / 2 + 4; rx = an['w'] / 2 + 9
    ell = ((xx - an['cx']) / rx) ** 2 + ((yy - cy) / ry) ** 2 <= 1
    h, s, v = hsv(a)
    keep = (s < 0.15) & (v > 0.3)            # 棒（灰色）は のこす
    m = (m | ell) & ~keep & (yy <= an['chin'] + 3)
    out[m] = 0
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
