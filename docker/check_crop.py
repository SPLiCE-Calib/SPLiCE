"""Effect of the principal point on exact simulated data (no noise at all).

undistort.py cuts the image to the region (11, 12, 300, 226), so image coordinates
move by (-11, -12) px. Here the exact lines are in the cropped image, and the
extrinsic is estimated with K as in the main script and with cx - 11, cy - 12.
"""
import tempfile

import numpy as np

import pipeline
import reference
from simulate import K_CODE, simulate

SHIFTED = K_CODE - np.array([[0, 0, 11], [0, 0, 12], [0, 0, 0]])
SEEDS = 5

if __name__ == "__main__":
    print(f"Exact simulated data, medians over {SEEDS} recordings: reprojection error [px], rotation error [deg]")
    print(f"{'cfg':4s}{'method':40s}{'K as released':>20s}{'cx-11, cy-12':>20s}")
    for cfg in "ACD":
        rows = {}
        for seed in range(SEEDS):
            for col, K in enumerate((K_CODE, SHIFTED)):
                with tempfile.TemporaryDirectory() as root:
                    sim = simulate(root, cfg, seed, tof=0, px=0, K=SHIFTED, min_theta=15, init_deg=0, init_mm=0)
                    true = dict(points=[f["points"] for f in sim["frames"]], frames=sim["frames"])
                    lines = [f["true_lines"] for f in sim["frames"]]
                    est = {}
                    R, t = reference.solve(sim, true["points"], lines, loss="cauchy", K=K, prior=True)
                    est["own Eq. (9), started at the truth"] = (R, t, true)
                    res, code, log = pipeline.run_released(root, sim, K=K)
                    if res is None:
                        raise SystemExit(f"stopped with code {code}: {log[-500:]}")
                    est["released stage 1, started at the truth"] = (res["R_optimized"], res["t_optimized"], res)
                    est["released stage 2, started at the truth"] = (res["R_optimized2"], res["t_optimized2"], res)
                for name, (R, t, data) in est.items():
                    j = pipeline.judge(sim, R, t, data, K)
                    rows.setdefault(name, ([], []))[col].append((j["px"], j["rot"]))
        for name, cols in rows.items():
            m = [np.median(c, axis=0) for c in cols]
            print(f"{cfg:4s}{name:40s}" + "".join(f"{a:11.2f}{b:9.2f}" for a, b in m), flush=True)
