# caduta della stoffa: ogni capo rivestito da garments.py viene messo sul corpo in piedi, con le braccia giù, e lasciato
# cadere con gravità, attrito e contatto (XPBD). Il risultato torna nella posa di riposo dello scheletro e si salva.
# uso: python3 garments.py && python3 drape.py [donna|uomo] [capi...]
import numpy as np, json, pickle, sys, time
from numba import njit
from scipy.spatial import cKDTree
import garments as G

POSE = json.load(open(G.W + 'pose.json'))


def bones(sex, names):
    r = POSE[sex + '-piedi']['r']
    M = np.array([np.array(r[n]).reshape(4, 4).T if n in r else np.eye(4) for n in names])
    k = np.cbrt(np.linalg.det(np.array(r['pelvis']).reshape(4, 4).T[:3, :3]))
    M[:, :3] /= k
    return M


def blend(sex, g, wd=None):
    M = bones(sex, g['names'])
    A = (M[g['J']] * (g['W'] / g['W'].sum(1, keepdims=True))[..., None, None]).sum(1)
    if wd is None: return A
    B = np.zeros((wd.max() + 1, 4, 4)); np.add.at(B, wd, A)
    return B / np.bincount(wd)[:, None, None]


pose = lambda A, P: np.einsum('nij,nj->ni', A[:, :3, :3], P) + A[:, :3, 3]
unpose = lambda A, X: np.linalg.solve(A[:, :3, :3], (X - A[:, :3, 3])[..., None])[..., 0]


@njit(cache=True, fastmath=True)
def frame(X, V, w, E, L, cs, B, LB, cb, Q, N, H, act, mu, T, tk, h, sub, damp, grav):
    n = len(X); X0 = np.empty_like(X)
    for _ in range(sub):
        for i in range(n):
            for k in range(3): X0[i, k] = X[i, k]
            if w[i] == 0: continue
            V[i, 1] -= grav * h
            for k in range(3):
                V[i, k] *= damp
                X[i, k] += V[i, k] * h
        for S, R, c in ((E, L, cs), (B, LB, cb)):
            for e in range(len(S)):
                a, b = S[e, 0], S[e, 1]; ws = w[a] + w[b]
                if ws == 0: continue
                dx = X[a, 0] - X[b, 0]; dy = X[a, 1] - X[b, 1]; dz = X[a, 2] - X[b, 2]
                l = np.sqrt(dx * dx + dy * dy + dz * dz) + 1e-9
                f = (l - R[e]) / (ws + c[e] / (h * h)) / l
                X[a, 0] -= w[a] * f * dx; X[a, 1] -= w[a] * f * dy; X[a, 2] -= w[a] * f * dz
                X[b, 0] += w[b] * f * dx; X[b, 1] += w[b] * f * dy; X[b, 2] += w[b] * f * dz
        for i in range(n):
            if w[i] == 0: continue
            if tk[i] > 0:
                for k in range(3): X[i, k] += (T[i, k] - X[i, k]) * tk[i]
            for q in range(Q.shape[1]):
                if not act[i, q]: continue
                d = 0.
                for k in range(3): d += (X[i, k] - Q[i, q, k]) * N[i, q, k]
                p = H[i, q] - d
                if p <= 0: continue
                if p > .004: p = .004
                t0 = X[i, 0] - X0[i, 0]; t1 = X[i, 1] - X0[i, 1]; t2 = X[i, 2] - X0[i, 2]
                s = t0 * N[i, q, 0] + t1 * N[i, q, 1] + t2 * N[i, q, 2]
                t0 -= s * N[i, q, 0]; t1 -= s * N[i, q, 1]; t2 -= s * N[i, q, 2]
                tl = np.sqrt(t0 * t0 + t1 * t1 + t2 * t2) + 1e-12
                f = min(1., mu * p / tl)
                X[i, 0] += N[i, q, 0] * p - t0 * f; X[i, 1] += N[i, q, 1] * p - t1 * f; X[i, 2] += N[i, q, 2] * p - t2 * f
        for i in range(n):
            if w[i] == 0: continue
            for k in range(3):
                v = (X[i, k] - X0[i, k]) / h
                V[i, k] = max(-1.5, min(1.5, v))


