"""Train the needle reader: unrolled dial (value across, radius down) -> where the needle's tip is."""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from train_find import HERE, P, RO, at, block, damage, held_out

V0, V1, W, H = -12.0, 112.0, 496, 96                     # 4 columns per unit
VS = V0 + (np.arange(W) + 0.5) * (V1 - V0) / W
RS = np.linspace(0.24, 1.04, H) * RO
_v, _r = np.meshgrid(VS, RS)
MX, MY = (m.astype(np.float32) for m in at(_v, _r))


class Reader(nn.Module):
    def __init__(self, w=20):
        super().__init__()
        self.a = block(1, w)
        self.b, self.c, self.d = block(w, 2 * w), block(2 * w, 3 * w), block(3 * w, 4 * w)
        self.rows = nn.Sequential(nn.Conv2d(4 * w, 5 * w, (12, 1), bias=False), nn.BatchNorm2d(5 * w), nn.ReLU(True))
        self.e = nn.Sequential(nn.Conv1d(5 * w, 4 * w, 9, 1, 4), nn.ReLU(True), nn.Conv1d(4 * w, 4 * w, 9, 1, 8, dilation=2), nn.ReLU(True))
        self.f = nn.Sequential(nn.Conv1d(4 * w + w, 2 * w, 5, 1, 2), nn.ReLU(True), nn.Conv1d(2 * w, 1, 5, 1, 2))

    def forward(self, x):
        a = self.a(x)
        y = F.max_pool2d(a, 2)
        y = F.max_pool2d(self.b(y), (2, 2))
        y = F.max_pool2d(self.c(y), (2, 1))
        y = self.e(self.rows(self.d(y)).squeeze(2))
        y = F.interpolate(y, scale_factor=4.0, mode="linear", align_corners=False)
        return self.f(torch.cat([y, a.mean(2)], 1)).squeeze(1)          # a score per column


def value(score):
    p = score.softmax(-1)
    i = p.argmax(-1, keepdim=True)
    c = torch.arange(p.shape[-1])[None]
    q = p * ((c - i).abs() <= 6)
    m = q.sum(-1)
    v = torch.from_numpy(np.float32(VS))
    return (q * v).sum(-1) / m, m


HUB = np.array([605.0, 267.0])


def shape(v, w0, w1, shift=(0, 0)):
    """A needle as a soft mask: from the hub, getting thinner, to its tip at value v."""
    tip = np.array(at(v, RO * 0.965)) + shift
    hub = HUB + np.array(shift) * 0.6
    d = (tip - hub) / np.hypot(*(tip - hub)); n = np.array([-d[1], d[0]])
    q = np.array([hub + n * w0, tip + n * w1, tip - n * w1, hub - n * w0])
    m = np.zeros((800, 800), np.uint8)
    cv2.fillConvexPoly(m, np.int32(np.round(q * 16)), 255, cv2.LINE_AA, 4)
    return m.astype(np.float32) / 255


