"""Rendered camera images through the authors' own Python line scripts, then Part 1-7.

undistort.py, houghline_save_calibrationboard.py and lsdline_calibrationboard.py
run unchanged except for their absolute paths. The authors picked the six board
lines by hand; here the Hough line nearest to each true line is taken (<= 4 px).
"""
import glob
import os
import re
import runpy
import tempfile

import cv2
import numpy as np

import pipeline
import reference
from simulate import HEIGHTS, simulate

RAW_K = np.array([[182.07895128257198, 0, 163.39618960852425],
                  [0, 182.56655743194796, 158.9138960066947], [0, 0, 1]])
DIST = np.array([-0.08391311501063284, 0.009461830705281877, 0.0006716947226127646,
                 -0.00045922224938570465, 5.565869381517528e-05])
W, H = 324, 244


def render(sim, frame, rng, n=3):
    """Ray-cast the board (two rows of 300 mm fields, hole below the middle one)."""
    u, v = np.meshgrid((np.arange(W * n) + 0.5) / n - 0.5, (np.arange(H * n) + 0.5) / n - 0.5)
    xy = cv2.undistortPoints(np.stack([u, v], -1).reshape(-1, 1, 2), RAW_K, DIST).reshape(-1, 2)
    d = np.c_[xy, np.ones(len(xy))] @ sim["R"]
    o = -sim["R"].T @ sim["t"]
    img = np.full(len(d), 75.0)
    k = (-sim["height"] - o[2]) / np.where(np.abs(d[:, 2]) < 1e-9, 1e-9, d[:, 2])
    img[(k > 0) & (k * d[:, 0] < 1500)] = 110.0
    a = frame["ang"]
    nrm = np.array([np.cos(a), -np.sin(a), 0])
    lam = ((np.r_[sim["hinge"], 0] - o) @ nrm) / (d @ nrm)
    X = o + lam[:, None] * d
    s = (X[:, 0] - sim["hinge"][0]) * np.sin(a) + (X[:, 1] - sim["hinge"][1]) * np.cos(a)
    z = X[:, 2] + sim["height"]
    on = (lam > 0) & (s >= 0) & (s <= 750) & (z >= 0) & (z <= HEIGHTS[0])
    hole = (z < HEIGHTS[1]) & (s > 300) & (s < 600)
    mid = (s > 300) & (s < 600)
    white = np.where(z < HEIGHTS[1], True, mid)
    img[on & ~hole] = np.where(white, 160.0, 15.0)[on & ~hole]
    img = img.reshape(H * n, W * n)
    img = cv2.resize(cv2.GaussianBlur(img, (0, 0), 0.6 * n), (W, H), interpolation=cv2.INTER_AREA)
    return np.clip(img + rng.normal(0, 3, img.shape), 0, 255).astype(np.uint8)


def run_script(name, src, dst, work):
    s = open(os.path.join(pipeline.REPO, "dist_line_detection", name), encoding="utf-8").read()
    s = re.sub(r"(?m)^input_dir = '.*'", lambda _: f"input_dir = '{src}/'", s, count=1)
    s = re.sub(r"(?m)^output_dir = '.*'", lambda _: f"output_dir = '{dst}/'", s, count=1)
    path = os.path.join(work, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(s)
    runpy.run_path(path)


def pick_lines(cand, true):
    out = []
    for r in true:
        best = None
        for c in cand:
            if np.allclose(c[:2], c[2:]):
                continue
            l = reference.line(c)
            e = max(abs(l @ [r[0], r[1], 1]), abs(l @ [r[2], r[3], 1]))
            if best is None or e < best[0]:
                best = (e, c)
        if best is None or best[0] > 4:
            return None
        out.append(best[1])
    return np.array(out)


def one(cfg, seed, keep=None):
    newK, (x, y, w, h) = cv2.getOptimalNewCameraMatrix(RAW_K, DIST, (W, H), 1, (W, H))
    cropK = newK - np.array([[0, 0, x], [0, 0, y], [0, 0, 0]])
    with tempfile.TemporaryDirectory() as root:
        sim = simulate(root, cfg, seed, K=cropK, min_theta=5)
        p, rng = sim["paths"], np.random.default_rng(seed)
        raw, hough, lsd = (os.path.join(root, q) for q in ("raw", "hough", "lsd"))
        os.makedirs(raw)
        for f in sim["frames"]:
            cv2.imwrite(f"{raw}/{f['name']}.jpg", render(sim, f, rng))
        run_script("undistort.py", raw, p["und"], root)
        run_script("houghline_save_calibrationboard.py", p["und"], hough, root)
        run_script("lsdline_calibrationboard.py", p["und"], lsd, root)
        good = []
        for f in sim["frames"]:
            q = os.path.join(hough, f["name"] + ".txt")
            cand = np.atleast_2d(np.loadtxt(q)) if os.path.getsize(q) else np.zeros((0, 4))
            sel = pick_lines(cand, f["true_lines"])
            for d in (p["s3"], p["l2"]):
                os.remove(os.path.join(d, f["name"] + ".txt"))
                if sel is not None:
                    np.savetxt(os.path.join(d, f["name"] + ".txt"), sel, fmt="%.6f")
            if sel is not None:
                good.append(f)
        n_lsd = [sum(1 for _ in open(q, encoding="utf-8")) for q in glob.glob(lsd + "/*.txt")]
        if keep:
            for src in (raw, p["und"], hough):
                im = cv2.imread(f"{src}/{sim['frames'][8]['name']}.jpg")
                cv2.imwrite(os.path.join(keep, f"{cfg}{seed}_{os.path.basename(src)}.png"), im)
        print(f"{cfg} seed {seed}: ROI {x, y, w, h}, frames with all six lines {len(good)}/24, "
              f"LSD segments per image {min(n_lsd)}-{max(n_lsd)}", flush=True)
        if len(good) < 4:
            return
        sim["frames"] = good
        px = np.concatenate([[abs(reference.line(a) @ np.r_[b[:2], 1]), abs(reference.line(a) @ np.r_[b[2:], 1])]
                             for f in good
                             for a, b in zip(np.loadtxt(os.path.join(p["l2"], f["name"] + ".txt")), f["true_lines"])])
        print(f"   line error (RMS at the true end points): {np.sqrt(np.mean(px ** 2)):.2f} px")
        for label, K in (("K as released (before crop)", newK), ("K moved by the crop", cropK)):
            for f in glob.glob(p["fin"] + "/*") + glob.glob(p["p3"] + "/*for_video.txt"):
                os.remove(f)
            res, code, log = pipeline.run_released(root, sim, K=K)
            if res is None:
                print("  ", label, "stopped:", code, log.strip().split("\n")[-3:])
                continue
            pts, lines = res["points"], res["lines"]
            Rr, tr = reference.solve(sim, pts, lines, loss="cauchy", K=K, prior=True)
            Rm = reference.refine_mw(Rr, K, pts, lines)
            for s, R, t in (("released stage 1", res["R_optimized"], res["t_optimized"]),
                            ("released stage 2", res["R_optimized2"], res["t_optimized2"]),
                            ("own Eq.9 with prior", Rr, tr), ("own Eq.9 prior + Eq.13", Rm, tr)):
                j = pipeline.judge(sim, R, t, res, K)
                print(f"   {label:28s}{s:26s} px {j['px']:7.2f}  rot {j['rot']:6.2f} deg  "
                      f"t {np.linalg.norm(j['trans']):8.1f} mm", flush=True)


if __name__ == "__main__":
    for c in "AC":
        for sd in range(3):
            one(c, sd, os.environ.get("OUT_DIR"))