def edges(F):
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1)
    o = np.concatenate([F[:, 2], F[:, 0], F[:, 1]])
    s = np.lexsort((e[:, 1], e[:, 0])); e, o = e[s], o[s]
    same = (e[1:] == e[:-1]).all(1); B = np.c_[o[:-1][same], o[1:][same]]; B = B[B[:, 0] != B[:, 1]]
    E, c = np.unique(e, axis=0, return_counts=True)
    return E, B, np.unique(E[c == 1])


# parametri: gioco attorno al corpo (ease), quanto la vita segue il giro più largo (hang), rigidità, spessore
FAB = dict(
    maglietta=dict(ease=1.03, hang=.99, bend=2e-3, sub=1),
    camicia=dict(ease=1.06, hang=.93, bend=2e-3),
    giacca=dict(ease=1.02, hang=.96, bend=4e-4, soft=.03),
    blazer=dict(ease=1.0, hang=.9, bend=5e-5, keep=.01, soft=.022),
    pantaloni=dict(ease=1.05, bend=4e-4),
    cargo=dict(ease=1.0, bend=2e-4, keep=.004),
    gonna=dict(ease=1.0, bend=2e-3),
)
FAB['camicia-corta'] = FAB['camicia']; FAB['felpa'] = FAB['giacca']
FAB['bermuda'] = FAB['pantaloni']
FAB['minigonna'] = FAB['gonna-lunga'] = FAB['gonna']
TOPS = ('maglietta', 'camicia', 'camicia-corta', 'giacca', 'felpa', 'blazer')
OUT = ('maglietta', 'giacca', 'felpa', 'blazer')
SEWN = ('maglietta',)
SKIRTS = ('gonna', 'minigonna', 'gonna-lunga')


def region(c, X, k=1):
    # 0 busto e gambe, 1 braccio sinistro, 2 braccio destro, dal corpo più vicino
    S = c['g']['S']; al = S[:, [G.SEG.index(q + '_l') for q in ('arm', 'fore', 'hand')]].sum(1); ar = S[:, [G.SEG.index(q + '_r') for q in ('arm', 'fore', 'hand')]].sum(1)
    j = cKDTree(c['BP']).query(X)[1]
    return al[j], ar[j]


