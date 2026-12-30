#!/usr/bin/env python3
"""THE LISTENING AVATAR, HD and with real expressions (owner yes, 30 Dec 2026:
"improve the quality hd" + "other expressions of him to look real").

The old avatar was one 560x560 photo with a single serious stare, stretched and
grained. This plays a written performance on the same photo - same man, mouth
always closed, calm - with LivePortrait (MIT), then doubles the resolution with
Real-ESRGAN (BSD). No face is invented: expressions move HIS photo.

  python -P factory/avatar_human.py render MODELS PHOTO OUTDIR SHARD SHARDS
The end meets the beginning, so it loops with no jump."""
import math, os, sys
import cv2
import numpy as np
import onnxruntime as ort

HERE = os.path.dirname(os.path.abspath(__file__))
FPS, LEN = 25, 26.0
T5 = np.array([[.37691676, .46864664], [.62285697, .46912813], [.50123859, .61331904],
               [.39308822, .72541100], [.61150205, .72490465]], np.float32)
TPL = ((T5 - [.5, .56]) * .80 + [.5, .54]).astype(np.float32) * 512

# ------------------------------------------------------------ the performance
#        start, end, rise, fall, what
ACTS = [(4.9, 7.1, .35, .70, dict(brow=.50, smile=.12, dp=-1.2)),              # "oh, really?"
        (8.3, 11.9, .80, .80, dict(frown=.30, press=.28, look=-.30, dy=1.6, dp=1.4)),   # thinking about it
        (13.0, 17.2, .70, 1.10, dict(smile=.55, brow=.12, dr=1.3)),            # he likes it
        (18.0, 19.5, .25, .35, dict(look=.42, dy=-2.0, dp=.8)),                # a glance away
        (21.2, 24.2, .50, .90, dict(brow=.32, smile=.32, dr=-1.0))]            # agrees
NODS = [(3.0, 2.3), (3.62, 1.6), (12.3, 2.4), (20.6, 2.2), (21.2, 1.7)]        # time, degrees
BLINKS = [1.4, 4.75, 7.35, 10.4, 12.05, 15.5, 17.98, 19.5, 22.3, 22.62, 25.0]


