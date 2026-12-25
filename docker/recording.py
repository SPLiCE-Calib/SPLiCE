"""Run the released two-stage optimisation on ONE recording, simulated or your own.

  recording.py simulate DIR [--config A|C|D] [--seed N]   write an example recording with known truth
  recording.py run DIR                                    run the released script on a copy of DIR (Octave)
  recording.py judge DIR                                  read DIR/RT.txt, written by MATLAB or Octave

docker/README.md describes the files in DIR. `simulate` and `run` also write
DIR/run_splice.m, the released script with the paths and the initial guess of DIR;
it can be started in MATLAB with DIR as the current folder and this repository on the path.
"""
import argparse
import json
import os
import shutil
import sys
import tempfile

import numpy as np

import pipeline
from simulate import K_CODE, simulate

POINTS = "data/output_image/1118-3/selected/3Dpoints/calculated_3Dpoints_for_video.txt"
SAVE = ("\nwritematrix([R_optimized, t_optimized; R_optimized2, t_optimized2], './RT.txt', "
        "'Delimiter', ' ');\n")


def read_k(d):
    path = os.path.join(d, "K.txt")
    return np.loadtxt(path) if os.path.exists(path) else K_CODE


def write_script(d):
    guess = np.loadtxt(os.path.join(d, "guess.txt"))
    if guess.shape != (3, 4):
        raise SystemExit("guess.txt must have 3 rows with 4 numbers: R_init and t_init")
    s = pipeline.patched_script(".", dict(R_init=guess[:, :3], t_init=guess[:, 3]), K=read_k(d), save=SAVE)
    with open(os.path.join(d, "run_splice.m"), "w", encoding="utf-8") as f:
        f.write(s)


def make(d, cfg, seed):
    if os.path.exists(os.path.join(d, "data")):
        raise SystemExit(f"{d} already has a recording")
    sim = simulate(d, cfg, seed)
    np.savetxt(os.path.join(d, "guess.txt"), np.c_[sim["R_init"], sim["t_init"]], fmt="%.17g")
    np.savetxt(os.path.join(d, "K.txt"), sim["K"], fmt="%.17g")
    truth = dict(config=cfg, seed=seed, R=sim["R"].tolist(), t=sim["t"].tolist(),
                 uv={f["name"][4:]: f["uv"].tolist() for f in sim["frames"]})
    with open(os.path.join(d, "truth.json"), "w", encoding="utf-8") as f:
        json.dump(truth, f, indent=1)
    write_script(d)
    print(f"simulated recording (configuration {cfg}, seed {seed}) written to {d}")


def judge(d):
    for f in ("RT.txt", POINTS):
        if not os.path.exists(os.path.join(d, f)):
            raise SystemExit(f"{d}/{f} not found: start run_splice.m in this folder first")
    RT = np.loadtxt(os.path.join(d, "RT.txt")).reshape(2, 3, 4)
    est = {"stage 1": RT[0], "stage 2": RT[1]}
    np.set_printoptions(precision=4, suppress=True)
    path = os.path.join(d, "truth.json")
    if not os.path.exists(path):
        for name, q in est.items():
            R, t = pipeline.normalise(q[:, :3], q[:, 3])
            print(f"{name}: R as a rotation, and t in mm with the scale removed\n{np.c_[R, t]}")
        print("The height of the sensor (its z axis) comes from guess.txt: see docker/README.md.")
        return
    with open(path, encoding="utf-8") as f:
        truth = json.load(f)
    pts, frames = [], []
    for r in np.atleast_2d(np.loadtxt(os.path.join(d, POINTS))):
        pts.append(np.c_[r[2:8].reshape(3, 2), np.zeros(3)])
        frames.append(dict(uv=np.array(truth["uv"][str(int(r[1]))])))
    sim = dict(R=np.array(truth["R"]), t=np.array(truth["t"]), K=read_k(d))
    g = np.loadtxt(os.path.join(d, "guess.txt"))
    for name, q in {"guess": g, **est}.items():
        j = pipeline.judge(sim, q[:, :3], q[:, 3], dict(points=pts, frames=frames))
        print(f"{name:8s} reprojection {j['px']:7.2f} px   rotation {j['rot']:6.2f} deg   "
              f"translation {np.linalg.norm(j['trans']):6.1f} mm (total errors, {len(pts)} pairs)")


def run(d):
    write_script(d)
    with tempfile.TemporaryDirectory() as tmp:   # the script overwrites its input: use a copy
        work = os.path.join(tmp, "recording")
        shutil.copytree(d, work)
        for f in ("RT.txt", POINTS):
            if os.path.exists(os.path.join(work, f)):
                os.remove(os.path.join(work, f))
        code, log = pipeline.octave(os.path.join(work, "run_splice.m"), cwd=work)
        if not os.path.exists(os.path.join(work, "RT.txt")):
            print("\n".join(log.strip().split("\n")[-8:]))
            raise SystemExit(f"the released script stopped (exit code {code})")
        print("\n".join(q for q in log.split("\n") if q.startswith("lsqnonlin")))
        judge(work)
        shutil.copy(os.path.join(work, "RT.txt"), d)
    print(f"R and t of both stages, as computed: {d}/RT.txt")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("action", choices=["simulate", "run", "judge"])
    p.add_argument("dir")
    p.add_argument("--config", default="A", choices=list("ACD"))
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()
    if not os.path.isdir(a.dir):
        sys.exit(f"{a.dir} is not a folder")
    if a.action == "simulate":
        make(a.dir, a.config, a.seed)
    elif a.action == "run":
        run(a.dir)
    else:
        judge(a.dir)
