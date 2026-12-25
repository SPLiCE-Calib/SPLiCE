"""Simulated SPLiCE recordings (rotating board, single-point ToF, camera).

A stand-in: the authors' recordings are not public. Files and columns are those
that main_SPLiCE_extrinsic.m reads; docker/README.md describes them.

LiDAR frame: x forward (beam), y left, z up, in mm. Camera: x right, y down, z
forward. The board turns about a vertical hinge on its right side (paper, Fig. 3).
"""
import os

import cv2
import numpy as np
from scipy.spatial.transform import Rotation as Rot

# After undistort.py the authors use this matrix (undistort.py, "NewCameraMatrix").
K_CODE = np.array([[157.7666572378147, 0, 163.23651892984847],
                   [0, 160.97657447313924, 161.98825486428757], [0, 0, 1.0]])
L = 300.0                      # width of the grid and of the hole
HEIGHTS = (520.0, 250.0, 0.0)  # horizontal lines: board top, top of hole, bottom
T0 = 1731929800000             # time stamp in ms, 13 digits as in the authors' names
# Initial guess in the first upload of the main script (commit 4a9efb8, lines 297-301).
FIRST_GUESS = (np.array([[0.25, -1, 0], [0.2, 0.08, -1], [0.97, 0, 0]]), np.array([10.0, 0, 0]))
R_NOMINAL = np.array([[0, -1.0, 0], [0, 0, -1.0], [1.0, 0, 0]])

# euler: extra camera rotation (deg, camera x y z); cam: camera centre in LiDAR frame (mm)
CONFIGS = {
    "A": dict(height=170.0, euler=(3, -4, 2), cam=(15.0, -5.0, 25.0)),
    "C": dict(height=170.0, euler=(4, 10, -3), cam=(-40.0, 120.0, 30.0)),
    "D": dict(height=170.0, euler=(4, 6, 90), cam=(-60.0, 110.0, 40.0)),
}


def extrinsic(cfg, rng):
    """True R, t (LiDAR to camera), varied a little per seed."""
    c = CONFIGS[cfg]
    e = np.array(c["euler"], float) + rng.uniform(-2, 2, 3)
    cam = np.array(c["cam"]) + rng.uniform(-10, 10, 3)
    extra = Rot.from_euler("z", e[2], degrees=True) * Rot.from_euler("yx", e[[1, 0]], degrees=True)
    R = extra.as_matrix() @ R_NOMINAL
    return R, -R @ cam


def project(K, R, t, pts):
    q = (np.atleast_2d(pts) @ R.T + t) @ K.T
    return q[:, :2] / q[:, 2:]


def board_points(hinge, ang, s, z):
    return np.array([hinge[0] + s * np.sin(ang), hinge[1] + s * np.cos(ang), z])