def smooth(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * x * (x * (6 * x - 15) + 10)


def score(t):
    v = dict(smile=.06, brow=0., frown=0., press=0., look=0., dp=0., dy=0., dr=0., lid=0.)
    for a, b, up, down, what in ACTS:
        k = smooth((t - a) / up) * (1 - smooth((t - (b - down)) / down))
        for n, x in what.items():
            v[n] += k * x
    for c, deg in NODS:
        x = (t - c) / .55
        if 0 < x < 1:
            v["dp"] += deg * math.sin(math.pi * smooth(x)) ** 2
    for c in BLINKS:
        x = t - c
        if 0 <= x < .30:
            v["lid"] = max(v["lid"], 1.12 * (smooth(x / .09) if x < .09 else 1 if x < .12 else 1 - smooth((x - .12) / .18)))
    w = 2 * math.pi / LEN                    # small living drift; whole cycles, so the loop closes
    v["dy"] += .55 * math.sin(3 * w * t + .4) + .30 * math.sin(7 * w * t + 2.1) + .12 * math.sin(17 * w * t)
    v["dp"] += .40 * math.sin(4 * w * t + 1.2) + .22 * math.sin(9 * w * t + .3) + .10 * math.sin(19 * w * t + 1)
    v["dr"] += .45 * math.sin(2 * w * t + 2.7) + .20 * math.sin(5 * w * t)
    v["look"] += .05 * math.sin(6 * w * t + .8) + .04 * math.sin(11 * w * t + 1.9)
    v["by"] = .0030 * math.sin(7 * w * t)    # breathing
    return v


def expression(v):
    """1.0 = clear but natural. Points found by moving each one on this face."""
    e = np.zeros((1, 21, 3), np.float32)
    e[0, 14, 1] += .034 * v["smile"]
    e[0, 13, 1] += .006 * v["smile"]; e[0, 16, 1] += .006 * v["smile"]
    e[0, 2, 1] += .026 * v["brow"]
    e[0, 11, 1] += .009 * v["brow"]; e[0, 15, 1] += .009 * v["brow"]
    e[0, 1, 1] += .022 * v["frown"]; e[0, 19, 1] += .020 * v["press"]
    e[0, 11, 0] += .014 * v["look"]; e[0, 15, 0] += .018 * v["look"]
    return e


# ------------------------------------------------------------ the machinery
def rot(p, y, r):
    p, y, r = [np.deg2rad(float(np.ravel(v)[0])) for v in (p, y, r)]
    c, s = np.cos, np.sin
    X = np.array([[1, 0, 0], [0, c(p), -s(p)], [0, s(p), c(p)]])
    Y = np.array([[c(y), 0, s(y)], [0, 1, 0], [-s(y), 0, c(y)]])
    Z = np.array([[c(r), -s(r), 0], [s(r), c(r), 0], [0, 0, 1]])
    return (Z @ Y @ X).T


def marks(bgr):
    d = cv2.FaceDetectorYN.create(os.path.join(HERE, "assets", "yunet.onnx"), "", (bgr.shape[1], bgr.shape[0]), .6)
    _, f = d.detect(bgr)
    return max(f, key=lambda r: r[2] * r[3])[4:14].reshape(5, 2).astype(np.float32)


class Avatar:
    def __init__(s, models, photo):
        o = ort.SessionOptions(); o.log_severity_level = 3
        L = lambda n: ort.InferenceSession(os.path.join(models, n + ".onnx"), o)
        s.ge, s.st, s.er = L("live_portrait_generator"), L("live_portrait_stitcher"), L("live_portrait_eye_retargeter")
        s.up = L("real_esrgan_x2")
        s.img = cv2.imread(photo)
        s.M, _ = cv2.estimateAffinePartial2D(marks(s.img), TPL, method=cv2.LMEDS)
        c = cv2.warpAffine(s.img, s.M, (512, 512), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        x = cv2.resize(c, (256, 256), interpolation=cv2.INTER_AREA)[:, :, ::-1].astype(np.float32).transpose(2, 0, 1)[None] / 255
        s.fv = L("live_portrait_feature_extractor").run(None, {"input": x})[0]
        s.p, s.y, s.r, s.s, s.t, s.e, s.k = L("live_portrait_motion_extractor").run(None, {"input": x})
        s.src = s.points()
        q = marks(c); ey, mo = q[:2].mean(0), q[3:].mean(0); d = float(np.linalg.norm(mo - ey))
        m = np.zeros((512, 512), np.float32)          # only the head moves; room and suit stay still
        cv2.ellipse(m, (int(ey[0] * .55 + mo[0] * .45), int(ey[1] * .62 + mo[1] * .38)),
                    (int(d * 1.72), int(d * 2.30)), 0, 0, 360, 1, -1)
        s.m = cv2.GaussianBlur(m, (0, 0), 13)

    def points(s, v=None):
        v = v or dict(dp=0, dy=0, dr=0, by=0)
        e = s.e + (expression(v) if "smile" in v else 0)
        x = float(s.s.ravel()[0]) * (s.k[0] @ rot(s.p + v["dp"], s.y + v["dy"], s.r + v["dr"]) + e[0])
        x[:, :2] += s.t[0, :2]; x[:, 1] += v["by"]
        return x[None].astype(np.float32)

    def frame(s, t):
        v = score(t)
        d = s.st.run(None, {"source": s.points(v), "target": s.src})[0].reshape(1, 21, 3).astype(np.float32)
        if v["lid"] > 0:                              # LivePortrait's own eyelid network
            q = np.concatenate([s.src.reshape(-1), [.28, .28, .28 * (1 - v["lid"])]]).astype(np.float32)[None]
            q0 = np.concatenate([s.src.reshape(-1), [.28, .28, .28]]).astype(np.float32)[None]
            d = d - (s.er.run(None, {"input": q})[0] - s.er.run(None, {"input": q0})[0]).reshape(1, 21, 3).astype(np.float32)
        y = s.ge.run(None, {"feature_volume": s.fv, "source": s.src, "target": d})[0][0].transpose(1, 2, 0)
        y = (np.clip(y, 0, 1) * 255).astype(np.uint8)[:, :, ::-1].copy()
        h, w = s.img.shape[:2]
        Y = cv2.warpAffine(y, s.M, (w, h), flags=cv2.WARP_INVERSE_MAP | cv2.INTER_CUBIC)
        m = cv2.warpAffine(s.m, s.M, (w, h), flags=cv2.WARP_INVERSE_MAP)[..., None]
        f = np.clip(s.img * (1 - m) + Y * m, 0, 255).astype(np.uint8)
        x = f[:, :, ::-1].astype(np.float32).transpose(2, 0, 1)[None] / 255
        z = s.up.run(None, {s.up.get_inputs()[0].name: x})[0][0].transpose(1, 2, 0)
        return (np.clip(z, 0, 1) * 255).astype(np.uint8)[:, :, ::-1].copy()


if __name__ == "__main__":
    models, photo, out, k, n = sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5]), int(sys.argv[6])
    os.makedirs(out, exist_ok=True)
    tot = int(LEN * FPS); a = Avatar(models, photo)
    for i in range(tot * k // n, tot * (k + 1) // n):
        cv2.imwrite(os.path.join(out, f"{i:04d}.jpg"), a.frame(i / FPS), [cv2.IMWRITE_JPEG_QUALITY, 97])
        print(i, flush=True)
