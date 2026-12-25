"""Own implementation of the paper's Eq. (9) and Eq. (13).

The released code has neither the combined cost of Eq. (9) (it minimises the two
terms one after the other) nor the Manhattan-world refinement of Eq. (13).
"""
import numpy as np
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation as Rot


def line(p):
    v = np.cross([p[0], p[1], 1.0], [p[2], p[3], 1.0])
    return v / np.hypot(v[0], v[1])


def meet(a, b):
    v = np.cross(a, b)
    return v[:2] / v[2]


def prepare(pts, lines):
    ls = np.array([[line(r) for r in q] for q in lines])
    pc = np.array([np.mean([meet(q[3], q[4]), meet(q[4], q[5]), meet(q[3], q[5])], axis=0) for q in ls])
    return np.array(pts), ls, pc


def residuals(R, t, K, data, vp=True):
    X, ls, pc = data
    q = (X @ R.T + t) @ K.T
    q = q / q[..., 2:]
    out = [np.sum(ls[:, :3] * q, axis=2).ravel()]            # point to vertical line
    if vp:                                                   # vanishing point, Eq. (8)
        pr = np.cross(q[:, 0], q[:, 2])
        m = np.cross(pr[:, None], ls[:, 3:])
        out.append((pc[:, None] - m[..., :2] / m[..., 2:]).ravel())
    return np.concatenate(out)


def solve(sim, pts, lines, vp=True, loss="linear", K=None, prior=False):
    """prior: also keep R, t near the measured initial guess (8 deg, 20 mm; not in the paper),
    because the cost of Eq. (9) hardly depends on the height of the LiDAR."""
    K = sim["K"] if K is None else K
    data = prepare(pts, lines)

    def fun(x):
        r = residuals(Rot.from_rotvec(x[:3]).as_matrix() @ sim["R_init"], x[3:] * 100, K, data, vp)
        return np.r_[r, x[:3] / np.radians(8), (x[3:] * 100 - sim["t_init"]) / 20] if prior else r
    r = least_squares(fun, np.r_[0, 0, 0, sim["t_init"] / 100], loss=loss, method="lm" if loss == "linear" else "trf",
                      max_nfev=3000 if loss == "linear" else 300)
    return Rot.from_rotvec(r.x[:3]).as_matrix() @ sim["R_init"], r.x[3:] * 100


def refine_mw(R, K, pts, lines):
    """Eq. (13): the board normal must be parallel to the third Manhattan axis."""
    vd, n = [], []
    for X, l in zip(pts, lines):
        nrm = np.array([K.T @ line(r) for r in l])
        nrm /= np.linalg.norm(nrm, axis=1)[:, None]
        v = np.linalg.svd(nrm[:3])[2][2]
        h = np.linalg.svd(nrm[3:])[2][2]
        w = np.cross(v, h)
        d = X[2] - X[0]
        m = np.array([d[1], -d[0], 0]) / np.hypot(d[0], d[1])
        w /= np.linalg.norm(w)
        vd.append(w * np.sign(w @ (R @ m)))
        n.append(m)
    vd, n = np.array(vd), np.array(n)

    def fun(x):
        return np.sum((n @ (Rot.from_rotvec(x).as_matrix() @ R).T) * vd, axis=1) - 1
    r = least_squares(fun, np.zeros(3), method="lm", xtol=1e-12, ftol=1e-12, gtol=1e-12)
    return Rot.from_rotvec(r.x).as_matrix() @ R
