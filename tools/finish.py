# Post-voxel finishing done straight on the voxel grids (exact): sight channels, notches, posts, hollow optics, fills.
import numpy as np
from kit import VS, GX0, GY0, GZ0, PARTS

def _ix(v, o): return int(round((v - o) / VS))

def region(g, x0, x1, y0, y1, z0, z1):
    return (slice(max(0, _ix(min(x0, x1), GX0)), max(0, _ix(max(x0, x1), GX0))),
            slice(max(0, _ix(min(y0, y1), GY0)), max(0, _ix(max(y0, y1), GY0))),
            slice(max(0, _ix(min(z0, z1), GZ0)), max(0, _ix(max(z0, z1), GZ0))))

def clear(g, x0, x1, y0, y1, z0, z1, parts=PARTS):
    r = region(g, x0, x1, y0, y1, z0, z1)
    for p in parts: g.grids[p][r] = 0

def fill(g, x0, x1, y0, y1, z0, z1, col, part="body"):
    r = region(g, x0, x1, y0, y1, z0, z1)
    g.grids[part][r] = col

def recolor(g, x0, x1, y0, y1, z0, z1, col, parts=PARTS, only=None):
    r = region(g, x0, x1, y0, y1, z0, z1)
    for p in parts:
        s = g.grids[p][r]
        m = s > 0 if only is None else np.isin(s, only)
        s[m] = col

def top_at(g, z0, z1, x=0.0, parts=("body", "bolt")):
    """highest solid y over a z range along x"""
    ix = _ix(x, GX0); best = None
    r = region(g, 0, 0, GY0, 22, z0, z1)
    for p in parts:
        col = g.grids[p][ix, :, r[2]]
        ys = np.nonzero(col.any(axis=1))[0]
        if len(ys): best = max(best if best is not None else -999, GY0 + (ys.max() + 1) * VS)
    return best

def irons(g, line, rear_z, front_z, notch=0.4, post=0.14, ear=1.2, col=1, rear_len=0.9, post_len=0.6, front_part="body", rear_part="body", grid=0.5):
    if grid:
        # sights built on the 5 mm sight grid: 2 cm notch, 1 cm post, everything on pixel boundaries
        line, rear_z, front_z = snap(line + 0.25, grid) - 0.0, snap(rear_z, grid), snap(front_z, grid)
        notch, post, ear, rear_len, post_len = 1.0, 0.5, 2.0, 1.0, 1.0
        g.meta["line"] = line; g.meta["front_z"] = front_z
    """Make the sight picture exact: a clear channel above the line between the sights, a square notch in the
    rear sight whose bottom sits just under the line, a thin post whose tip sits on the line."""
    # slide/receiver must be under the rear sight: walk forward until it is (and report the real rear_z)
    for _ in range(40):
        t = top_at(g, rear_z - rear_len / 2, rear_z + rear_len / 2)
        if t is not None and t > line - 2.5: break
        rear_z -= 0.25
    g.meta["rear_z"] = rear_z
    # rear sight blade (ears either side of the notch) up to line + 0.55
    base_r = top_at(g, rear_z - rear_len / 2, rear_z + rear_len / 2) or line - 1
    fill(g, -ear, ear, min(base_r, line - 1.0), line + (0.0 if grid else 0.1), rear_z - rear_len / 2, rear_z + rear_len / 2, col, rear_part)
    cl = 0.5 if grid else 0.45
    clear(g, -notch, notch, line - cl, line + 3, rear_z - rear_len, rear_z + rear_len)
    clear(g, -notch, notch, line - cl, line + 8, rear_z + rear_len / 2, rear_z + 60)       # nothing behind it pokes into the view
    # everything between the sights stays under the line near the centre
    clear(g, -max(0.6, notch), max(0.6, notch), line - cl, line + 6, front_z + post_len / 2, rear_z - rear_len / 2)
    clear(g, -2.0, 2.0, line - cl, line + 6, front_z - 6, front_z - post_len / 2)
    # the post
    clear(g, -2.0, 2.0, line - cl, line + 6, front_z - post_len / 2, front_z + post_len / 2)
    base_f = top_at(g, front_z - post_len / 2, front_z + post_len / 2) or line - 1
    fill(g, -post, post, min(base_f, line - 1.0), line, front_z - post_len / 2, front_z + post_len / 2, col, front_part)

