# maglietta modellata attorno al corpo a braccia scostate: superficie implicita (busto teso, maniche, spalle) e triangoli regolari
import numpy as np
from scipy.spatial import cKDTree, ConvexHull
from skimage.measure import marching_cubes
import garments as G

SHAPES = dict(
    donna=dict(ease=.007, slope=.16, hem=-.045, sleeve=.60, cuff=.012, neck=(.082, .078), flare=.0),
    uomo=dict(ease=.009, slope=.05, hem=-.045, sleeve=.72, cuff=.018, neck=(.088, .086), flare=.002),
)


def tidy(g):
    # unisce i punti che il taglio ha lasciato uno sopra l'altro
    n = len(g['P']); u, first, inv = np.unique(np.round(g['P'], 5), axis=0, return_index=True, return_inverse=True); I = inv.ravel()[g['I']]; I = I[(I[:, 0] != I[:, 1]) & (I[:, 1] != I[:, 2]) & (I[:, 0] != I[:, 2])]
    return G.compact({k: (v[first] if isinstance(v, np.ndarray) and k != 'I' and len(v) == n else I if k == 'I' else v) for k, v in g.items()}, np.ones(len(I), bool))


def smin(a, b, k):
    h = np.clip(.5 + .5 * (b - a) / k, 0, 1)
    return b * (1 - h) + a * h - k * h * (1 - h)


