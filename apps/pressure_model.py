"""Reads a fruit pressure gauge (Baxlo F0, 0 to 100) from a photo.

The numbers aren't read: the dial is always the same, so it's found, straightened, and the needle's place on it is
the value. That also works when the print is blurred or washed out by the flash.

  1. gauge_find.onnx   finds 10 fixed points of the dial in the whole photo (turned any way)
  2. gauge_fine.onnx   finds them again on the straightened dial, precisely
  3. gauge_read.onnx   finds the needle on the dial unrolled into a strip, value across and radius down

On the straightened dial (800 x 800) the hub is at P and value v is at angle 1.2 * v degrees, on a circle of radius R.
The models were trained on the team's own photos; see models/README.md.
"""
import threading

import cv2
import numpy as np

from .fruit_model import _folder

FILES = ("gauge_find.onnx", "gauge_fine.onnx", "gauge_read.onnx")
P, R = (600.0, 270.0), 420.0
FIND, FINE = 320, 256                                   # the models' picture sizes
V0, V1, WIDTH, ROWS = -12.0, 112.0, 496, 96             # the strip: 4 columns per unit
LONGEST = 1600                                          # photos are read at most this big
SURE, GAUGE = 0.8, 0.6                                  # how sure the first look is: sure / less than this is no gauge

_lock, _models = threading.Lock(), None


def at(v, r):
    """Where value v is on the straightened dial, at distance r from the hub."""
    a = np.radians(150 + 1.2 * np.asarray(v, float))
    return P[0] + r * np.cos(a), P[1] - r * np.sin(a)


POINTS = np.float32([P] + [at(v, R) for v in (0, 20, 40, 60, 80, 100)] + [(497, 340), (405, 375), (640, 715)])
VALUES = V0 + (np.arange(WIDTH) + 0.5) * (V1 - V0) / WIDTH
_STRIP = np.stack([m.ravel() for m in at(*np.meshgrid(VALUES, np.linspace(0.24, 1.04, ROWS) * R))], 1).astype(np.float32)


def available():
    return all((_folder() / f).exists() for f in FILES)


def _load():
    global _models
    with _lock:
        if _models is None:
            import onnxruntime as ort
            options = ort.SessionOptions()
            options.intra_op_num_threads = 4
            _models = [ort.InferenceSession(str(_folder() / f), options, providers=["CPUExecutionProvider"]) for f in FILES]
    return _models


def _move(H, pts):
    return cv2.perspectiveTransform(np.float32(pts).reshape(1, -1, 2), H)[0]


def _spots(heat):
    """Heat maps -> the points (in the model's picture) and how sure each one is (0 to 1)."""
    n, h, w = heat.shape
    p = heat.reshape(n, -1).astype(np.float64)
    p = np.exp(p - p.max(1, keepdims=True))
    p = (p / p.sum(1, keepdims=True)).reshape(n, h, w)
    out, sure = np.zeros((n, 2), np.float32), np.zeros(n)
    yy, xx = np.mgrid[0:h, 0:w]
    for k in range(n):
        y, x = np.unravel_index(p[k].argmax(), (h, w))
        q = p[k] * ((abs(yy - y) <= 3) & (abs(xx - x) <= 3))
        sure[k] = q.sum()
        out[k] = ((q * xx).sum() / sure[k] + 0.5) * 4, ((q * yy).sum() / sure[k] + 0.5) * 4
    return out, sure


def _fit(points, sure, allowed):
    """The homography straightened dial -> picture from the found points, and their usual miss (in pixels)."""
    ok = sure > 0.25
    if ok.sum() < 5:
        ok = sure >= np.sort(sure)[-5]
    H, _ = cv2.findHomography(POINTS[ok], points[ok], cv2.RANSAC if ok.sum() > 5 else 0, allowed)
    if H is None:
        return None, 99.0
    miss = np.hypot(*(_move(H, POINTS[ok]) - points[ok]).T)
    return H, float(np.median(miss))


def _plain(x):
    x = x.astype(np.float32) / 255
    x = (x - x.mean()) / (x.std() + 0.05)
    return (x.transpose(2, 0, 1) if x.ndim == 3 else x[None])[None]


def _find(model, bgr):
    """The dial in the photo: homography straightened dial -> photo, and how good it is (points' certainty, miss)."""
    h, w = bgr.shape[:2]
    s = FIND / max(h, w)
    small = cv2.resize(bgr, (max(1, round(w * s)), max(1, round(h * s))), interpolation=cv2.INTER_AREA)
    top, left = (FIND - small.shape[0]) // 2, (FIND - small.shape[1]) // 2
    x = np.zeros((FIND, FIND, 3), np.uint8)
    x[top:top + small.shape[0], left:left + small.shape[1]] = small
    points, sure = _spots(model.run(None, {"x": _plain(x)})[0][0])
    H, miss = _fit((points - (left, top)) / s, sure, 4 / s)
    return H, float(np.mean(sure)), miss * s


