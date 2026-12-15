"""Fine alignment against the averaged empty dial + a needle reader that only takes thin lines."""
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

from align import P, RO, SRC, at, window_mask

HERE = Path(__file__).resolve().parents[3] / "Pressure training"      # outside the repo
FLAT2 = HERE / "flat2"
V0, V1, PER = -8.0, 108.0, 5
R = np.linspace(0.30, 0.955, 140) * RO
VS = np.arange(V0, V1, 1 / PER)
vv, rr = np.meshgrid(VS, R)
MX, MY = (m.astype(np.float32) for m in at(vv, rr))
_c = {}


def norm(g):
    """Brightness and glare taken away: the print against its paper."""
    g = g.astype(np.float32)
    light = cv2.GaussianBlur(cv2.dilate(g, np.ones((25, 25))), (0, 0), 14)
    return np.clip(g / np.maximum(light, 10), 0, 1.2)


def gray(flat):
    return flat.min(2).astype(np.float32) * 0.5 + cv2.cvtColor(flat, cv2.COLOR_BGR2GRAY) * 0.5


def clean_dial():
    if "c" not in _c:
        _c["c"] = np.load(HERE / "clean2d.npy")
    return _c["c"]


def blocks():
    if "b" not in _c:
        c, m = clean_dial(), window_mask()
        out = []
        for y in range(60, 700, 30):
            for x in range(150, 640, 30):
                b = c[y:y + 64, x:x + 64]
                if m[y:y + 64, x:x + 64].mean() > 200 and b.std() > 0.035:
                    out.append((x, y))
        _c["b"] = out
    return _c["b"]


def residual(flat, reach):
    """Homography from the reference to where its print really is in this straightened dial, and how well it fits."""
    n, c = cv2.GaussianBlur(norm(gray(flat)), (0, 0), 1.2), cv2.GaussianBlur(clean_dial(), (0, 0), 1.2)
    a, b, w = [], [], []
    for x, y in blocks():
        y0, x0 = max(0, y - reach), max(0, x - reach)
        area = n[y0:y + 64 + reach, x0:x + 64 + reach]
        if area.shape[0] < 66 or area.shape[1] < 66:
            continue
        r = cv2.matchTemplate(area, c[y:y + 64, x:x + 64], cv2.TM_CCOEFF_NORMED)
        _, best, _, (bx, by) = cv2.minMaxLoc(r)
        if best > 0.45 and 0 < bx < r.shape[1] - 1 and 0 < by < r.shape[0] - 1:
            dx = 0.5 * (r[by, bx - 1] - r[by, bx + 1]) / (r[by, bx - 1] - 2 * r[by, bx] + r[by, bx + 1] - 1e-9)
            dy = 0.5 * (r[by - 1, bx] - r[by + 1, bx]) / (r[by - 1, bx] - 2 * r[by, bx] + r[by + 1, bx] - 1e-9)
            a.append((x + 32, y + 32)), b.append((x0 + bx + dx + 32, y0 + by + dy + 32)), w.append(best)
    if len(a) < 14:
        return None, len(a), 99.0
    H, inl = cv2.findHomography(np.float32(a), np.float32(b), cv2.USAC_MAGSAC, 2.0, maxIters=5000)
    if H is None:
        return None, 0, 99.0
    k = inl.ravel() > 0
    e = cv2.perspectiveTransform(np.float32([a]), H)[0][k] - np.float32(b)[k]
    return H, int(k.sum()), float(np.median(np.hypot(*e.T))) if k.any() else 99.0


def photo(name):
    raw = cv2.imdecode(np.fromfile(str(SRC / name), np.uint8), cv2.IMREAD_COLOR)
    s = 1600 / max(raw.shape[:2])
    return cv2.resize(raw, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)


def warp(img, H):
    return cv2.warpPerspective(img, np.linalg.inv(H), (800, 800), flags=cv2.INTER_LINEAR)


def unroll(flat):
    return cv2.remap(norm(gray(flat)), MX, MY, cv2.INTER_LINEAR)


def thin(p):
    """Only lines as thin as a needle: darker (or shinier) than what's 2.5 units to BOTH sides."""
    k = int(2.5 * PER)
    l, r = np.roll(p, k, 1), np.roll(p, -k, 1)
    l[:, :k], r[:, -k:] = p[:, :k], p[:, -k:]
    return np.clip(np.minimum(l, r) - p, 0, 1), np.clip(p - np.maximum(l, r), 0, 1)


