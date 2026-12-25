"""Run the released main_SPLiCE_extrinsic.m on one simulated recording and judge it."""
import os
import re
import subprocess

import numpy as np
from scipy.spatial.transform import Rotation as Rot

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
MAIN = os.path.join(REPO, "main_SPLiCE_extrinsic.m")


def mat(M):
    return "[" + ";".join(",".join(f"{v:.17g}" for v in r) for r in np.atleast_2d(M)) + "]"


# Parts 1-5 use one date and set of names, Parts 6-8 another: use the first everywhere.
NAMES = [("/output_image/0822-6/", "/output_image/1118-3/"), ("/finalselected'", "/finaldata'"),
         ("/calculated_3Dpoints.txt'", "/calculated_3Dpoints_for_video.txt'")]


def patched_script(root, sim, K=None, part8=False, metres=False, save=None):
    """Released script with other paths, initial guess and (optionally) K or metres instead of mm."""
    s = open(MAIN, encoding="utf-8").read()
    for a, b in NAMES + [("/home/minjikim/calibration", root)]:
        if a not in s:
            raise RuntimeError(f"{a} not found in the script")
        s = s.replace(a, b)
    s, n = re.subn(r"R_init=\[.*?\];", lambda _: f"R_init={mat(sim['R_init'])};", s, count=1, flags=re.S)
    s, m = re.subn(r"t_init= \[0;0;0\];", lambda _: f"t_init={mat(sim['t_init'] / (1000 if metres else 1))}';", s, count=1)
    if metres:
        s = s.replace("points_3D_list{end+1} = points_3D;", "points_3D_list{end+1} = points_3D/1000;")
    if K is not None:
        s = re.sub(r"\nK=\[.*?\];", lambda _: f"\nK={mat(K)};", s, count=1, flags=re.S)
    if (n, m) != (1, 1):
        raise RuntimeError("initial guess not found in the script")
    head, tail = s.split("% PART 8 :")
    if save:
        return head + save
    save = (f"\nK\nsave('-text','{root}/result.txt','R_optimized','t_optimized','R_optimized2',"
            "'t_optimized2','points_3D_list','lines_2D_list');\n")
    if part8:   # names used by Part 8 but defined nowhere in the repository
        save += "R_optimized0=R_init; t_optimized0=t_init; set(0,'defaultfigurevisible','off');\n"
        return head + save + "% PART 8 :" + tail
    return head + save


def read_octave(path):
    """Minimal reader for matrices and cells in Octave text files."""
    out, lines, i = {}, open(path, encoding="utf-8").read().split("\n"), 0
    name, shape = None, None
    while i < len(lines):
        if lines[i].startswith("# name: "):
            name = lines[i][8:]
        elif lines[i].startswith("# rows: "):
            shape = int(lines[i][8:])
        elif lines[i].startswith("# columns: ") and lines[i - 2] == "# type: matrix":
            M = np.array([[float(v) for v in r.split()] for r in lines[i + 1:i + 1 + shape]])
            out.setdefault(name, []).append(M)
            i += shape
        i += 1
    cells = out.pop("<cell-element>")
    k = len(cells) // 2
    res = {n: v[0] for n, v in out.items()}
    res["points"], res["lines"] = cells[:k], cells[k:]
    return res


def octave(script, solver="lm", timeout=600, cwd=None):
    env = dict(os.environ, SPLICE_SOLVER=solver)
    cmd = ["octave-cli", "--no-gui", "--quiet", "--norc", "--path", REPO,
           "--path", os.path.join(HERE, "octave_shims"), script]
    r = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=timeout, check=False, cwd=cwd)
    return r.returncode, r.stdout + r.stderr


def run_released(root, sim, K=None, solver="lm", part8=False, metres=False):
    path = os.path.join(root, "run_main.m")
    with open(path, "w", encoding="utf-8") as f:
        f.write(patched_script(root, sim, K, part8, metres))
    code, log = octave(path, solver)
    with open(os.path.join(root, "octave.log"), "w", encoding="utf-8") as f:
        f.write(log)
    res = os.path.join(root, "result.txt")
    if not os.path.exists(res):
        return None, code, log
    out = read_octave(res)
    if metres:
        out["points"] = [1000 * q for q in out["points"]]
        out.update({k: 1000 * out[k] for k in ("t_optimized", "t_optimized2")})
    out["costs"] = [(float(a), float(b)) for a, b in re.findall(r"cost (\S+) -> (\S+)", log)]
    # Part 1 drops samples beyond the detected edge: keep the frames that were used
    p3 = os.path.join(sim["paths"]["p3"], "calculated_3Dpoints_for_video.txt")
    used = {int(float(r.split()[1])) for r in open(p3, encoding="utf-8") if r.strip()}
    out["frames"] = [f for f in sim["frames"] if int(f["name"][4:]) in used]
    if len(out["frames"]) != len(out["points"]):
        raise RuntimeError("frames and 3D points do not match")
    return out, code, log


def normalise(R, t):
    """Most favourable reading of an unconstrained R, t: free scale, sign, nearest rotation."""
    R, t = np.array(R, float), np.array(t, float).ravel()
    s = 2 / (np.linalg.norm(R[:, 0]) + np.linalg.norm(R[:, 1]))
    if (R[:, 0] * 500 + t)[2] < 0:
        s = -s
    A = s * R[:, :2]
    U, _, Vt = np.linalg.svd(A, full_matrices=False)
    r = U @ Vt
    return np.c_[r, np.cross(r[:, 0], r[:, 1])], s * t


def judge(sim, R, t, res, K=None):
    """Errors of R, t with the 3D points that the released Parts 1-6 computed."""
    K = sim["K"] if K is None else K
    t = np.array(t, float).ravel()
    d = []
    for X, f in zip(res["points"], res["frames"]):
        q = (X @ np.array(R).T + t) @ K.T
        d.append(np.linalg.norm(q[:, :2] / q[:, 2:] - f["uv"], axis=1))
    Rn, tn = normalise(R, t)
    dR = Rot.from_matrix(sim["R"] @ Rn.T)
    e = np.abs(dR.as_euler("xyz", degrees=True))
    return dict(px=float(np.sqrt(np.mean(np.square(d)))), rot=float(np.degrees(dR.magnitude())),
                axis=[float(v) for v in e], trans=[float(v) for v in np.abs(tn - sim["t"])],
                raw_trans=float(np.linalg.norm(t - sim["t"])),
                raw_len=float(np.linalg.norm(np.array(R)[:, 0])))
