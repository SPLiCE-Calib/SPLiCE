"""Demo: does the released two-stage optimisation of SPLiCE recover a known extrinsic?

SIMULATED data (the recordings of the paper are not public). Default: 5 seeds for
each of the configurations A, C and D; SEEDS=20 gives the 60 recordings of the log.
--full adds the sensitivity runs. Results go to OUT_DIR (default: a new temporary directory).

The limits C1 and C2 were fixed before the first run. The exit code only tells if the
working parts work (W1-W3); STRICT=1 also asks for C1 and C2.
"""
import argparse
import csv
import os
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

import numpy as np

import pipeline
import reference
from simulate import simulate

# Largest "SPLiCE w/o MW" values in Tables II and III of the paper
MAX_PX, MAX_DEG, MAX_MM = 4.53, 2.7163, 18.7

SETS = {  # name: (configurations, seeds, options of simulate(), solver)
    "nominal": ("ACD", 20, {}, "lm"),
    "first-guess": ("A", 10, dict(guess="first"), "lm"),   # R_init, t_init of commit 4a9efb8
    "noise-free": ("AC", 10, dict(tof=0, px=0), "lm"),
    "high-noise": ("AC", 10, dict(tof=10, px=2), "lm"),
    "6-pairs": ("AC", 10, dict(pairs=6), "lm"),
    "alpha-5deg": ("AC", 10, dict(alpha=5), "lm"),
    "opened-20deg": ("AC", 10, dict(min_theta=20), "lm"),
    "start-at-truth": ("AC", 10, dict(init_deg=0, init_mm=0), "lm"),
    "order-arrange.m": ("AC", 10, dict(order="arrange"), "lm"),
    "with-closed-frame": ("AC", 10, dict(include_start=True, tof=0), "lm"),
    "metres": ("AC", 10, {}, "metres"),   # same code, lengths in m instead of mm
    "octave-solver": ("AC", 10, {}, "octave"),
}
STAGES = ["initial", "released stage 1", "released stage 2", "own point-line", "own Eq.9",
          "own Eq.9 robust", "own Eq.9 robust + Eq.13", "own Eq.9 with prior", "own Eq.9 prior + Eq.13"]


