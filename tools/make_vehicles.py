# Blender (bpy) script: T-72B3, T-90M, Leopard 2A7, Leopard 1A5 and M1114 Humvee as destructible voxel data.
# Output: <outdir>/<name>.vxt  (VXT1 hull + turret grids, then a META block: ring offset, muzzle, coax, half extents)
# Game-local axes: x = right, y = up, z = back (vehicles face -z).
import bpy, sys, os, struct, random, math

OUT = sys.argv[-1] if len(sys.argv) > 1 else "out"
os.makedirs(OUT, exist_ok=True)
VS = 0.125

# palette ids shared with the game (voxels.cpp)
TAN, TAN2, TAN3, TRACK, STEEL, GLASS, TEAM, SOOT, TAN_D = 13, 14, 15, 16, 17, 18, 19, 20, 21
RU1, RU2, RU3, NG, NB, NK, ERA, TYRE, OD, DGREY, SAND = 24, 25, 26, 27, 28, 29, 30, 31, 32, 33, 34


def _h(x, y, z, s):
    n = math.sin(x * 12.9898 + y * 78.233 + z * 37.719 + s * 3.1) * 43758.5453
    return n - math.floor(n)


def _noise(x, y, z, f, s):
    x, y, z = x * f, y * f, z * f
    xi, yi, zi = math.floor(x), math.floor(y), math.floor(z)
    xf, yf, zf = x - xi, y - yi, z - zi
    t = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (xf if dx else 1 - xf) * (yf if dy else 1 - yf) * (zf if dz else 1 - zf)
                t += w * _h(xi + dx, yi + dy, zi + dz, s)
    return t


class Paint:
    """camouflage scheme: maps a world position to a palette id"""
    def __init__(self, scheme, seed):
        self.scheme, self.seed = scheme, seed

    def at(self, x, y, z):
        n = 0.7 * _noise(x, y, z, 0.9, self.seed) + 0.3 * _noise(x, y, z, 2.3, self.seed + 5)
        r = random.random()
        if self.scheme == "nato":                       # Bundeswehr three-tone
            return NK if n < 0.36 else (NB if n < 0.52 else NG)
        if self.scheme == "ru_camo":                    # green with sand and black disruptive patches
            return NK if n < 0.30 else (SAND if n > 0.68 else (RU1 if r < 0.7 else RU2))
        if self.scheme == "ru":                         # plain Russian green, worn
            return RU2 if r < 0.25 else (RU3 if r < 0.35 else RU1)
        if self.scheme == "pl":                         # Polish dark green with black and brown blotches
            return NK if n < 0.30 else (NB if n > 0.70 else (RU2 if r < 0.6 else OD))
        if self.scheme == "tan":
            return TAN2 if r < 0.22 else (TAN3 if r < 0.36 else TAN)
        return OD


class VGrid:
    def __init__(self, sx, sy, sz, paint, lift=0):
        self.sx, self.sy, self.sz = sx, sy + lift, sz
        self.c = bytearray(sx * self.sy * sz)
        self.paint = paint
        self.lift = lift          # raises the whole body (ground clearance); running gear is drawn with lift = 0

    def idx(self, x, y, z):
        return (y * self.sz + z) * self.sx + x

    def set(self, x, y, z, v):
        y += self.lift
        if 0 <= x < self.sx and 0 <= y < self.sy and 0 <= z < self.sz:
            if v == "paint":
                v = self.paint.at(x * VS, y * VS, z * VS)
            self.c[self.idx(x, y, z)] = v

    def get(self, x, y, z):
        y += self.lift
        if 0 <= x < self.sx and 0 <= y < self.sy and 0 <= z < self.sz:
            return self.c[self.idx(x, y, z)]
        return 0

    def box(self, x0, x1, y0, y1, z0, z1, v="paint"):
        for y in range(y0, y1):
            for z in range(z0, z1):
                for x in range(x0, x1):
                    self.set(x, y, z, v)

    def ell(self, cx, cy, cz, rx, ry, rz, v="paint", ymin=None):
        """ellipsoid (centre / radii in voxels); ymin cuts the bottom flat"""
        for y in range(int(cy - ry) - 1, int(cy + ry) + 2):
            if ymin is not None and y < ymin:
                continue
            for z in range(int(cz - rz) - 1, int(cz + rz) + 2):
                for x in range(int(cx - rx) - 1, int(cx + rx) + 2):
                    d = ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 + ((z + 0.5 - cz) / rz) ** 2
                    if d <= 1.0:
                        self.set(x, y, z, v)

    def cyl_z(self, cx, cy, r, z0, z1, v):
        """barrel along z, centre (cx, cy) in voxel units (can be .5)"""
        for z in range(z0, z1):
            for y in range(int(cy - r) - 1, int(cy + r) + 2):
                for x in range(int(cx - r) - 1, int(cx + r) + 2):
                    if (x + 0.5 - cx) ** 2 + (y + 0.5 - cy) ** 2 <= r * r:
                        self.set(x, y, z, v)


