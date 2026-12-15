"""Train the dial finder. `python train_find.py find` = on the whole photo; `... fine` = on the roughly straightened dial."""
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = Path(__file__).resolve().parents[3] / "Pressure training"      # outside the repo
SRC = Path(__file__).resolve().parents[3] / "Pressures Examples"
P, RO = (600.0, 270.0), 420.0
SIDE = {"find": 320, "fine": 256}


def at(v, r):
    a = np.radians(150 + 1.2 * np.asarray(v, float))
    return P[0] + r * np.cos(a), P[1] - r * np.sin(a)


POINTS = np.float32([P] + [at(v, RO) for v in (0, 20, 40, 60, 80, 100)] + [(497, 340), (405, 375), (640, 715)])


def session(name):
    """Photos of the same inspection: they go together to training or to testing."""
    m = re.match(r"(PB\d\d|PC\d\d|IMG_\d{8}|\d{8}(?=_)|IMG_\d\d|10001\d{2}|\d+(?= \()|[0-9a-f]{6})", name)
    return m[1] if m else name[:5]


def held_out(name):
    import zlib
    return zlib.crc32(session(name).encode()) % 7 == 0


def block(i, o, s=1):
    return nn.Sequential(nn.Conv2d(i, o, 3, s, 1, bias=False), nn.BatchNorm2d(o), nn.ReLU(True),
                         nn.Conv2d(o, o, 3, 1, 1, bias=False), nn.BatchNorm2d(o), nn.ReLU(True))


class Finder(nn.Module):
    def __init__(self, ch=3, w=20, n=len(POINTS)):
        super().__init__()
        self.a = nn.Sequential(nn.Conv2d(ch, w, 5, 2, 2, bias=False), nn.BatchNorm2d(w), nn.ReLU(True))
        self.b, self.c = block(w, 2 * w, 2), block(2 * w, 4 * w, 2)
        self.d, self.e = block(4 * w, 6 * w, 2), block(6 * w, 8 * w, 2)
        self.f = nn.Sequential(nn.Conv2d(8 * w, 8 * w, 3, 1, 2, dilation=2, bias=False), nn.BatchNorm2d(8 * w), nn.ReLU(True))
        self.u1, self.u2, self.u3 = block(14 * w, 5 * w), block(9 * w, 4 * w), block(6 * w, 3 * w)
        self.out = nn.Conv2d(3 * w, n, 1)

    def forward(self, x):
        b = self.b(self.a(x))
        c = self.c(b)
        d = self.d(c)
        e = self.f(self.e(d))
        up = lambda t: F.interpolate(t, scale_factor=2.0, mode="bilinear", align_corners=False)      # noqa: E731
        y = self.u1(torch.cat([up(e), d], 1))
        y = self.u2(torch.cat([up(y), c], 1))
        return self.out(self.u3(torch.cat([up(y), b], 1)))            # heat maps at a quarter of the size


def damage(img, rng, hard=1.0):
    """What bad photos have: blur, low resolution, flash glare, dark, noise, JPEG."""
    x = img.astype(np.float32)
    h, w = x.shape[:2]
    if rng.random() < 0.5 * hard:                                      # flash / light spots that wash the print out
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        for _ in range(rng.integers(1, 3)):
            cx, cy, s = rng.uniform(0.1, 0.9) * w, rng.uniform(0.1, 0.9) * h, rng.uniform(0.04, 0.35) * w
            g = np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2 * rng.uniform(0.5, 2)) / (2 * s * s)) * rng.uniform(0.3, 1.5)
            x = x + (g[..., None] if x.ndim == 3 else g) * 200
    if rng.random() < 0.35 * hard:                                     # overexposed: white eats the thin lines
        x = 255 - (255 - x) * rng.uniform(0.25, 0.8)
    if rng.random() < 0.7:
        x = 255 * (np.clip(x, 0, 255) / 255) ** rng.uniform(0.55, 1.8) * rng.uniform(0.55, 1.15)
    if rng.random() < 0.3:                                             # a shadow's edge
        a, b = rng.uniform(0, np.pi), rng.uniform(0.2, 0.8)
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        m = ((xx / w * np.cos(a) + yy / h * np.sin(a)) > b).astype(np.float32)
        m = cv2.GaussianBlur(m, (0, 0), rng.uniform(1, 12)) * rng.uniform(0.2, 0.6)
        x = x * (1 - (m[..., None] if x.ndim == 3 else m))
    if rng.random() < 0.55 * hard:
        x = cv2.GaussianBlur(x, (0, 0), rng.uniform(0.4, 2.2))
    if rng.random() < 0.2 * hard:                                      # moved
        k, n = np.zeros((9, 9), np.float32), rng.uniform(0, np.pi)
        for t in np.linspace(-4, 4, 33):
            k[int(round(4 + t * np.sin(n))), int(round(4 + t * np.cos(n)))] = 1
        x = cv2.filter2D(x, -1, k / k.sum())
    if rng.random() < 0.4 * hard:
        f = rng.uniform(0.35, 0.8)
        x = cv2.resize(cv2.resize(x, None, fx=f, fy=f, interpolation=cv2.INTER_AREA), (w, h), interpolation=cv2.INTER_LINEAR)
    if rng.random() < 0.6:
        x = x + rng.normal(0, rng.uniform(1, 9), x.shape)
    x = np.clip(x, 0, 255).astype(np.uint8)
    if rng.random() < 0.3:
        x = cv2.imdecode(cv2.imencode(".jpg", x, [cv2.IMWRITE_JPEG_QUALITY, int(rng.uniform(25, 80))])[1], cv2.IMREAD_UNCHANGED)
    return x