def lines(x):
    n, cols = len(R), np.arange(len(VS))
    t = (R[-1] - R) / (R[-1] - R[0])
    best, lean = np.full(len(VS), -1.0), np.zeros(len(VS))
    for s in np.arange(-5, 5.01, 0.5):
        i = np.clip(np.round(cols[None] + (s * PER * t)[:, None]).astype(int), 0, len(VS) - 1)
        y = x[np.arange(n)[:, None], i]
        score = np.minimum(y, 0.35).mean(0) * (y > 0.05).mean(0)
        up = score > best
        best[up], lean[up] = score[up], s
    return best, lean


def read(pol, clean):
    pol = cv2.GaussianBlur(pol, (3, 5), 0)
    d, s = thin(pol)
    dc, sc = thin(clean)
    best = None
    for x in (np.clip(d - dc, 0, 1), 0.8 * np.clip(s - sc, 0, 1)):
        score, lean = lines(x)
        score = np.where((VS >= -3) & (VS <= 103), score, -1)
        i = int(score.argmax())
        second = max(score[np.abs(VS - VS[i]) > 4].max(), 1e-6)
        if best is None or score[i] > best[1]:
            w = np.abs(VS - VS[i]) <= 0.8
            k = np.clip(score[w] - 0.6 * score[i], 0, None)
            best = float((VS[w] * k).sum() / max(k.sum(), 1e-9)), float(score[i]), float(second), float(lean[i])
    return best


def one(r):
    img, H = photo(r["name"]), np.array(r["H"])
    n = e = None
    for reach in (16, 10, 6):
        d, n, e = residual(warp(img, H), reach)
        if d is None:
            break
        H = H @ d
        H /= H[2, 2]
    out = {"name": r["name"], "sift": r["inliers"], "blocks": n, "error": e, "H": H.tolist()}
    flat = warp(img, H)
    cv2.imwrite(str(FLAT2 / (r["name"] + ".jpg")), flat, [cv2.IMWRITE_JPEG_QUALITY, 92])
    if "polar" not in _c:
        _c["polar"] = cv2.GaussianBlur(cv2.remap(clean_dial(), MX, MY, cv2.INTER_LINEAR), (3, 5), 0)
    v, s, s2, lean = read(unroll(flat), _c["polar"])
    return {**out, "value": v, "score": s, "second": s2, "lean": lean}


def make_clean(rows, folder):
    best = sorted(rows, key=lambda r: -r.get("inliers", r.get("blocks", 0)))[:300]
    stack = np.stack([norm(gray(cv2.imread(str(folder / (r["name"] + ".jpg"))))).astype(np.float16) for r in best])
    c = np.empty((800, 800), np.float32)
    for y in range(0, 800, 50):
        c[y:y + 50] = np.percentile(stack[:, y:y + 50].astype(np.float32), 60, axis=0)
    np.save(HERE / "clean2d.npy", c)


if __name__ == "__main__":
    FLAT2.mkdir(exist_ok=True)
    rows = json.load(open(HERE / "align.json"))
    good = [r for r in rows if r["inliers"] >= 25 and r.get("shape", 9) < 1.35]
    make_clean(good, HERE / "flat")
    tries = [r for r in rows if r["inliers"] >= 9 and r.get("shape", 9) < 1.7 and 0.1 < r["scale"] < 4]
    with ProcessPoolExecutor(12) as ex:
        out = list(ex.map(one, tries, chunksize=6))
    json.dump(out, open(HERE / "reads2.json", "w"))
    al = [o for o in out if o["blocks"] >= 40 and o["error"] < 1.2]
    ratio = np.array([o["score"] / o["second"] for o in al])
    print("tried", len(tries), "finely aligned", len(al), "of 1390; blocks possible", len(blocks()))
    print("needle clear (ratio>1.5)", int((ratio > 1.5).sum()), " ratio pct", np.percentile(ratio, [1, 5, 10, 25, 50]).round(2))
    print("lean", np.percentile([o["lean"] for o in al], [5, 25, 50, 75, 95]))
    h = np.histogram([o["value"] for o in al], bins=range(-5, 111, 5))
    print("values", dict(zip(h[1][:-1].tolist(), h[0].tolist())))