def drape(n, sex, c, g1, P, seconds=2.2, log=True):
    f = FAB[n]; b = c['b']; t0 = time.time()
    if sex == 'donna' and n in ('giacca', 'felpa'): f = {**f, 'ease': .97, 'hang': .86}
    for _ in range(0 if 'rest' in g1 else f.get('sub', 0)):
        g1 = G.subdiv({**g1, 'P': P, 'S': g1.get('S', np.zeros((len(P), 1)))}); P = g1['P']
    g1 = {**g1, 'P': P}
    wd = np.arange(len(P)) if 'rest' in g1 else G.weld(P); F = wd[g1['I']]; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    m = wd.max() + 1; R = np.zeros((m, 3)); R[wd] = P; A = blend(sex, g1, wd); X = pose(A, R); T = X.copy()
    E, B, bd = edges(F)
    y0, y1 = R[:, 1].min(), R[:, 1].max(); pv, nk, sh, th = (G.jp(b, k) for k in ('pelvis', 'neck_01', 'upperarm_l', 'thigh_l'))
    al, ar = region(c, R); arm = np.maximum(al, ar)
    # misure del cartamodello: circonferenza e lunghezza trattate a parte
    axis = np.tile([0, 1., 0], (m, 1))
    for s, wgt, x in (('arm_l', al, 1), ('arm_r', ar, -1)):
        fr = G.FR[b][s]; fo = G.FR[b][s.replace('arm', 'fore')]; tt = G.loc(b, s, R)[0]
        axis = np.where((wgt > .5)[:, None], np.where((tt > 1)[:, None], fo[1], fr[1]), axis)
    ec = np.full(m, f['ease'])
    if n in TOPS and 'hang' in f:
        tor = arm < .35; ys = np.linspace(y0, sh[1] - .06, 40); C = np.zeros(40)
        for i, y in enumerate(ys):
            q = R[tor & (np.abs(R[:, 1] - y) < .012)]
            if len(q) > 20:
                cx, cz = 0, np.median(q[:, 2]); a = np.arctan2(q[:, 0] - cx, q[:, 2] - cz); bi = ((a + np.pi) / (2 * np.pi) * 36).astype(int) % 36; r = np.zeros(36); np.maximum.at(r, bi, np.hypot(q[:, 0] - cx, q[:, 2] - cz)); r = np.where(r > 0, r, r[r > 0].mean()); C[i] = 2 * np.pi * r.mean()
        C = np.convolve(np.pad(C, 2, 'edge'), np.ones(5) / 5, 'valid'); top = np.maximum.accumulate(C[::-1])[::-1]
        k = np.maximum(f['hang'] * top / np.maximum(C, .2), 1); print(' giri', (C[::8] * 100).round(), 'aggiunta', k[::8].round(2)) if log else 0
        ec = np.where(tor, ec * np.interp(R[:, 1], ys, k), ec)
    def rest(S):
        d = R[S[:, 0]] - R[S[:, 1]]; ax = G.unit(axis[S[:, 0]] + axis[S[:, 1]]); u = (d * ax).sum(1); v = np.sqrt(np.maximum((d ** 2).sum(1) - u ** 2, 0)); return np.sqrt(u ** 2 + (v * (ec[S[:, 0]] + ec[S[:, 1]]) / 2) ** 2)
    # strati sovrapposti (orli, tasche, bottoni): restano appoggiati uno all'altro
    M, _ = G.adj(F, m); near = M + M @ M; prs = cKDTree(R).query_pairs(.006, output_type='ndarray')
    if len(prs):
        k = np.asarray(near[prs[:, 0], prs[:, 1]]).ravel() == 0; prs = prs[k]
        if len(prs) > 4 * m: prs = prs[np.random.default_rng(0).permutation(len(prs))[:4 * m]]
    L, LB = rest(E), rest(B); LG = np.linalg.norm(R[prs[:, 0]] - R[prs[:, 1]], axis=1) if len(prs) else np.zeros(0)
    rg = np.random.default_rng(1); E = np.concatenate([E, prs.reshape(-1, 2)]); L = np.r_[L, LG]; o = rg.permutation(len(E)); E, L = E[o].astype(np.int64), L[o]; o = rg.permutation(len(B)); B, LB = B[o].astype(np.int64), LB[o]
    if 'rest' in g1: E, L, B, LB = g1['rest']
    cs = np.full(len(E), 1e-8); cb = np.full(len(B), f['bend'] * 1.)
    # fermi: cinture, collo, camicia infilata nei pantaloni
    w = np.ones(m); tk = np.full(m, f.get('keep', 0.))
    if n in SKIRTS or n in ('pantaloni', 'cargo', 'bermuda', 'pantaloncini'): w[R[:, 1] > y1 - .045] = 0
    if n in ('camicia', 'camicia-corta'): w[(R[:, 1] < y0 + .05) & (arm < .3)] = 0
    if n in TOPS:
        d = np.hypot(R[:, 0], R[:, 2] - nk[2]); col = np.clip((R[:, 1] - nk[1] + .02) / .03, 0, 1) * (d < .13); tk = np.maximum(tk, col * .3)
    # corpo in posa
    g = c['g']; AB = blend(sex, g); XB = pose(AB, c['BP']); NB = G.normals(XB, g['I'], c['wid']); ff = c['fg']; XF = pose(blend(sex, ff), c['FB']); NF = G.normals(XF, ff['I'], G.weld(c['FB']))
    S = g['S']; ab = S[:, [G.SEG.index(q + x) for q in ('arm', 'fore', 'hand') for x in ('_l', '_r')]].sum(1) > .5
    cp, cn, ca = [XB, XF, c['VP'][c['vc']]], [NB, NF, c['VN'][c['vc']]], [ab, np.zeros(len(XF), bool), np.zeros(len(c['vc']), bool)]
    if n in OUT:
        for q in ('pantaloni',) if sex == 'donna' else ('pantaloni', 'cargo'):
            if q in c['done']:
                gq, pq = c['done'][q]; wq = G.weld(gq['P']); xq = pose(blend(sex, gq), pq); k = (np.abs(pq[:, 0]) < .32) & (pq[:, 1] > y0 - .06); cp.append(xq[k]); cn.append(G.normals(xq, gq['I'], wq)[k]); ca.append(np.zeros(k.sum(), bool))
    cp, cn, ca = map(np.concatenate, (cp, cn, ca)); trees = [(cKDTree(cp[~ca]), cp[~ca], cn[~ca]), (cKDTree(cp[ca]), cp[ca], cn[ca])]
    # quota di partenza di ogni strato dalla pelle: gli strati interni restano interni
    def contact(X, first=None):
        Q = np.zeros((m, 2, 3)); N = np.zeros((m, 2, 3)); H = np.zeros((m, 2)); act = np.zeros((m, 2), np.bool_)
        for q, (t, p, nn) in enumerate(trees):
            d, j = t.query(X, k=4, distance_upper_bound=.09); ok = np.isfinite(d); jj = np.where(ok, j, 0); ww = np.where(ok, 1 / (np.where(ok, d, 1) + .002) ** 2, 0); s = ww.sum(1); has = s > 0; ww = ww / np.maximum(s, 1e-9)[:, None]
            Q[:, q] = (p[jj] * ww[..., None]).sum(1); N[:, q] = G.unit((nn[jj] * ww[..., None]).sum(1)); hh = ((X - Q[:, q]) * N[:, q]).sum(1)
            lat = np.sqrt(np.maximum(((X - Q[:, q]) ** 2).sum(1) - hh ** 2, 0)); own = (arm > .5) if q else (arm < .5); act[:, q] = has & (lat < .018) & (own | (hh > -.012)); H[:, q] = hh
        return Q, N, H, act
    Q, N, H0, act = contact(X); thick = .0045 if n in ('pantaloni', 'bermuda', 'pantaloncini', 'cargo') + SKIRTS else .0035
    if n in OUT: thick = .005
    hb = ((R - c['BP'][cKDTree(c['BP']).query(R)[1]]) ** 2).sum(1) ** .5
    H = np.full((m, 2), thick); V = np.zeros_like(X); dt, sub = 1 / 60, 12; fr = int(seconds * 60); sub = 30 if n in ('pantaloni', 'bermuda', 'pantaloncini', 'cargo') + SKIRTS else 16
    for i in range(fr):
        Q, N, _, act = contact(X); u = i / fr
        frame(X, V, w, E, L, cs, B, LB, cb, Q, N, H, act, .5, T, tk, dt / sub, sub, .995 if u < .6 else .97, 9.8)
        if log and i % 40 == 39: print('  ', i, 'velocità media mm/s', (np.linalg.norm(V, axis=1).mean() * 1000).round(1))
    l = np.linalg.norm(X[E[:, 0]] - X[E[:, 1]], axis=1);
    if log: print(n, sex, m, 'spostamento medio/max cm', (np.linalg.norm(X - T, axis=1).mean() * 100).round(2), (np.linalg.norm(X - T, axis=1).max() * 100).round(2), 'stiramento', np.percentile(l / np.maximum(L, 1e-6), [1, 50, 99]).round(2), 's', round(time.time() - t0, 1))
    assert np.isfinite(X).all()
    if f.get('soft'):  # capi a più strati (fodere, tasche, revers): tutti gli strati seguono la stessa caduta, senza mescolarsi
        d, j = cKDTree(T).query(T, k=90); ww = np.exp(-(d / f['soft']) ** 2); D = X - T
        for _ in range(3): D = (D[j] * ww[..., None]).sum(1) / ww.sum(1)[:, None]
        X = T + D
    elif len(prs):  # colletto, abbottonatura, cintura: dove la stoffa è doppia gli strati si muovono insieme
        k = np.zeros(m); k[prs.ravel()] = 1; dd, jj = cKDTree(T).query(T, k=60); w1 = np.exp(-(dd / .008) ** 2); k = np.clip((k[jj] * w1).sum(1) / w1.sum(1) * 2.2, 0, 1)[:, None]; w2 = np.exp(-(dd / .013) ** 2); D = X - T
        for _ in range(2): D = (D[jj] * w2[..., None]).sum(1) / w2.sum(1)[:, None]
        X = X * (1 - k) + (T + D) * k
    return g1, unpose(A, X)[wd]