def sample(kind, img, H, rng, train=True):
    """(picture, points in it, which are inside). H: reference -> img."""
    S = SIDE[kind]
    if kind == "find":
        h, w = img.shape[:2]
        s = S / max(h, w) * (rng.uniform(0.75, 1.5) if train else 1)
        a = rng.uniform(0, 2 * np.pi) if train else 0.0
        c = cv2.perspectiveTransform(np.float32([[(450, 380)]]), H)[0][0]
        mid = np.float32([w / 2, h / 2])
        if train:
            mid = mid + (c - mid) * rng.uniform(0, 1) if s * max(h, w) > S else mid
        R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]) * s
        t = np.array([S / 2, S / 2]) + (rng.uniform(-0.12, 0.12, 2) * S if train else 0) - R @ mid
        A = np.vstack([np.hstack([R, t[:, None]]), [0, 0, 1]])
        if train:                                                      # seen a bit from the side
            q = np.float32([[0, 0], [S, 0], [S, S], [0, S]])
            A = cv2.getPerspectiveTransform(q, q + rng.normal(0, 0.04 * S, q.shape).astype(np.float32)) @ A
    else:                                                              # img: the straightened dial, H: identity-like
        q = np.float32([[0, 0], [800, 0], [800, 800], [0, 800]])
        j = rng.normal(0, 28 if rng.random() < 0.5 else 9, q.shape).astype(np.float32) if train else np.zeros_like(q)
        A = np.diag([S / 800, S / 800, 1]) @ cv2.getPerspectiveTransform(q, q + j)
        if train:
            a, z = np.radians(rng.normal(0, 4)), rng.uniform(0.92, 1.08)
            R = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]]) * z
            c = np.array([S / 2, S / 2])
            A = np.vstack([np.hstack([R, (c - R @ c)[:, None]]), [0, 0, 1]]) @ A
    x = cv2.warpPerspective(img, A, (S, S), flags=cv2.INTER_AREA if kind == "find" else cv2.INTER_LINEAR)
    p = cv2.perspectiveTransform(POINTS[None], A @ H)[0]
    inside = ((p > 2) & (p < S - 2)).all(1)
    if train:
        x = damage(x, rng)
    return x, p, inside


def to_tensor(x):
    x = x.astype(np.float32) / 255
    x = (x - x.mean()) / (x.std() + 0.05)
    return x.transpose(2, 0, 1) if x.ndim == 3 else x[None]


