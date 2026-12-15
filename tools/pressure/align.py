"""First alignment of every photo to the reference dial with SIFT. Saves straightened dials + a report."""
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import cv2
import numpy as np

HERE = Path(__file__).resolve().parents[3] / "Pressure training"      # outside the repo
SRC = Path(__file__).resolve().parents[3] / "Pressures Examples"
OUT = HERE / "flat"
P, RO = (600.0, 270.0), 420.0
T = None


def at(v, r):
    a = np.radians(150 + 1.2 * np.asarray(v, float))
    return P[0] + r * np.cos(a), P[1] - r * np.sin(a)


def window_mask(grow=0):
    """The white window of the reference, without the plate."""
    pts = [(P[0] + 70, P[1] - 60), (P[0] + 70, P[1] + RO * 1.1)]
    arc = [at(v, RO * 1.13) for v in np.linspace(106, -8, 60)]
    m = np.zeros((800, 800), np.uint8)
    cv2.fillPoly(m, [np.int32([(P[0] + 66, P[1] - 20)] + [(P[0] + 66, P[1] + RO * 1.08)] + arc)], 255)
    return m


def setup():
    global T
    img = cv2.imread(str(HERE / "canon.png"))
    sift = cv2.SIFT_create(4000, contrastThreshold=0.02)
    out = []
    for s in (1.0, 0.5, 0.3):                       # the dial at the sizes it has in the photos
        g = cv2.resize(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
        g = cv2.createCLAHE(2.0, (8, 8)).apply(g)
        k, d = sift.detectAndCompute(g, cv2.resize(window_mask(), g.shape[::-1], interpolation=cv2.INTER_NEAREST))
        out.append((np.float32([x.pt for x in k]) / s, d))
    T = np.concatenate([o[0] for o in out]), np.concatenate([o[1] for o in out])


def rootsift(d):
    return np.sqrt(d / (d.sum(1, keepdims=True) + 1e-7))


def one(name):
    if T is None:
        setup()
    raw = cv2.imdecode(np.fromfile(str(SRC / name), np.uint8), cv2.IMREAD_COLOR)      # turned by EXIF
    s = 1600 / max(raw.shape[:2])
    img = cv2.resize(raw, None, fx=s, fy=s, interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC)
    g = cv2.createCLAHE(3.0, (8, 8)).apply(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY))
    k, d = cv2.SIFT_create(6000, contrastThreshold=0.015).detectAndCompute(g, None)
    res = {"name": name, "inliers": 0}
    if d is None or len(k) < 8:
        return res
    pts = np.float32([x.pt for x in k])
    m = cv2.BFMatcher().knnMatch(rootsift(d), rootsift(T[1]), k=2)
    ok = [a for a, b in m if a.distance < 0.85 * b.distance or np.hypot(*(T[0][a.trainIdx] - T[0][b.trainIdx])) < 6]
    if len(ok) < 8:
        return res
    a = np.float32([T[0][x.trainIdx] for x in ok])
    b = np.float32([pts[x.queryIdx] for x in ok])
    H, inl = cv2.findHomography(a, b, cv2.USAC_MAGSAC, 5.0, maxIters=20000, confidence=0.999)
    if H is None:
        return res
    res["inliers"] = int(inl.sum())
    q = cv2.perspectiveTransform(np.float32([[(130, 270), (600, 270), (600, 720), (250, 40)]]), H)[0]
    w = [np.hypot(*(q[0] - q[1])) / 470, np.hypot(*(q[1] - q[2])) / 450, np.hypot(*(q[3] - q[1])) / 419]
    res["scale"], res["shape"] = float(np.mean(w)), float(max(w) / max(min(w), 1e-6))
    res["H"] = H.tolist()
    flat = cv2.warpPerspective(img, np.linalg.inv(H), (800, 800), flags=cv2.INTER_AREA if np.mean(w) > 1 else cv2.INTER_CUBIC)
    cv2.imwrite(str(OUT / (name + ".jpg")), flat, [cv2.IMWRITE_JPEG_QUALITY, 92])
    return res


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    names = sorted(p.name for p in SRC.iterdir() if p.suffix.lower() in (".jpg", ".jpeg"))
    with ProcessPoolExecutor(12) as ex:
        res = list(ex.map(one, names, chunksize=8))
    json.dump(res, open(HERE / "align.json", "w"))
    n = np.array([r["inliers"] for r in res])
    print("photos", len(n), "inliers percentiles", np.percentile(n, [0, 1, 5, 10, 25, 50, 75]).round())
    good = [r for r in res if r["inliers"] >= 25 and r.get("shape", 9) < 1.35]
    print("well aligned", len(good))
    weak = sorted((r for r in res if r not in good), key=lambda r: r["inliers"])
    print("weak", len(weak), [(r["name"][:26], r["inliers"], round(r.get("shape", 0), 2)) for r in weak[:25]])