def _search(model, bgr):
    """_find, and when that's unsure (a small or dark gauge) again in enlarged parts of the photo."""
    best = _find(model, bgr)
    if best[0] is not None and best[1] >= SURE:
        return best
    h, w = bgr.shape[:2]
    for part in (0.6, 0.4):
        ph, pw = int(h * part), int(w * part)
        for y in np.linspace(0, h - ph, 3 if part == 0.6 else 4).astype(int):
            for x in np.linspace(0, w - pw, 3 if part == 0.6 else 4).astype(int):
                H, seen, miss = _find(model, bgr[y:y + ph, x:x + pw])
                if H is not None and (best[0] is None or seen > best[1]):
                    best = (np.array([[1, 0, x], [0, 1, y], [0, 0, 1.0]]) @ H, seen, miss)
        if best[0] is not None and best[1] >= SURE:
            break
    return best


def _fine(model, gray, H):
    """The same, found again on the straightened dial."""
    to = np.diag([FINE / 800, FINE / 800, 1.0]) @ np.linalg.inv(H)
    x = cv2.warpPerspective(gray, to, (FINE, FINE), flags=cv2.INTER_LINEAR)
    points, sure = _spots(model.run(None, {"x": _plain(x)})[0][0])
    F, miss = _fit(points, sure, 2.5)
    if F is None:
        return None, 0.0, 99.0
    H = np.linalg.inv(to) @ F
    return H / H[2, 2], float(np.mean(sure)), miss


def _needle(model, gray, H):
    """(value, how sure): the needle on the unrolled dial."""
    m = _move(H, _STRIP).reshape(ROWS, WIDTH, 2)
    x = cv2.remap(gray, m[..., 0], m[..., 1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
    s = cv2.GaussianBlur(x, (0, 0), 12)
    x = (x - s) / (np.sqrt(cv2.GaussianBlur((x - s) ** 2, (0, 0), 20)) + 4)
    p = model.run(None, {"x": x[None, None]})[0][0].astype(np.float64)
    p = np.exp(p - p.max())
    p /= p.sum()
    q = p * (abs(np.arange(WIDTH) - p.argmax()) <= 6)
    return float((q * VALUES).sum() / q.sum()), float(q.sum())


def read(rgb):
    """The pressure in a photo: {value, sure (0 to 1), dial (homography straightened dial -> photo)}, or None when
    there's no dial to read."""
    find, fine, reader = _load()
    h, w = rgb.shape[:2]
    scale = min(1.0, LONGEST / max(h, w))
    if scale < 1:
        rgb = cv2.resize(rgb, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    bgr = rgb[..., ::-1].copy()
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    H, seen, _ = _search(find, bgr)
    if H is None or seen < GAUGE:
        return None
    for _ in range(2):
        better, close, gap = _fine(fine, gray, H)
        if better is None:
            return None
        H = better
    if close < 0.86 or gap > 2.0:                               # what was found doesn't look like the dial up close
        return None
    # the dial shrunk to the strip's detail first, so thin lines don't flicker
    side = float(np.hypot(*np.diff(_move(H, [(130, 270), (600, 270)]), axis=0)[0]))
    f = min(1.0, 235 / max(side, 1))
    if f < 1:
        gray = cv2.resize(gray, None, fx=f, fy=f, interpolation=cv2.INTER_AREA)
    reads = []
    for dx, dy in ((0, 0), (3, 0), (-3, 0), (0, 3), (0, -3)):      # read it 5 times, a hair apart: they should agree
        shift = np.array([[1, 0, dx], [0, 1, dy], [0, 0, 1.0]])
        reads.append(_needle(reader, gray, np.diag([f, f, 1.0]) @ H @ shift))
    v = np.array([r[0] for r in reads])
    value, spread = float(np.median(v)), float(v.max() - v.min())
    if np.mean([r[1] for r in reads]) < 0.3:                    # no needle anywhere
        return None
    out = {"value": min(100.0, max(0.0, value)), "needle": float(np.mean([r[1] for r in reads])), "spread": spread,
           "seen": seen, "close": close, "miss": gap, "dial": np.diag([1 / scale, 1 / scale, 1.0]) @ H}
    out["doubt"] = doubt(out)
    return out


def doubt(r):
    """Why a reading needs the person's eyes, or "" when it's clear."""
    if r["seen"] < SURE or r["close"] < 0.9 or r["miss"] > 1.2:
        return "The dial is hard to make out: check the value."
    if r["needle"] < 0.95 or r["spread"] > 1.5:
        return "The needle is hard to see: the value is an estimate."
    return ""