def spots(heat):
    """Heat maps -> points (in input pixels) and how sure each is. Looks only around each map's peak."""
    n, k, h, w = heat.shape
    p = heat.flatten(2).softmax(-1)
    top, i = p.max(-1)
    py, px = (i // w).float(), (i % w).float()
    yy, xx = torch.meshgrid(torch.arange(h).float(), torch.arange(w).float(), indexing="ij")
    near = ((yy[None, None] - py[..., None, None]).abs() <= 3) & ((xx[None, None] - px[..., None, None]).abs() <= 3)
    q = p.view(n, k, h, w) * near
    m = q.sum((-1, -2))
    return torch.stack([((q * xx).sum((-1, -2)) / m + 0.5) * 4, ((q * yy).sum((-1, -2)) / m + 0.5) * 4], -1), m


def loss_fn(heat, pts, ok, sigma=1.3):
    n, k, h, w = heat.shape
    yy, xx = torch.meshgrid(torch.arange(h).float(), torch.arange(w).float(), indexing="ij")
    gx, gy = pts[..., 0] / 4 - 0.5, pts[..., 1] / 4 - 0.5
    t = torch.exp(-((xx - gx[..., None, None]) ** 2 + (yy - gy[..., None, None]) ** 2) / (2 * sigma ** 2)).flatten(2)
    t = t / t.sum(-1, keepdim=True).clamp_min(1e-6)
    ce = -(t * heat.flatten(2).log_softmax(-1)).sum(-1)
    return (ce * ok).sum() / ok.sum().clamp_min(1)


def load(kind):
    rows = [r for r in json.load(open(HERE / "reads2.json")) if r["blocks"] >= 40 and r["error"] < 1.2]
    data = []
    for r in rows:
        if kind == "fine":
            data.append((r["name"], cv2.imread(str(HERE / "flat2" / (r["name"] + ".jpg")), 0), np.eye(3)))
        else:
            raw = cv2.imdecode(np.fromfile(str(SRC / r["name"]), np.uint8), cv2.IMREAD_COLOR)
            s = 560 / max(raw.shape[:2])
            img = cv2.resize(raw, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
            data.append((r["name"], img, np.diag([560 / 1600, 560 / 1600, 1]) @ np.array(r["H"])))
    return [d for d in data if not held_out(d[0])], [d for d in data if held_out(d[0])]


if __name__ == "__main__":
    kind, epochs = sys.argv[1], int(sys.argv[2])
    torch.set_num_threads(9)
    torch.manual_seed(0)
    train, test = load(kind)
    print(kind, "train", len(train), "test", len(test), "test sessions", len({session(t[0]) for t in test}), flush=True)
    net = Finder(3 if kind == "find" else 1)
    print("parameters", sum(p.numel() for p in net.parameters()), flush=True)
    opt = torch.optim.AdamW(net.parameters(), 2e-3, weight_decay=1e-4)
    BS = 16
    steps = len(train) // BS
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 4e-3, total_steps=steps * epochs, pct_start=0.15)
    pool, rng = ThreadPoolExecutor(6), np.random.default_rng(0)

    def make(i, seed, part, tr):
        x, p, ok = sample(kind, part[i][1], part[i][2], np.random.default_rng(seed), tr)
        return to_tensor(x), p, ok

    def batch(ids, part, tr):
        r = list(pool.map(lambda a: make(a[0], a[1], part, tr), [(i, int(rng.integers(1 << 31))) for i in ids]))
        return [torch.from_numpy(np.stack([np.float32(x[k]) for x in r])) for k in range(3)]

    t0 = time.time()
    for ep in range(epochs):
        net.train()
        order, total = rng.permutation(len(train)), 0.0
        nxt = pool_next = None
        ahead = ThreadPoolExecutor(1)
        jobs = [order[s * BS:(s + 1) * BS] for s in range(steps)]
        nxt = ahead.submit(batch, jobs[0], train, True)
        for s in range(steps):
            x, p, ok = nxt.result()
            if s + 1 < steps:
                nxt = ahead.submit(batch, jobs[s + 1], train, True)
            loss = loss_fn(net(x), p, ok)
            opt.zero_grad()
            loss.backward()
            opt.step()
            sched.step()
            total += loss.item()
        if ep % 5 == 4 or ep == epochs - 1:
            net.eval()
            errs = {}
            for hard in (False, True):
                e = []
                with torch.no_grad():
                    for s in range(0, len(test), 16):
                        x, p, ok = batch(range(s, min(s + 16, len(test))), test, hard)
                        q, m = spots(net(x))
                        e.append((q - p).norm(dim=-1)[ok > 0])
                e = torch.cat(e)
                errs["damaged" if hard else "as is"] = (round(e.median().item(), 2), round(e.quantile(0.95).item(), 2))
            print(f"epoch {ep + 1} loss {total / steps:.3f} test error px (median, 95%) {errs} {time.time() - t0:.0f}s", flush=True)
            torch.save(net.state_dict(), HERE / f"{kind}.pt")