def move_needle(flat, v, to, clean, rng):
    """The same photo with its needle erased (print rebuilt under it) and another one drawn at `to`."""
    f, c = flat.astype(np.float32), np.maximum(clean, 0.25)
    m = cv2.dilate(shape(v, 17, 11), np.ones((5, 5)))
    for s in ((7, 3), (-7, 3), (0, 9)):                                  # its shadow too
        m = np.maximum(m, shape(v, 15, 9, s))
    cv2.circle(m, (605, 267), 33, 0, -1)
    keep = (m < 0.02).astype(np.float32)
    light = f / c
    for s in (9, 30):
        k = cv2.GaussianBlur(keep, (0, 0), s)
        fill = cv2.GaussianBlur(light * keep, (0, 0), s) / np.maximum(k, 1e-3)
        light = np.where((keep > 0) | (k < 0.02), light, fill)
        keep = np.where(k >= 0.02, 1, keep).astype(np.float32)
    m = cv2.GaussianBlur(m, (0, 0), 1.5)
    soft = cv2.GaussianBlur(f, (0, 0), 1.0) * 0 + light * c
    out = f * (1 - m) + soft * m
    a = rng.uniform(0, 2 * np.pi); far = rng.uniform(2, 13)
    sh = cv2.GaussianBlur(shape(to, rng.uniform(4, 8), rng.uniform(1.5, 3), (far * np.cos(a), far * np.sin(a))), (0, 0), rng.uniform(1.5, 6))
    out *= 1 - sh * rng.uniform(0, 0.45)
    w0, w1 = rng.uniform(4.5, 8), rng.uniform(1.0, 2.4)
    n = shape(to, w0, w1)
    paper = cv2.GaussianBlur(out, (0, 0), 25)
    tone = rng.uniform(0.12, 0.65) if rng.random() < 0.8 else rng.uniform(0.7, 1.25)      # dark, or shining
    if abs(tone - 0.95) < 0.12:
        tone = 0.6
    y = np.linspace(rng.uniform(0.75, 1.3), rng.uniform(0.75, 1.3), 800, dtype=np.float32)[:, None]
    out = out * (1 - n) + n * paper * tone * y
    if rng.random() < 0.4:                                               # a bright line along it
        g = shape(to, w0 * 0.3, w1 * 0.4, (rng.uniform(-2, 2), rng.uniform(-2, 2)))
        out = out * (1 - g * 0.6) + g * 0.6 * paper * rng.uniform(0.6, 1.2)
    hub = np.zeros((800, 800), np.float32); cv2.circle(hub, (605, 267), 31, 1, -1, cv2.LINE_AA)
    return np.clip(out * (1 - hub) + f * hub, 0, 255).astype(np.uint8)


def sample(flat, v, rng, clean, train=True):
    if train and rng.random() < 0.45:
        to = rng.uniform(0, 101) if rng.random() < 0.6 else rng.choice([rng.uniform(-1, 20), rng.uniform(85, 101)])
        if abs(to - v) > 11:
            flat, v = move_needle(flat, v, to, clean, rng), to
    A = np.eye(3)
    if train:                                                            # the finder's own small errors
        q = np.float32([[130, 50], [670, 50], [670, 740], [130, 740]])
        A = cv2.getPerspectiveTransform(q, q + rng.normal(0, rng.choice([1.5, 4]), q.shape).astype(np.float32))
        h = damage(cv2.resize(flat, (400, 400), interpolation=cv2.INTER_AREA), rng) if rng.random() < 0.6 else cv2.resize(damage(flat, rng, 0.6), (400, 400), interpolation=cv2.INTER_AREA)
        D = np.diag([0.5, 0.5, 1.0])
    else:
        h, D = cv2.resize(flat, (400, 400), interpolation=cv2.INTER_AREA), np.diag([0.5, 0.5, 1.0])
    m = cv2.perspectiveTransform(np.stack([MX.ravel(), MY.ravel()], 1)[None], D @ A)[0].reshape(H, W, 2).astype(np.float32)
    x = cv2.remap(h, m[..., 0], m[..., 1], 1, borderMode=cv2.BORDER_REPLICATE)
    if train:                                                            # burnt out where the needle is: nothing to learn
        i = int((v - V0) * W / (V1 - V0)); near = x[20:88, max(0, i - 14):i + 14].astype(np.float32)
        if (near.max(1) - near.min(1)).mean() < 12:
            return sample(flat, v, rng, clean, False)
    return x, v


def to_tensor(x):
    x = x.astype(np.float32)
    s = cv2.GaussianBlur(x, (0, 0), 12)
    d = np.sqrt(cv2.GaussianBlur((x - s) ** 2, (0, 0), 20)) + 4
    return ((x - s) / d)[None]