def build(sex, body, low, step=.0095):
    # body: corpo in posa (P, N, arm quota braccio, pv, nk, sh, el, wr); low: pantaloni e gonne che stanno sotto
    m = SHAPES[sex]; P, N, arm = body['P'], body['N'], body['arm']; pv, nk, sh, el = (body[k] for k in ('pv', 'nk', 'sh', 'el')); hem = pv[1] + m['hem']; La = np.linalg.norm(el - sh); ax = G.unit(el - sh)
    tor = P[arm < .3]; ay = sh[1] - .11; cz = np.median(tor[(tor[:, 1] > hem) & (tor[:, 1] < ay), 2]); th = np.linspace(-np.pi, np.pi, 96, endpoint=False); D = np.c_[np.sin(th), np.cos(th)]
    # sezioni tese del busto, poi la stoffa pende dal punto più largo
    ys = np.arange(hem - .05, ay + .001, .007); R = []; al = np.concatenate([tor, low]) if len(low) else tor
    for y in ys:
        q = al[np.abs(al[:, 1] - y) < .010][:, [0, 2]] - [0, cz]; h = ConvexHull(q); A, bb = h.equations[:, :2], h.equations[:, 2]; k = D @ A.T; R.append(np.nanmin(np.where(k > 1e-6, -bb / np.where(k > 1e-6, k, 1), np.nan), 1))
    R = np.array(R) + m['ease']
    for i in range(len(ys) - 2, -1, -1): R[i] = np.maximum(R[i], R[i + 1] - m['slope'] * .007)
    for i in range(1, len(ys)): R[i] = np.maximum(R[i], R[i - 1] - .30 * .007)
    for _ in range(6): p = np.pad(R, ((1, 1), (0, 0)), 'edge'); R = np.maximum(R, .5 * R + .25 * (p[:-2] + p[2:])); R = .5 * R + .25 * (np.roll(R, 1, 1) + np.roll(R, -1, 1))
    R += m['flare'] * np.clip((pv[1] + .12 - ys) / .2, 0, 1)[:, None]
    # braccio: centro e raggio lungo l'asse
    AR = P[(arm > .5) & (P[:, 0] > 0)]; ta = (AR - sh) @ ax; ts = np.linspace(.25 * La, .95 * La, 12); C, r = [], []
    for t in ts: q = AR[np.abs(ta - t) < .014]; c = (q.min(0) + q.max(0)) / 2; c = sh + ax * t + (c - sh - ax * ((c - sh) @ ax)); C.append(c); r.append(np.percentile(np.linalg.norm((q - c) - ((q - c) @ ax)[:, None] * ax, axis=1), 97))
    C, r = np.array(C), np.array(r); L = La * m['sleeve']
    lo = np.array([-(sh[0] + La + .06), hem - .04, tor[:, 2].min() - .07]); hi = np.array([sh[0] + La + .06, nk[1] + .10, tor[:, 2].max() + .07]); n = np.ceil((hi - lo) / step).astype(int); g = np.stack(np.meshgrid(*[lo[i] + np.arange(n[i]) * step for i in range(3)], indexing='ij'), -1); X = g.reshape(-1, 3)
    # pelle scostata, solo busto alto e spalle
    k = (P[:, 1] > ay - .06) & (P[:, 1] < nk[1] + .08); d, j = cKDTree(P[k]).query(X, k=6); w = 1 / (d + .004) ** 2; w /= w.sum(1, keepdims=True); f1 = (((X[:, None] - P[k][j]) * N[k][j]).sum(-1) * w).sum(1); f1 = np.where(np.abs(f1) < d[:, 0] * .5, np.sign(f1) * d[:, 0], f1) - m['ease']
    f1 = np.maximum(f1, (ay - .05) - X[:, 1])
    rr = np.hypot(X[:, 0], X[:, 2] - cz); iy = np.clip((X[:, 1] - ys[0]) / .007, 0, len(ys) - 1.001); i0 = iy.astype(int); fy = iy - i0; it = (np.arctan2(X[:, 0], X[:, 2] - cz) + np.pi) / (2 * np.pi) * 96; j0 = it.astype(int); ft = it - j0; g2 = lambda i, j: R[i, j % 96]; Rv = (g2(i0, j0) * (1 - ft) + g2(i0, j0 + 1) * ft) * (1 - fy) + (g2(i0 + 1, j0) * (1 - ft) + g2(i0 + 1, j0 + 1) * ft) * fy
    f2 = smin(-(rr - Rv), -(X[:, 1] * 0 + ay - X[:, 1]) * -1, .03) * -1
    XA = X * [1, 1, 1]; XA[:, 0] = np.abs(X[:, 0]); t = (XA - sh) @ ax; ct = np.stack([np.interp(t, ts, C[:, i] - ax[i] * ts) for i in range(3)], -1) + ax * t[:, None]; q = XA - ct; f3 = np.linalg.norm(q - (q @ ax)[:, None] * ax, axis=1) - np.interp(t, ts, r) - m['ease'] * .7 - m['cuff'] * np.clip(t / L, 0, 1.2); f3 = np.maximum(f3, .02 - t)
    f = smin(smin(f1, f2, .035), f3, .03).reshape(n)
    from scipy.ndimage import gaussian_filter
    f = gaussian_filter(f, 1.0); V, F, _, _ = marching_cubes(f, 0, spacing=(step,) * 3); V = V + lo; F = F.astype(int); a = V[F]
    if ((np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]) * (a.mean(1) - [0, ay, cz])).sum(1)).mean() < 0: F = F[:, ::-1]
    M, dg = G.adj(F, len(V)); dg = np.asarray(dg).reshape(-1, 1)
    for _ in range(12):
        for lam in (.5, -.52): V = V + lam * (M @ V / dg - V)
    def cols(V):
        xa = V * [1, 1, 1]; xa[:, 0] = np.abs(V[:, 0]); t = (xa - sh) @ ax; hc = V[:, 1] - hem; da = np.linalg.norm(xa - sh - t[:, None] * ax, axis=1); onarm = (da < np.interp(t, ts, r) + .045) & (t > .03); cu = np.where(onarm, L - t, 1.)
        a, b = m['neck']; nd = np.where(V[:, 1] > nk[1] - np.where(V[:, 2] > nk[2], .13, .035), (np.hypot(V[:, 0] / a, (V[:, 2] - nk[2] - .012) / b) - 1) * a, 1.); o = V - sh; sl = np.clip(t / .05, 0, 1) * np.clip((.125 - da) / .02, 0, 1); return hc, cu, nd, sl
    hc, cu, nd, sl = cols(V); u = np.where(sl > .5, V[:, 2], np.abs(np.arctan2(V[:, 0], V[:, 2] - cz)) * R.mean())
    fl = np.minimum.reduce([hc, cu, nd]); g = dict(P=V, U=np.c_[u, V[:, 1]] * 2.5, S=np.c_[V[:, :2], hc, cu, nd, sl, 0 * u], J=np.zeros((len(V), 4), int), W=np.tile([1., 0, 0, 0], (len(V), 1)), names=['x'], rig=sex, I=F)
    g = tidy(G.clip(g, fl + 1e-7))
    # solo il pezzo più grande
    from scipy.sparse.csgraph import connected_components
    M, dg = G.adj(g['I'], len(g['P'])); lab = connected_components(M)[1]; big = np.bincount(lab).argmax(); g = G.compact(g, (lab[g['I']] == big).all(1))
    # triangoli regolari: si distribuiscono i punti scivolando sulla superficie, bordi fermi
    E = np.sort(np.concatenate([g['I'][:, [0, 1]], g['I'][:, [1, 2]], g['I'][:, [2, 0]]]), 1); e, c = np.unique(E, axis=0, return_counts=True); bd = np.zeros(len(g['P']), bool); bd[np.unique(e[c == 1])] = 1; M, dg = G.adj(g['I'], len(bd)); dg = np.asarray(dg).reshape(-1, 1)
    X = g['P']
    for _ in range(10): nn = G.normals(X, g['I'], np.arange(len(X))); v = M @ X / dg - X; v -= nn * (v * nn).sum(1, keepdims=True); X = X + .5 * v * ~bd[:, None]
    g['P'] = X; print(' modello', sex, 'punti', len(X), 'orlo', X[:, 1].min().round(3), 'collo', X[:, 1].max().round(3)); return g