def hollow(g, line, z0, z1, r):
    """bore an optic out along the sight line so the view through it is clear"""
    xs = GX0 + (np.arange(g.grids["body"].shape[0]) + 0.5) * VS
    ys = GY0 + (np.arange(g.grids["body"].shape[1]) + 0.5) * VS
    m = (xs[:, None] ** 2 + (ys[None, :] - line) ** 2) <= r * r
    zz = region(g, 0, 0, 0, 0, z0, z1)[2]
    for p in PARTS:
        sl = g.grids[p][:, :, zz]
        sl[m] = 0

def lens(g, line, z, r, col=11, part="body"):
    xs = GX0 + (np.arange(g.grids["body"].shape[0]) + 0.5) * VS
    ys = GY0 + (np.arange(g.grids["body"].shape[1]) + 0.5) * VS
    m = (xs[:, None] ** 2 + (ys[None, :] - line) ** 2) <= r * r
    iz = _ix(z, GZ0)
    sl = g.grids[part][:, :, iz]; sl[m] = col


def _coarse_block(comp, f):
    nx, ny, nz = comp.shape
    b = comp.reshape(nx // f, f, ny // f, f, nz // f, f).transpose(0, 2, 4, 1, 3, 5).reshape(nx // f, ny // f, nz // f, f ** 3)
    occ = (b > 0).sum(-1)
    best = np.zeros(occ.shape, np.uint8); bestn = np.zeros(occ.shape, np.int32)
    for v in np.unique(b):
        if v == 0: continue
        n = (b == v).sum(-1)
        upd = n > bestn; best[upd] = v; bestn[upd] = n[upd]
    best[occ * 8 < f ** 3 * 3] = 0          # 37.5 % full is enough, so thin barrels and posts survive
    return best.repeat(f, 0).repeat(f, 1).repeat(f, 2)

def coarsen(g, keep=(), f=4, fk=2):
    """Rebuild the gun on a big-pixel grid (f x 2.5 mm), majority vote for shape and the most common part+colour per
    pixel; inside the `keep` boxes (sights / optics) use the half-size grid (fk x 2.5 mm)."""
    full = np.zeros(g.grids["body"].shape, np.uint8)
    for pi, p in enumerate(PARTS):
        m = g.grids[p] > 0
        full[m] = g.grids[p][m] + 32 * pi
    occ_any = full > 0
    if not occ_any.any(): return
    lo, hi = [], []
    for ax in range(3):
        idx = np.nonzero(occ_any.any(axis=tuple(a for a in range(3) if a != ax)))[0]
        lo.append(max(0, int(idx.min()) // f * f - f)); hi.append(min(full.shape[ax], (int(idx.max()) // f + 2) * f))
    del occ_any
    win = (slice(lo[0], hi[0]), slice(lo[1], hi[1]), slice(lo[2], hi[2]))
    comp = full[win]
    fine = full.copy()
    fine[win] = _coarse_block(comp, f)
    if keep:
        half = full.copy(); half[win] = _coarse_block(comp, fk)
        for bx in keep:
            r = region(g, *[round(v / (fk * VS)) * fk * VS for v in bx])
            fine[r] = half[r]
    for pi, p in enumerate(PARTS):
        sel = (fine > 0) & ((fine.astype(np.int16) - 1) // 32 == pi)
        out = np.zeros_like(fine); out[sel] = fine[sel] - 32 * pi
        g.grids[p] = out

def snap(v, s=0.5):
    return round(v / s) * s

def ads_clearance(g, line, rear_z, eye, near=4.0, tan_v=0.55, tan_h=1.35):
    """Voxels that the aiming camera (eye at rear_z + eye on the sight line, 4 cm near plane) would cut open."""
    xs = GX0 + (np.arange(g.grids["body"].shape[0]) + 0.5) * VS
    ys = GY0 + (np.arange(g.grids["body"].shape[1]) + 0.5) * VS
    zs = GZ0 + (np.arange(g.grids["body"].shape[2]) + 0.5) * VS
    ze = rear_z + eye
    zr = (zs > ze - near - 0.5) & (zs < ze + 0.5)
    bad = 0
    for p in PARTS:
        occ = np.nonzero(g.grids[p][:, :, zr])
        if len(occ[0]) == 0: continue
        x = xs[occ[0]]; y = ys[occ[1]]; z = zs[zr][occ[2]]
        d = ze - z
        m = (d > -0.25) & (d < near) & (np.abs(y - line) < np.maximum(d, 0) * tan_v + 0.6) & (np.abs(x) < np.maximum(d, 0) * tan_h + 0.6)
        bad += int(m.sum())
    return bad

def fix_eye(g):
    """Push the eye back (or forward) until the aiming camera clears the gun; otherwise cut a cheek channel."""
    m = g.meta
    if m.get("sight", "iron") == "none": return
    line, rz, eye0 = m["line"] + m.get("eye_lift", 0.0), m["rear_z"], m.get("eye", 8.0)
    if ads_clearance(g, line, rz, eye0) == 0: return
    for de in [x * 0.5 for x in range(1, 61)]:
        for e in (eye0 + de, eye0 - de):
            if e >= (5.0 if not m.get("pistol") else 18.0) and ads_clearance(g, line, rz, e) == 0:
                m["eye"] = e; return
    # nothing works: clear what the camera would cut through around the eye
    ze = rz + eye0
    clear(g, -6.5, 6.5, line - 3.25, line + 3.5, ze - 4.75, ze + 0.75)
    m["eye"] = eye0


def _cyl_blocks(g, line, z0, z1, r, col, r2=None, part="body", px=0.5):
    """solid cylinder along z on the 5 mm sight grid (each 5 mm block filled if its centre is inside)"""
    xs = GX0 + (np.arange(g.grids["body"].shape[0]) + 0.5) * VS
    ys = GY0 + (np.arange(g.grids["body"].shape[1]) + 0.5) * VS
    zs = GZ0 + (np.arange(g.grids["body"].shape[2]) + 0.5) * VS
    bx = (np.floor(xs / px) + 0.5) * px; by = (np.floor(ys / px) + 0.5) * px; bz = (np.floor(zs / px) + 0.5) * px
    zi = np.nonzero((bz >= min(z0, z1)) & (bz <= max(z0, z1)))[0]
    if len(zi) == 0: return
    for k in zi:
        f = (bz[k] - z0) / ((z1 - z0) if z1 != z0 else 1)
        rr = r if r2 is None else r + (r2 - r) * f
        m = (bx[:, None] ** 2 + (by[None, :] - line) ** 2) <= rr * rr
        g.grids[part][:, :, k][m] = col

def scope_model(g, line, z0, z1):
    """A clean, chunky rifle scope: objective bell, 30 mm tube, turrets, eyepiece, two rings with mounts down to
    the receiver. Replaces whatever the photo trace had there. z0 = front of the objective, z1 = back of the eyepiece."""
    L = z1 - z0
    tube = 1.5; bell = 2.25 if L > 30 else 2.0; eye_r = 2.0
    # remove the old optic (everything at scope height over its length)
    clear(g, -5, 5, line - tube - 0.75, line + 6, z0 - 1.0, z1 + 1.0)
    obj = min(7.0, L * 0.2); ocu = min(6.0, L * 0.18)
    _cyl_blocks(g, line, z0, z0 + obj * 0.6, bell, 1)
    _cyl_blocks(g, line, z0 + obj * 0.6, z0 + obj, bell, 1, r2=tube)          # bell tapers into the tube
    _cyl_blocks(g, line, z0 + obj, z1 - ocu, tube, 1)
    _cyl_blocks(g, line, z1 - ocu, z1 - ocu * 0.6, tube, 1, r2=eye_r)
    _cyl_blocks(g, line, z1 - ocu * 0.6, z1, eye_r, 1)
    _cyl_blocks(g, line, z0, z0 + 0.5, bell - 0.5, 11)                          # front lens
    mid = snap((z0 + obj + z1 - ocu) / 2)
    fill(g, -0.75, 0.75, line + tube - 0.25, line + tube + 1.25, mid - 0.75, mid + 0.75, 1)     # elevation turret
    fill(g, tube - 0.25, tube + 1.25, line - 0.75, line + 0.75, mid - 0.75, mid + 0.75, 1)     # windage turret
    for zr in (snap(z0 + obj + 1.5), snap(z1 - ocu - 1.5)):
        _cyl_blocks(g, line, zr - 0.5, zr + 0.5, tube + 0.5, 31)                # ring
        base = top_at(g, zr - 0.5, zr + 0.5, parts=("body",))
        # top_at now sees the ring itself; look under it for the receiver
        r = region(g, -0.5, 0.5, GY0, line - tube - 0.6, zr - 0.5, zr + 0.5)
        col = g.grids["body"][r]
        ys = np.nonzero(col.any(axis=(0, 2)))[0]
        if len(ys):
            ytop = GY0 + (r[1].start + ys.max() + 1) * VS
            fill(g, -1.0, 1.0, snap(ytop - 0.5), line - tube, zr - 0.5, zr + 0.5, 31)

def islands(g, min_frac=0.03, max_blocks=120):
    """Remove floating bits: pieces of the gun (all parts together) not connected to the main body and smaller than
    min_frac of it. Works on 5 mm blocks. Returns how many blocks were removed."""
    occ = np.zeros(g.grids["body"].shape, bool)
    for p in PARTS: occ |= g.grids[p] > 0
    nx, ny, nz = occ.shape
    b = occ.reshape(nx // 2, 2, ny // 2, 2, nz // 2, 2).any(axis=(1, 3, 5))
    pts = np.argwhere(b)
    if len(pts) == 0: return 0
    idx = {tuple(p): i for i, p in enumerate(pts.tolist())}
    comp = -np.ones(len(pts), np.int32)
    sizes = []
    nb = [(dx, dy, dz) for dx in (-1, 0, 1) for dy in (-1, 0, 1) for dz in (-1, 0, 1) if (dx, dy, dz) != (0, 0, 0)]
    plist = pts.tolist()
    for i in range(len(pts)):
        if comp[i] >= 0: continue
        c = len(sizes); comp[i] = c; stack = [i]; n = 0
        while stack:
            j = stack.pop(); n += 1
            x, y, z = plist[j]
            for dx, dy, dz in nb:
                k = idx.get((x + dx, y + dy, z + dz))
                if k is not None and comp[k] < 0: comp[k] = c; stack.append(k)
        sizes.append(n)
    big = max(sizes)
    removed = 0
    boxes = {}
    for i, (x, y, z) in enumerate(plist):
        c = comp[i]
        if sizes[c] == big: continue
        bb = boxes.setdefault(c, [x, y, z, x, y, z])
        bb[0] = min(bb[0], x); bb[1] = min(bb[1], y); bb[2] = min(bb[2], z); bb[3] = max(bb[3], x); bb[4] = max(bb[4], y); bb[5] = max(bb[5], z)
        if sizes[c] <= max_blocks:
            sl = (slice(2 * x, 2 * x + 2), slice(2 * y, 2 * y + 2), slice(2 * z, 2 * z + 2))
            if any((g.grids[p][sl] > 0).any() for p in ("mag", "bolt", "extra")): continue
            g.grids["body"][sl] = 0
            removed += 1
    def cm(i, o): return round(GX0 * (o == 0) + GY0 * (o == 1) + GZ0 * (o == 2) + i * 2 * VS, 1)
    g.meta["_islands"] = ["%d blk %s z %.0f..%.0f y %.0f..%.0f" % (sizes[c], "removed" if sizes[c] <= max_blocks else "KEPT", cm(b[2], 2), cm(b[5] + 1, 2), cm(b[1], 1), cm(b[4] + 1, 1)) for c, b in boxes.items()][:6]
    return removed