def snug(c, P):
    # pantaloncini: la stoffa in eccesso si raccoglie verso la gamba, così stanno sotto le maglie
    hem = G.jp(c['b'], 'pelvis')[1] - .05; u = np.clip((P[:, 1] - hem + .05) / .05, 0, 1); gap = .010 - .005 * u; k = .35 - .25 * u
    d, j = cKDTree(c['BP']).query(P, k=12); w = 1 / (d + .004) ** 2; w /= w.sum(1, keepdims=True); q = (c['BP'][j] * w[..., None]).sum(1); v = P - q; l = np.linalg.norm(v, axis=1); f = np.where(l > gap, (gap + (l - gap) * k) / np.maximum(l, 1e-6), 1); D = v * (f - 1)[:, None]
    e, i = cKDTree(P).query(P, k=60); ww = np.exp(-(e / .02) ** 2)
    for _ in range(3): D = (D[i] * ww[..., None]).sum(1) / ww.sum(1)[:, None]
    return P + D


def rotz(o, a):
    M = np.eye(4); ca, sa = np.cos(a), np.sin(a); M[:2, :2] = [[ca, -sa], [sa, ca]]; M[:3, 3] = o - M[:3, :3] @ o
    return M


def hips(X, y0, y1, na=96):
    # inviluppo convesso a fette, sfumato in altezza
    from scipy.spatial import ConvexHull
    ys = np.arange(y0, y1, .007); th = np.linspace(-np.pi, np.pi, na, endpoint=False); D = np.c_[np.sin(th), np.cos(th)]; Rr = []; cz = np.median(X[(X[:, 1] > y0) & (X[:, 1] < y1), 2])
    for y in ys:
        q = X[np.abs(X[:, 1] - y) < .009][:, [0, 2]] - [0, cz]; h = ConvexHull(q); A, bb = h.equations[:, :2], h.equations[:, 2]; t = -bb[None] / np.where(D @ A.T > 1e-6, D @ A.T, np.nan); Rr.append(np.nanmin(t, 1))
    Rr = np.array(Rr)
    for _ in range(4): p = np.pad(Rr, ((1, 1), (0, 0)), 'edge'); Rr = .5 * Rr + .25 * (p[:-2] + p[2:]); Rr = .5 * Rr + .25 * (np.roll(Rr, 1, 1) + np.roll(Rr, -1, 1))
    P = np.stack([D[:, 0] * Rr, np.broadcast_to(ys[:, None], Rr.shape), cz + D[:, 1] * Rr], -1); u = np.roll(P, -1, 1) - np.roll(P, 1, 1); N = G.unit(np.stack([-u[..., 2], 0 * Rr, u[..., 0]], -1)); N *= np.sign((N * (P - [0, 0, cz])).sum(-1, keepdims=True)); return P.reshape(-1, 3), N.reshape(-1, 3), ys