def tracks(H, W, L, wheels, skirts=True, rubber_flaps=False, height=6, tw=5):
    """full-length track runs: flat ground contact, raised idler (front) and drive sprocket (rear), big road wheels,
    return rollers; the body above is lifted by H.lift so the belly clears the ground"""
    lift, H.lift = H.lift, 0
    hgt = height + lift
    for z in range(0, L):
        e = min(z, L - 1 - z)
        y0 = max(0, 3 - e)
        y1 = hgt if e >= 2 else hgt - (2 - e)
        for x in list(range(0, tw)) + list(range(W - tw, W)):
            for y in range(y0, y1):
                H.set(x, y, z, TRACK if (z % 3) else SOOT)
    def wheel(zc, yc, r, hub):
        for x in (0, W - 1):
            for y in range(int(yc - r) - 1, int(yc + r) + 2):
                for z in range(int(zc - r) - 1, int(zc + r) + 2):
                    d2 = (y + 0.5 - yc) ** 2 + (z + 0.5 - zc) ** 2
                    if d2 <= r * r:
                        H.set(x, y, z, STEEL if d2 <= hub * hub else SOOT)
    step = (L - 16) / max(1, wheels - 1)
    for k in range(wheels):
        wheel(8 + k * step, 2.6, 2.3, 1.0)                 # road wheels
    wheel(L - 3.0, hgt - 3.0, 2.4, 1.2)                     # drive sprocket (rear)
    wheel(3.0, hgt - 3.2, 2.1, 0.9)                         # idler (front)
    H.lift = lift
    if skirts:
        H.box(0, 2, height - 3, height + 1, 4, L - 4)
        H.box(W - 2, W, height - 3, height + 1, 4, L - 4)
    if rubber_flaps:
        for z in range(4, L - 4, 4):
            H.box(0, 1, height - 4, height - 2, z, z + 3, TYRE)
            H.box(W - 1, W, height - 4, height - 2, z, z + 3, TYRE)


def write_vxt(name, H, hpiv, T, tpiv, ring, muzzle, coax, half_w, half_l, wheels=()):
    """wheels: (centre y, centre z, radius, x0, x1) in voxel units, for wheeled vehicles: the game spins them"""
    with open(os.path.join(OUT, name + ".vxt"), "wb") as f:
        f.write(b"VXT1")
        f.write(struct.pack("<i", 2))
        for g, piv in ((H, hpiv), (T, tpiv)):
            f.write(struct.pack("<iiif", g.sx, g.sy, g.sz, VS))
            f.write(struct.pack("<fff", *piv))
            f.write(bytes(g.c))
        f.write(b"META")
        ring = (ring[0], ring[1] + H.lift * VS, ring[2])
        f.write(struct.pack("<11f", *ring, *muzzle, *coax, half_w, half_l))
        if wheels:
            f.write(b"WHLS")
            f.write(struct.pack("<i", len(wheels)))
            for (cy, cz, r, x0, x1) in wheels:
                f.write(struct.pack("<ffffii", (x0 + x1) * 0.5 * VS, (cy + H.lift) * VS, cz * VS, r * VS, x0, x1))
    nh = sum(1 for b in H.c if b); nt = sum(1 for b in T.c if b)
    print("wrote", name, nh, "+", nt, "voxels")