def simulate(root, cfg="A", seed=0, tof=3.0, px=1.0, pairs=24, alpha=0.0, K=K_CODE,
             include_start=False, spikes=2, order="hinge", min_theta=5.0,
             init_deg=8.0, init_mm=20.0, guess="measured", links=False):
    """Write one recording below root; return the truth as a dict.

    order: "hinge" = vertical lines hinge, middle, far (the order of the 3D points);
           "arrange" = left to right in the image, as dist_line_detection/arrange.m sorts.
    guess: "measured" = truth disturbed by init_deg and init_mm; "first" = FIRST_GUESS.
    links: join the two dates and file names of the unmodified script with links.
    """
    rng = np.random.default_rng([seed, "ACD".index(cfg)])
    R, t = extrinsic(cfg, rng)
    height = CONFIGS[cfg]["height"]
    d0, dy = rng.uniform(480, 560), rng.uniform(170, 210)
    a = np.radians(alpha)
    hinge = np.array([d0 - dy * np.sin(a), -dy * np.cos(a)])

    # 20 s still, then three times to 95 deg and back at 10 Hz
    half = 0.5 * (1 - np.cos(np.linspace(0, np.pi, 110)))
    theta = np.concatenate([np.zeros(200)] + 3 * [np.r_[half, half[::-1]] * np.radians(95)])
    ang = theta + a
    s = np.full(ang.size, np.inf)
    ok = np.cos(ang) > 1e-3
    s[ok] = -hinge[1] / np.cos(ang[ok])          # where the beam meets the board plane
    hit = (s < L) | ((s > 2 * L) & (s < 750))
    dist = np.full(ang.size, 1500.0)             # wall behind the board
    dist[hit] = hinge[0] + s[hit] * np.sin(ang[hit])
    dist = np.round(dist + rng.normal(0, tof, dist.size)) if tof else dist
    stamp = T0 + 100 * np.arange(ang.size)
    trigger = np.zeros(ang.size, int)

    end = np.arccos(-hinge[1] / L)
    usable = np.flatnonzero((ang < end - np.radians(1)) & (theta > np.radians(min_theta)))
    pick = np.sort(rng.choice(usable, pairs, replace=False))
    if include_start:
        pick = np.r_[0, pick]
    trigger[pick] = 1

    rows = np.c_[dist, np.zeros((ang.size, 2)), stamp, trigger]
    for i in rng.choice(np.setdiff1d(np.arange(20, ang.size), pick), spikes, replace=False):
        rows[i, 0] = 32766                       # sensor error value that Part 1 removes

    p = {k: os.path.join(root, "data", *v) for k, v in {
        "in": ("input_calibrationboard", "1118-3"),
        "und": ("output_image", "1118-3", "undistorted"),
        "p3": ("output_image", "1118-3", "selected", "3Dpoints"),
        "l2": ("output_image", "1118-3", "selected", "2Dlines"),
        "o1": ("output_image", "1118-3", "selected", "reprojection", "opti_1"),
        "o2": ("output_image", "1118-3", "selected", "reprojection", "opti_2"),
        "fin": ("output_image", "1118-3", "selected", "finaldata")}.items()}
    p["s3"] = os.path.join(root, "ForDrawing", "s3-line")
    p["fig"] = os.path.join(root, "figure", "1107_inital")
    for q in p.values():
        os.makedirs(q, exist_ok=True)
    if links:   # Parts 1-5 use date 1118-3, Parts 6-8 use 0822-6 and other names
        os.symlink("1118-3", os.path.join(root, "data", "output_image", "0822-6"))
        os.symlink("finaldata", os.path.join(os.path.dirname(p["fin"]), "finalselected"))
        os.symlink("calculated_3Dpoints_for_video.txt", os.path.join(p["p3"], "calculated_3Dpoints.txt"))

    np.savetxt(os.path.join(p["in"], "multiranger_data_with.txt"), rows, fmt="%.15g", delimiter=",")
    frames = []
    for i in pick:
        seg = [(board_points(hinge, ang[i], k * L, -height),
                board_points(hinge, ang[i], k * L, HEIGHTS[0] - height)) for k in range(3)]
        if order == "arrange":
            seg = seg[::-1]
        seg += [(board_points(hinge, ang[i], 0, h - height),
                 board_points(hinge, ang[i], 2 * L, h - height)) for h in HEIGHTS]
        true = np.array([project(K, R, t, np.array(q)).ravel() for q in seg])
        lines = true + rng.normal(0, px, true.shape) if px else true
        name = f"img_{stamp[i]}"
        for d in (p["s3"], p["l2"]):
            np.savetxt(os.path.join(d, name + ".txt"), lines, fmt="%.6f")
        cv2.imwrite(os.path.join(p["und"], name + ".jpg"), np.full((226, 300), 90, np.uint8))
        pts = np.array([board_points(hinge, ang[i], k * L, 0.0) for k in range(3)])
        frames.append(dict(name=name, theta=np.degrees(theta[i]), ang=ang[i], points=pts,
                           uv=project(K, R, t, pts), lines=lines, true_lines=true))
    # "manually measured" initial guess
    ax, dr = rng.normal(size=3), rng.normal(size=3)
    Ri = Rot.from_rotvec(np.radians(init_deg) * ax / np.linalg.norm(ax)).as_matrix() @ R
    ti = t + init_mm * dr / np.linalg.norm(dr)
    if guess == "first":
        Ri, ti = FIRST_GUESS
    return dict(R=R, t=t, K=K, frames=frames, R_init=Ri, t_init=ti, paths=p, d0=d0, dy=dy,
                hinge=hinge, end=np.degrees(end), height=height)