def sewn(n, sex, c, log=True):
    # come in sartoria digitale: i teli si cuciono attorno al corpo a braccia larghe, poi le braccia scendono e la stoffa le segue
    import modella
    t0 = time.time(); b, g = c['b'], c['g']; names = g['names']; M0 = bones(sex, names); at = lambda j: (bones(sex, [j])[0] @ np.r_[G.jp(b, j), 1])[:3]
    sh, el, wr = at('upperarm_l'), at('lowerarm_l'), at('hand_l'); now = np.arctan2(el[1] - sh[1], el[0] - sh[0]); lift = np.radians(-27) - now
    W4 = g['W'] / g['W'].sum(1, keepdims=True); isarm = {x: np.array([k.endswith(x) and G.segof(k)[:-2] in ('arm', 'fore', 'hand') for k in names]) for x in ('_l', '_r')}
    if n == 'x': return
    def body(u):  # u=1 braccia larghe, 0 braccia giù
        M = M0.copy()
        for x, s in (('_l', 1), ('_r', -1)): M[isarm[x]] = rotz(sh * [s, 1, 1], lift * u * s) @ M0[isarm[x]]
        X = pose((M[g['J']] * W4[..., None, None]).sum(1), c['BP']); return X, G.normals(X, g['I'], c['wid'])
    S = g['S']; ba = S[:, [G.SEG.index(q + x) for q in ('arm', 'fore', 'hand') for x in ('_l', '_r')]].sum(1); XB, NB = body(1); R = rotz(sh, lift); up = lambda p: (R @ np.r_[p, 1])[:3]
    ff = c['fg']; XF = pose(blend(sex, ff), c['FB']); fix = [(c['VP'][c['vc']], c['VN'][c['vc']])]
    # sotto la vita la stoffa cade su una superficie tesa attorno a fianchi e pantaloni, senza patte, passanti e solchi
    low = [XF[:0]]; waist = at('pelvis')[1]
    for z in ('pantaloni',) if sex == 'donna' else ('pantaloni', 'cargo'):
        if z in c['done']: gq, pq = c['done'][z]; xq = pose(blend(sex, gq), pq); waist = max(waist, xq[:, 1].max()); low.append(xq[np.abs(xq[:, 0]) < .3])
    g1 = modella.build(sex, dict(P=XB, N=NB, arm=ba, pv=at('pelvis'), nk=at('neck_01'), sh=sh, el=up(el), wr=up(wr)), np.concatenate(low)); F = g1['I']; m = len(g1['P']); q = g1['S']; E, B, bd = edges(F); hemy = g1['P'][:, 1].min()
    r = lambda e: np.linalg.norm(g1['P'][e[:, 0]] - g1['P'][e[:, 1]], axis=1); L, LB = np.maximum(r(E), .0015), np.maximum(r(B), .0015); hem, cu, nd, slv = q[:, 2], q[:, 3], q[:, 4], q[:, 5]
    sc = np.where(nd < .018, .92, 1.); L = L * (sc[E[:, 0]] + sc[E[:, 1]]) / 2; LB = LB * (sc[B[:, 0]] + sc[B[:, 1]]) / 2; rg = np.random.default_rng(1); k = rg.permutation(len(E)); E, L = E[k].astype(np.int64), L[k]; k = rg.permutation(len(B)); B, LB = B[k].astype(np.int64), LB[k]
    hp, hn, hy = hips(np.concatenate(low + [body(0)[0][ba < .05]]), hemy - .06, waist + .03); fix.append((hp + hn * .005, hn))
    X = g1['P'].copy(); V = np.zeros_like(X); w = np.ones(m); tk = np.zeros(m); cs = np.full(len(E), 1e-8); cb = np.full(len(B), FAB[n]['bend']); H = np.full((m, 2), .0045); A1, A2, A3 = 6, 90, 110
    for i in range(A1 + A2 + A3):
        u = 1 - np.clip((i - A1) / A2, 0, 1); u = u * u * (3 - 2 * u)
        if i == 0 or A1 <= i <= A1 + A2 + 1:
            XB, NB = body(u); a = ba > .5; keepb = (ba < .55) & (XB[:, 1] > waist + .025); bp = np.concatenate([XB[keepb]] + [f[0] for f in fix]); bn = np.concatenate([NB[keepb]] + [f[1] for f in fix]); a = ba > .45; tr = [(cKDTree(bp), bp, bn), (cKDTree(XB[a]), XB[a], NB[a])]
        T = X.copy()
        Q = np.zeros((m, 2, 3)); N = np.zeros((m, 2, 3)); act = np.zeros((m, 2), np.bool_)
        for z, (t, p, nn) in enumerate(tr):
            d, j = t.query(X, k=4); ww = 1 / (d + .002) ** 2; ww /= ww.sum(1, keepdims=True); Q[:, z] = (p[j] * ww[..., None]).sum(1); N[:, z] = G.unit((nn[j] * ww[..., None]).sum(1)); hh = ((X - Q[:, z]) * N[:, z]).sum(1); lat = np.sqrt(np.maximum(((X - Q[:, z]) ** 2).sum(1) - hh ** 2, 0)); act[:, z] = (d[:, 0] < .09) & (lat < .016) & (((slv > .5) if z else (slv <= .5)) | (hh > (-.06 if z else -.012)))
        frame(X, V, w, E, L, cs, B, LB, cb, Q, N, H, act, .3, T, tk, 1 / 720, 12, .985 if i < A1 + A2 + 70 else .96, 9.8)
        if log and i % 20 == 0: ct_ = (np.abs(X[:, 0]) < .02) & (X[:, 2] > 0); print('   ', i, 'davanti: orlo', X[ct_][:, 1].min().round(3), 'collo', X[ct_][:, 1].max().round(3), 'dietro: orlo', X[(np.abs(X[:, 0]) < .02) & (X[:, 2] < 0)][:, 1].min().round(3))
        if log and i in (A1 - 1, A1 + A2 - 1, A1 + A2 + A3 - 1): l = np.linalg.norm(X[E[:, 0]] - X[E[:, 1]], axis=1) / L; print('  fase', i, 'mm/s', (np.linalg.norm(V, axis=1).mean() * 1000).round(1), 'stiramento', np.percentile(l, [1, 50, 99]).round(2))
    assert np.isfinite(X).all()
    # superficie fine: si raddoppia la maglia e si ammorbidisce, bordi compresi
    sb = G.subdiv(dict(P=X, U=g1['U'], S=np.c_[slv, nd, np.minimum(hem, cu)], J=np.zeros((m, 4), int), W=np.tile([1., 0, 0, 0], (m, 1)), names=['x'], I=F)); X, F, slv = sb['P'], sb['I'], sb['S'][:, 0]; m = len(X); g1 = {**g1, 'U': sb['U'], 'I': F}; Ef, _, bd = edges(F); Mx, dg = G.adj(F, m); u, ct = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1), axis=0, return_counts=True); be = u[ct == 1]; from scipy.sparse import coo_matrix as CM; Mb = CM((np.ones(2 * len(be)), (np.r_[be[:, 0], be[:, 1]], np.r_[be[:, 1], be[:, 0]])), (m, m)).tocsr(); db = np.maximum(np.asarray(Mb.sum(1)).reshape(-1, 1), 1); isb = np.zeros(m, bool); isb[bd] = 1; dg = np.asarray(dg).reshape(-1, 1)
    for _ in range(8):
        for lam in (.5, -.52): Y = np.where(isb[:, None], Mb @ X / db, Mx @ X / dg); X = X + lam * (Y - X)
    # il giro del collo è una curva pulita, con la costina in leggero rilievo
    ndf = sb['S'][:, 1]; kn = isb & (ndf < .004); ke = isb & (sb['S'][:, 2] < .004)
    for _ in range(14): X = np.where(ke[:, None], .5 * X + .5 * (Mb @ X) / db, X)
    er = np.clip((.03 - sb['S'][:, 2]) / .03, 0, 1)[:, None] * ~isb[:, None]
    for _ in range(8): X = X + .5 * er * (Mx @ X / dg - X)
    for _ in range(25): X = np.where(kn[:, None], .5 * X + .5 * (Mb @ X) / db, X)
    ring = np.clip((.05 - ndf) / .05, 0, 1)[:, None] * ~kn[:, None]
    for _ in range(12): X = X + .5 * ring * (Mx @ X / dg - X)
    X = X + G.normals(X, F, np.arange(m)) * (.0016 * np.clip((.018 - ndf) / .003, 0, 1))[:, None]
    # i pesi delle ossa vengono dalla pelle vicina nella posa finale; la manica guarda solo il braccio
    D = np.zeros((len(XB), len(names))); np.add.at(D, (np.arange(len(XB))[:, None], g['J']), g['W'])
    def near(msk): k = np.where(msk)[0]; d, j = cKDTree(XB[k]).query(X, k=8); ww = 1 / (d + .004) ** 2; ww /= ww.sum(1, keepdims=True); return (D[k[j]] * ww[..., None]).sum(1)
    s = slv[:, None]; Z = near(ba > .15) * s + near(ba < .85) * (1 - s)
    for _ in range(30): Z = .5 * Z + .5 * (Mx @ Z) / dg
    # da seduti il dietro dell'orlo resta con il bacino, il davanti si appoggia sulle cosce
    leg = np.array([k.startswith(('thigh', 'calf')) for k in names]); back = np.clip((at('pelvis')[2] + .05 - X[:, 2]) / .07, 0, 1); mv = Z[:, leg].sum(1) * back; Z[:, leg] *= (1 - back)[:, None]; Z[:, names.index('pelvis')] += mv
    J = np.argsort(-Z, 1)[:, :4]; ww = np.take_along_axis(Z, J, 1); ww = np.where(ww < .01, 0, ww); g1 = {**g1, 'names': names, 'J': J, 'W': ww / ww.sum(1, keepdims=True), 'S': np.zeros((m, 1))}
    P = unpose(blend(sex, g1), X); g1['P'] = P; print(' tempo', round(time.time() - t0, 1)); return g1, P


if __name__ == '__main__':
    arg = sys.argv[1:]; who = [a for a in arg if a in ('donna', 'uomo')] or ['donna', 'uomo']; want = [a for a in arg if a not in ('donna', 'uomo')]
    st = pickle.load(open(G.W + 'stato.pkl', 'rb'))
    for sex in who:
        c = st[sex]; c['done'] = {}
        try: c['done'] = pickle.load(open(G.W + f'caduti-{sex}.pkl', 'rb')) if want else {}
        except FileNotFoundError: pass
        for n, g1, P in c['items']:
            if want and n not in want: continue
            if n in SEWN: g1, P = sewn(n, sex, c)
            elif n == 'pantaloncini': P = snug(c, P)
            elif n in FAB: g1, P = drape(n, sex, c, g1, P)
            c['done'][n] = (g1, P); print(sex, n, G.finish(n, sex, c, g1, P))
        pickle.dump(c['done'], open(G.W + f'caduti-{sex}.pkl', 'wb'))