# =========================================================================== T-72B3 (and the T-90M built on it)
def soviet(name, t90):
    random.seed(21 if t90 else 17)
    P = Paint("ru_camo" if t90 else "ru", 4 if t90 else 9)
    W, L = 28, 56                                         # 3.5 m x 7.0 m
    H = VGrid(W, 11, L, P, lift=2)
    tracks(H, W, L, 6, skirts=False, rubber_flaps=True, height=6)
    H.box(5, W - 5, 2, 6, 3, L - 3, OD)
    for z in range(0, L):                                  # low hull, steep glacis with the V splash board
        top = 9 if z >= 9 else 5 + (z * 4) // 9
        H.box(3, W - 3, 5, top, z, z + 1)
    H.box(1, W - 1, 8, 9, 6, L - 2)                        # fenders
    if t90:                                                # side ERA on the skirts + glacis Relikt
        for z in range(6, 26, 3):
            H.box(0, 2, 5, 8, z, z + 2, ERA); H.box(W - 2, W, 5, 8, z, z + 2, ERA)
        for x in range(4, W - 4, 3):
            H.box(x, x + 2, 6, 8, 2, 7, ERA)
    else:
        for x in range(5, W - 5, 4):
            H.box(x, x + 3, 7, 8, 3, 6, ERA)               # Kontakt-5 on the glacis
    for z in range(42, 54, 2):
        H.box(6, W - 6, 9, 10, z, z + 1, SOOT)             # engine deck grilles
    H.box(4, 11, 7, 10, L - 2, L)                          # rear fuel drums
    H.box(W - 11, W - 4, 7, 10, L - 2, L)
    H.box(12, 16, 9, 10, 4, 7, OD); H.box(13, 15, 9, 10, 3, 4, GLASS)   # driver
    H.box(8, W - 8, 6, 7, 1, 3, TEAM)                      # team ID on the glacis

    # turret: low cast dome (T-72) / welded box with wedge ERA (T-90M); barrel at the front (z = 0)
    T = VGrid(26, 9, 70, P)
    RX, RZ = 13, 50
    bar = 47 if t90 else 44
    if t90:
        for z in range(RZ - 10, RZ + 12):
            for y in range(0, 6):
                ins = max(0, (RZ - 6 - z) // 2) + (1 if y >= 5 else 0)
                T.box(2 + ins, 24 - ins, y, y + 1, z, z + 1)
        for x in range(3, 23, 3):                          # chevron Relikt on the turret face
            off = abs(x + 1 - RX) // 3
            T.box(x, x + 2, 1, 6, RZ - 13 + off, RZ - 10 + off, ERA)
        for z in range(RZ + 12, RZ + 19, 2):               # slat cage round the bustle
            T.box(1, 25, 4, 5, z, z + 1, DGREY)
        T.box(1, 2, 0, 5, RZ + 11, RZ + 19, DGREY); T.box(24, 25, 0, 5, RZ + 11, RZ + 19, DGREY)
        T.box(16, 19, 6, 9, RZ - 2, RZ + 1, OD)            # panoramic sight
        T.box(17, 18, 7, 8, RZ - 3, RZ - 2, GLASS)
    else:
        T.ell(RX, 0, RZ, 11.5, 6.5, 12.5, ymin=0)
        for x in range(4, 23, 3):                          # Kontakt-5 wedges
            T.box(x, x + 2, 3, 6, RZ - 13 + abs(x + 1 - RX) // 4, RZ - 10 + abs(x + 1 - RX) // 4, ERA)
        T.box(4, 8, 5, 7, RZ - 4, RZ - 1, STEEL); T.box(5, 7, 5, 7, RZ - 5, RZ - 4, GLASS)   # IR searchlight
    T.box(RX - 3, RX + 3, 1, 5, RZ - 14, RZ - 9, OD)       # mantlet
    T.cyl_z(RX, 3.0, 1.3, 0, RZ - 13, "paint")             # 125 mm 2A46 barrel
    T.cyl_z(RX, 3.0, 1.7, bar - 30, bar - 26, OD)          # bore evacuator / sleeve band
    T.box(RX - 1, RX + 1, 2, 4, 0, 1, STEEL)
    T.box(6, 11, 6, 8, RZ + 1, RZ + 6, OD)                 # commander's cupola + Kord / NSVT
    T.box(8, 9, 8, 9, RZ - 5, RZ + 3, TRACK)
    T.box(16, 20, 6, 7, RZ + 3, RZ + 7, OD)
    for zz in range(RZ - 4, RZ + 6, 3):                    # smoke dischargers
        T.box(1, 3, 3, 5, zz, zz + 2, SOOT); T.box(23, 25, 3, 5, zz, zz + 2, SOOT)
    T.box(0, 1, 2, 4, RZ, RZ + 6, TEAM); T.box(25, 26, 2, 4, RZ, RZ + 6, TEAM)
    ring = (0, 9 * VS, -4 * VS)
    write_vxt(name, H, (W / 2 * VS, 0, L / 2 * VS), T, (RX * VS, 0, RZ * VS), ring,
              (RX * VS, 3 * VS, 0), ((RX + 3) * VS, 3 * VS, (RZ - 14) * VS), W / 2 * VS, L / 2 * VS)


# =========================================================================== Leopard 2A7
def leo2():
    random.seed(31)
    P = Paint("nato", 12)
    W, L = 30, 62
    H = VGrid(W, 12, L, P, lift=2)
    tracks(H, W, L, 7, skirts=True, height=6)
    for z in range(6, L - 6, 6):
        H.box(0, 1, 3, 4, z, z + 1, NK)
    H.box(5, W - 5, 2, 6, 3, L - 3, OD)
    for z in range(0, L):
        top = 10 if z >= 8 else 5 + (z * 5) // 8
        H.box(3, W - 3, 5, top, z, z + 1)
    H.box(1, W - 1, 9, 10, 8, L - 2)
    for z in range(48, 60, 2):
        H.box(6, W - 6, 10, 11, z, z + 1, SOOT)
    H.box(13, 17, 10, 11, 8, 11, NK); H.box(14, 16, 10, 11, 7, 8, GLASS)
    H.box(8, W - 8, 7, 8, 3, 5, TEAM)
    H.box(3, W - 3, 2, 5, L - 1, L, NK)                    # rear plate
    T = VGrid(28, 10, 86, P)
    RX, RZ = 14, 62
    for z in range(RZ - 14, RZ + 16):                      # tall slab-sided turret
        for y in range(0, 7):
            T.box(2, 26, y, y + 1, z, z + 1)
    for z in range(RZ - 24, RZ - 14):                      # arrowhead wedge spaced armour
        k = RZ - 14 - z
        for y in range(1, 7):
            T.box(2 + k, RX - 1 - k // 3, y, y + 1, z, z + 1)
            T.box(RX + 1 + k // 3, 26 - k, y, y + 1, z, z + 1)
    T.box(RX - 3, RX + 3, 1, 6, RZ - 20, RZ - 14, NK)      # mantlet
    T.cyl_z(RX, 3.5, 1.3, 0, RZ - 20, "paint")             # 120 mm L/55
    T.cyl_z(RX, 3.5, 1.6, 0, 2, NK)
    T.box(RX - 1, RX + 1, 3, 5, 0, 1, STEEL)
    T.box(17, 22, 7, 9, RZ - 10, RZ - 6, NK); T.box(18, 21, 7, 9, RZ - 11, RZ - 10, GLASS)   # EMES sight
    T.box(6, 10, 7, 10, RZ - 2, RZ + 2, NK); T.box(7, 9, 8, 9, RZ - 3, RZ - 2, GLASS)        # PERI periscope
    T.box(3, 25, 1, 6, RZ + 16, RZ + 23)                   # stowage bustle
    for zz in range(RZ + 16, RZ + 24, 3):
        T.box(2, 26, 5, 6, zz, zz + 1, NK)
    for zz in range(RZ - 4, RZ + 4, 2):
        T.box(0, 2, 4, 6, zz, zz + 1, SOOT); T.box(26, 28, 4, 6, zz, zz + 1, SOOT)
    T.box(0, 1, 2, 5, RZ + 4, RZ + 12, TEAM); T.box(27, 28, 2, 5, RZ + 4, RZ + 12, TEAM)
    write_vxt("leo2a7", H, (W / 2 * VS, 0, L / 2 * VS), T, (RX * VS, 0, RZ * VS), (0, 10 * VS, -5 * VS),
              (RX * VS, 3.5 * VS, 0), ((RX + 4) * VS, 3 * VS, (RZ - 20) * VS), W / 2 * VS, L / 2 * VS)


# =========================================================================== Leopard 1A5
def leo1():
    random.seed(41)
    P = Paint("nato", 19)
    W, L = 26, 58
    H = VGrid(W, 11, L, P, lift=2)
    tracks(H, W, L, 7, skirts=True, height=6)
    H.box(5, W - 5, 2, 6, 3, L - 3, OD)
    for z in range(0, L):
        top = 9 if z >= 11 else 4 + (z * 5) // 11          # long sloped glacis
        H.box(3, W - 3, 5, top, z, z + 1)
    H.box(1, W - 1, 8, 9, 10, L - 2)
    for z in range(44, 55, 2):
        H.box(5, W - 5, 9, 10, z, z + 1, SOOT)
    H.box(11, 15, 9, 10, 11, 14, NK); H.box(12, 14, 9, 10, 10, 11, GLASS)
    H.box(7, W - 7, 6, 7, 3, 5, TEAM)
    T = VGrid(24, 9, 74, P)
    RX, RZ = 12, 50
    T.ell(RX, 0, RZ + 2, 10.5, 7.0, 14.0, ymin=0)          # rounded cast turret
    T.box(3, 21, 0, 5, RZ + 10, RZ + 18)                   # bustle
    T.box(RX - 3, RX + 3, 1, 5, RZ - 15, RZ - 10, NK)
    T.cyl_z(RX, 3.0, 1.15, 0, RZ - 15, "paint")            # 105 mm L7A3 with thermal sleeve
    T.cyl_z(RX, 3.0, 1.6, 14, 19, "paint")                 # bore evacuator
    T.box(RX - 1, RX + 1, 2, 4, 0, 1, STEEL)
    T.box(3, 8, 5, 8, RZ - 3, RZ + 2, NK)                  # commander's cupola
    T.box(15, 19, 5, 7, RZ + 2, RZ + 6, NK)
    T.box(18, 22, 4, 7, RZ - 10, RZ - 7, STEEL); T.box(19, 21, 5, 6, RZ - 11, RZ - 10, GLASS)   # searchlight
    for zz in range(RZ - 2, RZ + 6, 2):
        T.box(0, 2, 3, 5, zz, zz + 1, SOOT); T.box(22, 24, 3, 5, zz, zz + 1, SOOT)
    T.box(0, 1, 2, 4, RZ + 3, RZ + 9, TEAM); T.box(23, 24, 2, 4, RZ + 3, RZ + 9, TEAM)
    write_vxt("leo1", H, (W / 2 * VS, 0, L / 2 * VS), T, (RX * VS, 0, RZ * VS), (0, 9 * VS, -4 * VS),
              (RX * VS, 3 * VS, 0), ((RX + 3) * VS, 3 * VS, (RZ - 15) * VS), W / 2 * VS, L / 2 * VS)


# =========================================================================== M1114 up-armoured Humvee with M2 .50 cal
def humvee():
    random.seed(51)
    P = Paint("tan", 3)
    W, L = 17, 42                                          # 2.1 m x 5.25 m, roof at 2.1 m
    H = VGrid(W, 19, L, P)
    def tyre(zc):
        for x in list(range(0, 3)) + list(range(W - 3, W)):
            for y in range(0, 9):
                for z in range(zc - 5, zc + 5):
                    d2 = (y + 0.5 - 4.0) ** 2 + (z + 0.5 - zc) ** 2
                    if d2 <= 16.0:
                        H.set(x, y, z, STEEL if (d2 < 3.0 and x in (0, W - 1)) else TYRE)
    tyre(7); tyre(33)
    hum_wheels = [(4.0, zc, 4.0, x0, x0 + 3) for zc in (7, 33) for x0 in (0, W - 3)]
    H.box(3, W - 3, 4, 7, 3, L - 3, TAN_D)                 # chassis / belly, 0.5 m clearance
    H.box(0, W, 7, 9, 1, 13)                               # wheel arches / front fenders
    H.box(0, W, 7, 9, 28, 40)
    for z in range(0, 14):                                 # long hood sloping down to the grille
        top = 11 if z >= 4 else 9 + z // 2
        H.box(1, W - 1, 7, top, z, z + 1)
    for x in range(3, W - 3, 2):
        H.box(x, x + 1, 7, 10, 0, 1, SOOT)                 # grille slots
    H.box(2, 4, 8, 9, 0, 1, GLASS); H.box(W - 4, W - 2, 8, 9, 0, 1, GLASS)
    H.box(1, W - 1, 7, 17, 13, 29)                         # armoured crew cab
    H.box(2, W - 2, 11, 16, 13, 14, GLASS)                 # split windscreen
    H.box(8, 9, 11, 16, 13, 14, TAN_D)
    for z0 in (15, 22):                                    # thick door windows
        H.box(0, 1, 11, 15, z0, z0 + 5, GLASS); H.box(W - 1, W, 11, 15, z0, z0 + 5, GLASS)
        H.box(0, 1, 7, 16, z0 - 1, z0, TAN_D); H.box(W - 1, W, 7, 16, z0 - 1, z0, TAN_D)
    H.box(1, W - 1, 7, 12, 29, 41)                         # rear cargo with raised sides
    H.box(2, W - 2, 7, 9, 30, 40, TAN_D)
    H.box(1, W - 1, 7, 10, 41, 42, TAN_D)
    H.box(4, 13, 17, 18, 17, 25, TAN_D)                    # turret ring
    H.box(4, 13, 9, 10, 13, 14, TEAM)
    H.box(0, 1, 9, 11, 30, 39, TEAM); H.box(W - 1, W, 9, 11, 30, 39, TEAM)
    T = VGrid(14, 10, 20, P)
    RX, RZ = 7, 12
    T.box(1, 13, 0, 1, 7, 17, TAN_D)
    T.box(1, 13, 1, 7, 7, 8)                               # gun shield
    T.box(0, 1, 1, 7, 8, 15); T.box(13, 14, 1, 7, 8, 15)
    T.box(5, 9, 4, 6, 7, 8, GLASS)
    T.box(6, 8, 2, 4, 7, 13, TRACK)                        # M2 receiver
    T.box(6, 8, 4, 5, 9, 12, STEEL)
    T.box(6, 8, 2, 3, 13, 15, TRACK)
    T.cyl_z(7.0, 3.0, 0.6, 0, 7, TRACK)
    T.box(6, 8, 2, 4, 3, 5, STEEL)
    T.box(2, 5, 1, 3, 10, 13, OD)
    write_vxt("humvee", H, (W / 2 * VS, 0, L / 2 * VS), T, (RX * VS, 0, RZ * VS), (0, 18 * VS, 0.5 * VS),
              (7 * VS, 3 * VS, 0), (7 * VS, 3 * VS, 0), W / 2 * VS, L / 2 * VS, hum_wheels)


if True:
    soviet("t72", False)
    soviet("t90m", True)
    leo2()
    leo1()
    humvee()


# =========================================================================== KTO Rosomak 8x8 with Hitfist-30P turret
def rosomak():
    random.seed(61)
    P = Paint("pl", 22)
    W, L = 24, 62                                          # 3.0 m x 7.75 m
    H = VGrid(W, 19, L, P)
    for zc in (11, 21, 37, 47):                            # four axles of big off-road tyres
        for x in list(range(0, 3)) + list(range(W - 3, W)):
            for y in range(0, 10):
                for z in range(zc - 5, zc + 6):
                    d2 = (y + 0.5 - 4.5) ** 2 + (z + 0.5 - zc - 0.5) ** 2
                    if d2 <= 20.0:
                        H.set(x, y, z, STEEL if (d2 < 4.0 and x in (0, W - 1)) else TYRE)
    H.box(4, W - 4, 4, 8, 3, L - 2, OD)                    # belly (0.5 m clearance)
    for z in range(0, L):
        # steep lower nose, long sloping upper glacis, flat roof over the troop compartment
        if z < 4:
            lo, top = 6 + (4 - z) // 2, 9 + z // 2
        elif z < 16:
            lo, top = 4, 11 + (z - 4) // 2
        else:
            lo, top = 4, 17
        H.box(3, W - 3, lo, min(top, 11), z, z + 1)        # vertical lower sides
        for y in range(11, top):                           # upper sides lean in
            ins = (y - 11) // 2
            H.box(3 + ins, W - 3 - ins, y, y + 1, z, z + 1)
    H.box(2, W - 2, 9, 11, 2, L - 1)                       # fender line over the wheels
    H.box(4, 10, 17, 18, 16, 20, OD); H.box(5, 9, 16, 17, 15, 16, GLASS)   # driver's hatch (front left, on the roof edge)
    for z in range(6, 14, 2):
        ys = 11 + (z - 4) // 2 - 1                         # engine grille set into the glacis surface (front right)
        H.box(13, W - 5, ys, ys + 1, z, z + 1, SOOT)
    H.box(6, W - 6, 17, 18, 40, 48, OD)                    # roof hatches
    H.box(6, W - 6, 17, 18, 50, 56, OD)
    H.box(5, W - 5, 5, 15, L - 1, L, OD)                   # rear doors
    H.box(11, 13, 6, 14, L - 1, L, SOOT)
    H.box(3, 4, 6, 8, 0, 1, GLASS); H.box(W - 4, W - 3, 6, 8, 0, 1, GLASS)
    for z in range(26, 34, 2):
        H.box(2, 3, 12, 15, z, z + 1, TRACK); H.box(W - 3, W - 2, 12, 15, z, z + 1, TRACK)   # stowage rails
    H.box(3, 4, 10, 12, 52, 60, TEAM); H.box(W - 4, W - 3, 10, 12, 52, 60, TEAM)
    H.box(5, 11, 12, 13, 6, 8, TEAM)                       # team ID lying on the glacis
    T = VGrid(16, 9, 44, P)
    RX, RZ = 8, 26
    for z in range(RZ - 9, RZ + 8):                        # angular Hitfist-30P: faceted cheeks, flat top
        k = max(0, RZ - 5 - z)
        T.box(1 + k // 2, 15 - k // 2, 0, 6 - min(k // 2, 2), z, z + 1)
    T.box(3, 13, 0, 5, RZ + 8, RZ + 11)                    # rear bustle
    T.box(RX - 2, RX + 2, 1, 5, RZ - 12, RZ - 9, OD)       # mantlet
    T.cyl_z(RX, 3.0, 0.8, 0, RZ - 12, "paint")             # 30 mm Mk44 Bushmaster II
    T.cyl_z(RX, 3.0, 1.15, 0, 3, OD)                       # muzzle brake
    T.box(RX + 2, RX + 3, 1, 3, RZ - 13, RZ - 9, TRACK)    # coax
    T.box(10, 14, 6, 9, RZ - 3, RZ + 1, OD); T.box(11, 13, 7, 8, RZ - 4, RZ - 3, GLASS)   # commander's sight
    for zz in (RZ - 4, RZ - 1, RZ + 2):
        T.box(0, 2, 3, 5, zz, zz + 2, SOOT); T.box(14, 16, 3, 5, zz, zz + 2, SOOT)   # smoke launchers
    T.box(0, 1, 1, 3, RZ + 3, RZ + 7, TEAM); T.box(15, 16, 1, 3, RZ + 3, RZ + 7, TEAM)
    write_vxt("rosomak", H, (W / 2 * VS, 0, L / 2 * VS), T, (RX * VS, 0, RZ * VS), (0, 17 * VS, -5 * VS),
              (RX * VS, 3.0 * VS, 0), ((RX + 2.5) * VS, 2 * VS, (RZ - 13) * VS), W / 2 * VS, L / 2 * VS,
              [(4.5, zc + 0.5, math.sqrt(20.0), x0, x0 + 3) for zc in (11, 21, 37, 47) for x0 in (0, W - 3)])


# =========================================================================== M2A3 Bradley IFV: 25 mm Bushmaster + TOW
def bradley():
    random.seed(71)
    P = Paint("tan", 8)
    W, L = 29, 52
    H = VGrid(W, 16, L, P, lift=2)
    tracks(H, W, L, 6, skirts=True, height=7)
    for z in range(5, L - 5, 5):
        H.box(0, 2, 4, 8, z, z + 4, TAN2)                  # bolt-on side armour panels
    H.box(5, W - 5, 2, 7, 3, L - 3, TAN_D)
    for z in range(0, L):
        top = 13 if z >= 10 else 6 + (z * 7) // 10        # sloped glacis
        H.box(3, W - 3, 6, top, z, z + 1)
    H.box(1, W - 1, 9, 10, 10, L - 2)
    H.box(4, 11, 13, 14, 10, 15, TAN_D); H.box(6, 9, 12, 14, 9, 10, GLASS)   # driver hatch on the roof, periscopes at the glacis edge
    H.box(6, W - 6, 6, 13, L - 1, L, TAN_D)                # rear ramp
    H.box(10, W - 10, 7, 11, L - 1, L, TAN2)
    H.box(3, W - 3, 13, 14, 38, 48, TAN2)                  # troop hatch on the roof
    H.box(7, W - 7, 9, 10, 5, 7, TEAM)                     # team ID lying on the glacis
    H.box(2, 3, 10, 12, 18, 34, TEAM); H.box(W - 3, W - 2, 10, 12, 18, 34, TEAM)   # flush on the hull sides
    T = VGrid(24, 10, 46, P)
    RX, RZ = 12, 28
    for z in range(RZ - 9, RZ + 11):                       # angular two-man turret with sloped front
        k = max(0, RZ - 5 - z)
        T.box(3 + k // 2, 21 - k // 2, 0, 7 - min(k, 3), z, z + 1)
    T.box(4, 20, 0, 6, RZ + 11, RZ + 15)                   # rear bustle
    T.box(RX - 2, RX + 2, 1, 5, RZ - 13, RZ - 9, TAN_D)    # gun mantlet
    T.cyl_z(RX, 3.0, 0.8, 0, RZ - 13, TRACK)               # 25 mm M242 Bushmaster
    T.cyl_z(RX, 3.0, 1.1, 0, 2, TRACK)
    T.box(RX + 3, RX + 4, 2, 3, RZ - 14, RZ - 9, TRACK)    # coax M240C
    T.box(0, 4, 2, 7, RZ - 6, RZ + 8)                      # folded TOW launcher box (left side)
    T.box(0, 4, 3, 6, RZ - 7, RZ - 6, SOOT); T.box(0, 1, 3, 6, RZ - 6, RZ + 8, TAN_D)
    T.box(16, 20, 7, 10, RZ - 2, RZ + 2, TAN_D); T.box(17, 19, 8, 9, RZ - 3, RZ - 2, GLASS)    # commander's independent viewer
    T.box(8, 11, 7, 8, RZ, RZ + 4, TAN_D)                  # gunner's hatch
    for zz in (RZ - 4, RZ - 1):
        T.box(21, 23, 3, 5, zz, zz + 2, SOOT)              # smoke dischargers (right)
    T.box(21, 22, 1, 4, RZ + 3, RZ + 9, TEAM)               # flush on the turret side
    write_vxt("bradley", H, (W / 2 * VS, 0, L / 2 * VS), T, (RX * VS, 0, RZ * VS), (0, 13 * VS, -3 * VS),
              (RX * VS, 3 * VS, 0), ((RX + 3.5) * VS, 2.5 * VS, (RZ - 14) * VS), W / 2 * VS, L / 2 * VS)


rosomak()
bradley()