if __name__ == "__main__":
    epochs = int(sys.argv[1])
    torch.set_num_threads(9); torch.manual_seed(0)
    rows = [r for r in json.load(open(HERE / "reads2.json")) if r["blocks"] >= 40 and r["error"] < 1.2 and r["score"] / r["second"] > 1.75 and -1 <= r["value"] <= 101.5]
    clean = np.load(HERE / "clean2d.npy").astype(np.float32)
    data = [(r["name"], cv2.imread(str(HERE / "flat2" / (r["name"] + ".jpg")), 0), r["value"]) for r in rows]
    train, test = [d for d in data if not held_out(d[0])], [d for d in data if held_out(d[0])]
    print("train", len(train), "test", len(test), flush=True)
    if epochs == 0:
        rng = np.random.default_rng(1); T = []
        for i in range(8):
            d = train[rng.integers(len(train))]; to = [5, 95, 15, 50, 100, 30, 80, 0][i]
            T.append(cv2.resize(move_needle(d[1], d[2], to, clean, rng), (400, 400)))
        cv2.imwrite(str(HERE / "moved.jpg"), np.vstack([np.hstack(T[:4]), np.hstack(T[4:])]))
        t = [sample(d[1], d[2], rng, clean) for d in train[:400:40]]
        g = [cv2.cvtColor(x, cv2.COLOR_GRAY2BGR) for x, _ in t]
        for k, (_, v) in zip(g, t): cv2.line(k, (int((v - V0) * 4), 88), (int((v - V0) * 4), 95), (0, 0, 255), 1)
        cv2.imwrite(str(HERE / "unrolled.jpg"), cv2.resize(np.vstack(g), None, fx=2, fy=1.3)); sys.exit()
    net = Reader(); print("parameters", sum(p.numel() for p in net.parameters()), flush=True)
    BS = 16; steps = len(train) // BS; opt = torch.optim.AdamW(net.parameters(), 2e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, 3e-3, total_steps=steps * epochs, pct_start=0.15)
    pool, ahead, rng = ThreadPoolExecutor(6), ThreadPoolExecutor(1), np.random.default_rng(0)
    cols = torch.from_numpy(np.float32(VS))
    def batch(ids, part, tr):
        def make(a):
            x, v = sample(part[a[0]][1], part[a[0]][2], np.random.default_rng(a[1]), clean, tr); return to_tensor(x), v
        r = list(pool.map(make, [(i, int(rng.integers(1 << 31))) for i in ids]))
        return torch.from_numpy(np.stack([np.float32(x) for x, _ in r])), torch.tensor([float(v) for _, v in r])
    t0 = time.time()
    for ep in range(epochs):
        net.train(); order = rng.permutation(len(train)); total = 0
        jobs = [order[s * BS:(s + 1) * BS] for s in range(steps)]; nxt = ahead.submit(batch, jobs[0], train, True)
        for s in range(steps):
            x, v = nxt.result()
            if s + 1 < steps: nxt = ahead.submit(batch, jobs[s + 1], train, True)
            t = torch.exp(-((cols[None] - v[:, None]) ** 2) / (2 * 0.45 ** 2)); t = t / t.sum(-1, keepdim=True)
            loss = -(t * net(x).log_softmax(-1)).sum(-1).mean()
            opt.zero_grad(); loss.backward(); opt.step(); sched.step(); total += loss.item()
        if ep % 4 == 3 or ep == epochs - 1:
            net.eval(); msg = []
            for tr in (False, True):
                e = []
                with torch.no_grad():
                    for s in range(0, len(test), 16):
                        x, v = batch(range(s, min(s + 16, len(test))), test, tr); e.append((value(net(x))[0] - v).abs())
                e = torch.cat(e); msg.append(f"{'damaged' if tr else 'as is'}: median {e.median():.2f}, 95% {e.quantile(.95):.2f}, within 2: {(e < 2).float().mean() * 100:.0f}%")
            print(f"epoch {ep + 1} loss {total / steps:.3f}  " + " | ".join(msg) + f"  {time.time() - t0:.0f}s", flush=True)
            torch.save(net.state_dict(), HERE / "read.pt")