def job(a):
    name, cfg, seed, opt, solver = a
    with tempfile.TemporaryDirectory() as root:
        sim = simulate(root, cfg, seed, **opt)
        res, code, log = pipeline.run_released(root, sim, solver=solver, metres=solver == "metres")
        if res is None:
            err = [q for q in log.split("\n") if q.startswith("error:")]
            return [dict(set=name, cfg=cfg, seed=seed, stage="released stage 1", error=(err or [str(code)])[0])]
        pts, lines = res["points"], res["lines"]
        est = {"initial": (sim["R_init"], sim["t_init"]),
               "released stage 1": (res["R_optimized"], res["t_optimized"]),
               "released stage 2": (res["R_optimized2"], res["t_optimized2"])}
        if np.all(np.isfinite(pts)) and solver == "lm":
            est["own point-line"] = reference.solve(sim, pts, lines, vp=False)
            est["own Eq.9"] = reference.solve(sim, pts, lines)
            R, t = est["own Eq.9 robust"] = reference.solve(sim, pts, lines, loss="cauchy")
            est["own Eq.9 robust + Eq.13"] = (reference.refine_mw(R, sim["K"], pts, lines), t)
            R, t = est["own Eq.9 with prior"] = reference.solve(sim, pts, lines, loss="cauchy", prior=True)
            est["own Eq.9 prior + Eq.13"] = (reference.refine_mw(R, sim["K"], pts, lines), t)
        true = np.array([f["points"] for f in res["frames"]])
        dev = float(np.sqrt(np.mean(np.sum((np.array(pts) - true) ** 2, axis=2))))
        side = np.linalg.norm(np.diff(np.array(pts), axis=1), axis=2)     # board: 300 mm between points
        shape = len(pts) >= 4 and bool(np.all(np.abs(side - 300) < 0.1))
        finite = all(np.all(np.isfinite(res[k])) for k in ("R_optimized", "t_optimized", "R_optimized2", "t_optimized2"))
        lower = len(res["costs"]) == 2 and all(b < a for a, b in res["costs"])
        out = []
        up = sim["R"][:, 2]            # LiDAR z axis in the camera frame
        for s, (R, t) in est.items():
            j = pipeline.judge(sim, R, t, res)
            tn = pipeline.normalise(R, t)[1]
            moved = float(np.linalg.norm(np.ravel(t) - sim["t_init"]))
            out.append(dict(set=name, cfg=cfg, seed=seed, stage=s, px=j["px"], rot=j["rot"],
                            ax=j["axis"][0], ay=j["axis"][1], az=j["axis"][2],
                            tx=j["trans"][0], ty=j["trans"][1], tz=j["trans"][2],
                            vertical=float(abs(up @ (tn - sim["t"]))), t_moved=moved, r1_len=j["raw_len"],
                            frames=len(pts), points_mm=dev, shape=shape, finite=finite, lower=lower, error=""))
        return out


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--full", action="store_true")
    p.add_argument("--sets", nargs="*")
    p.add_argument("--jobs", type=int, default=2)
    a = p.parse_args()
    seeds = int(os.environ.get("SEEDS", "20" if a.full else "5"))
    out_dir = os.environ.get("OUT_DIR") or tempfile.mkdtemp(prefix="splice_")
    names = a.sets or (list(SETS) if a.full else ["nominal"])
    jobs = [(n, c, s, SETS[n][2], SETS[n][3]) for n in names for c in SETS[n][0]
            for s in range(min(seeds, SETS[n][1]))]
    with ProcessPoolExecutor(a.jobs) as ex:
        rows = [r for part in ex.map(job, jobs) for r in part]
    keys = ["set", "cfg", "seed", "stage", "px", "rot", "ax", "ay", "az", "tx", "ty", "tz",
            "vertical", "t_moved", "r1_len", "frames", "points_mm", "shape", "finite", "lower", "error"]
    with open(os.path.join(out_dir, "runs.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, keys)
        w.writeheader()
        w.writerows(rows)

    print("SIMULATED data. Medians over seeds; px = RMS reprojection error of the three points,")
    print("deg/mm = largest per-axis median, moved = change of t from the initial guess [mm]")
    print(f"{'set':18s}{'cfg':4s}{'stage':26s}{'n':>3s}{'px':>10s}{'deg':>8s}{'mm':>10s}{'moved':>13s}{'|r1|':>7s}")
    crit = []
    for n in names:
        for c in SETS[n][0]:
            for s in STAGES:
                q = [r for r in rows if (r["set"], r["cfg"], r["stage"]) == (n, c, s)]
                bad = [r["error"] for r in q if r["error"]]
                q = [r for r in q if not r["error"]]
                if bad:
                    print(f"{n:18s}{c:4s}{s:26s}{len(bad):3d} runs stopped: {bad[0]}")
                if not q:
                    continue
                m = {k: float(np.median([r[k] for r in q])) for k in keys[4:15]}
                deg, mm = max(m["ax"], m["ay"], m["az"]), max(m["tx"], m["ty"], m["tz"])
                print(f"{n:18s}{c:4s}{s:26s}{len(q):3d}{m['px']:10.2f}{deg:8.2f}{mm:10.1f}"
                      f"{m['t_moved']:13.4f}{m['r1_len']:7.3f}")
                if n == "nominal" and s == "released stage 2":
                    crit.append((c, not bad and m["px"] <= MAX_PX, m["px"],
                                 not bad and deg <= MAX_DEG and mm <= MAX_MM, deg, mm))
    word = {True: "met", False: "NOT met"}
    print("\nWorking parts (they decide the exit code), all runs of all sets:")
    first = [r for r in rows if r["stage"] in ("initial", "released stage 1") and (r["error"] or r["stage"] == "initial")]
    done = [r for r in first if not r["error"]]
    dev = [r["points_mm"] for r in done] or [float("nan")]
    work = [("W1 Parts 1-7 of the released script run to the end with finite R, t",
             len(done) == len(first) and all(r["finite"] for r in done), f"{len(done)} of {len(first)}"),
            ("W2 Parts 1-2 give three points 300 mm apart for at least 4 images of each recording",
             bool(done) and all(r["shape"] for r in done), f"{sum(r['shape'] for r in done)} of {len(done)}"
             f" (distance to the simulated board: median {np.median(dev):.1f}, largest {max(dev):.1f} mm)"),
            ("W3 Stage 1 and Stage 2 both lower their own cost",
             bool(done) and all(r["lower"] for r in done), f"{sum(r['lower'] for r in done)} of {len(done)}")]
    for text, good, value in work:
        print(f"  {'ok  ' if good else 'FAIL'} {text}: {value}")
    ok, strict = all(w[1] for w in work), True
    if crit:
        print(f"\nCriteria fixed before the first run, for the released Stage 2, medians over {min(seeds, 20)} recordings"
              + (" (they were set for 20: SEEDS=20):" if seeds < 20 else ":"))
        for c, g1, px, g2, deg, mm in crit:
            print(f"  C1 {c}: reprojection {px:.2f} px (limit {MAX_PX}): {word[bool(g1)]}")
            print(f"  C2 {c}: rotation {deg:.2f} deg (limit {MAX_DEG}), translation {mm:.1f} mm (limit {MAX_MM}): {word[bool(g2)]}")
        strict = all(q[1] and q[3] for q in crit)
        print("Noise, poses and initial errors are our own choice and the solver is a stand-in for MATLAB's,\n"
              "so this is no evidence against the results of the paper, which come from real recordings.")
    print(f"[demo] working parts: {'OK' if ok else 'FAIL'}"
          + (f"; all criteria: {word[strict]}" if crit else ""))
    print(f"[demo] per-run values: {out_dir}/runs.csv")
    if not ok or (os.environ.get("STRICT") == "1" and not strict):
        sys.exit(1)


if __name__ == "__main__":
    main()
