# Artillery, mortars and attack helicopters as destructible voxel data (same VXT1 format as make_vehicles.py).
# Game-local axes: x = right, y = up, z = back (vehicles face -z).
#   75 mm field gun, M777 155 mm howitzer, M224 60 mm mortar, M120 120 mm mortar: hull = carriage / baseplate,
#   turret = the gun itself (the game traverses AND elevates it about the ring point).
#   AH-64D Apache, AH-1W SuperCobra: hull = airframe, turret = main rotor (spun by the game);
#   META coax = tail rotor hub (hull grid metres), muzzle = chin gun muzzle (hull grid metres).
import sys, os, math, random
src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "make_vehicles.py")).read()
exec(src.split("# =========================================================================== T-72B3")[0])


class Solid:
    def __init__(self, main, alt=None, p=0.0):
        self.main, self.alt, self.p = main, alt, p
    def at(self, x, y, z):
        if self.alt is not None and random.random() < self.p:
            return self.alt
        return self.main


def line3(G, a, b, r, v):
    """thick voxel line from a to b (voxel coords), radius r"""
    n = int(max(abs(b[0] - a[0]), abs(b[1] - a[1]), abs(b[2] - a[2])) * 2) + 1
    for i in range(n + 1):
        t = i / n
        x, y, z = (a[k] + (b[k] - a[k]) * t for k in range(3))
        for dy in range(-int(r) - 1, int(r) + 2):
            for dz in range(-int(r) - 1, int(r) + 2):
                for dx in range(-int(r) - 1, int(r) + 2):
                    if dx * dx + dy * dy + dz * dz <= r * r + 0.3:
                        G.set(int(math.floor(x)) + dx, int(math.floor(y)) + dy, int(math.floor(z)) + dz, v)


def wheel_x(G, x0, x1, yc, zc, r, hub=1.4):
    for x in range(x0, x1):
        for y in range(int(yc - r) - 1, int(yc + r) + 2):
            for z in range(int(zc - r) - 1, int(zc + r) + 2):
                d2 = (y + 0.5 - yc) ** 2 + (z + 0.5 - zc) ** 2
                if d2 <= r * r:
                    G.set(x, y, z, STEEL if d2 <= hub * hub else TYRE)


# =========================================================================== 75 mm pack howitzer
def gun75():
    random.seed(301)
    P = Solid(OD, RU2, 0.15)
    W, L = 16, 40
    H = VGrid(W, 10, L, P)
    AZ = 14
    wheel_x(H, 0, 2, 4, AZ, 4.0); wheel_x(H, W - 2, W, 4, AZ, 4.0)
    H.box(2, W - 2, 3, 5, AZ - 1, AZ + 1, STEEL)                 # axle
    H.box(4, W - 4, 3, 7, AZ - 4, AZ + 4)                        # carriage
    line3(H, (5.5, 4.5, AZ + 3), (2.0, 1.0, L - 3), 1.0, "paint")    # split trails
    line3(H, (10.5, 4.5, AZ + 3), (14.0, 1.0, L - 3), 1.0, "paint")
    H.box(0, 4, 0, 3, L - 3, L - 1, SOOT); H.box(12, 16, 0, 3, L - 3, L - 1, SOOT)   # spades
    H.box(6, 10, 5, 6, AZ + 2, AZ + 4, TEAM)
    T = VGrid(14, 8, 36, P)
    RX, RZ = 7, 22
    T.box(4, 10, 0, 4, RZ - 6, RZ + 5)                           # cradle
    T.cyl_z(RX, 2.5, 0.95, 0, RZ + 6, DGREY)                     # barrel
    T.cyl_z(RX, 2.5, 1.3, 0, 2, SOOT)                            # muzzle
    T.cyl_z(RX, 0.8, 0.8, RZ - 14, RZ + 3, "paint")               # recuperator under the barrel
    T.box(5, 9, 1, 4, RZ + 4, RZ + 9, STEEL)                     # breech
    T.box(3, 4, 1, 3, RZ - 2, RZ + 2, TEAM); T.box(10, 11, 1, 3, RZ - 2, RZ + 2, TEAM)
    write_vxt("gun75", H, (W / 2 * VS, 0, L / 2 * VS), T, (RX * VS, 0, RZ * VS), (0, 5 * VS, (AZ - L / 2) * VS),
              (RX * VS, 2.5 * VS, 0), (RX * VS, 2.5 * VS, 0), W / 2 * VS, L / 2 * VS)


# =========================================================================== M777 155 mm howitzer
def m777():
    random.seed(302)
    P = Paint("tan", 31)
    W, L = 24, 76
    H = VGrid(W, 14, L, P)
    AZ = 30
    wheel_x(H, 0, 3, 5, AZ, 5.0, 2.0); wheel_x(H, W - 3, W, 5, AZ, 5.0, 2.0)
    H.box(3, W - 3, 4, 6, AZ - 1, AZ + 1, STEEL)
    H.box(5, W - 5, 4, 11, AZ - 7, AZ + 6)                       # saddle / cradle mount (tall: the barrel clears the ground at high angle)
    H.box(4, W - 4, 0, 3, AZ - 14, AZ - 9, DGREY)                # front firing platform
    line3(H, (8.0, 6.0, AZ + 5), (3.0, 1.5, L - 4), 1.3, "paint")
    line3(H, (16.0, 6.0, AZ + 5), (21.0, 1.5, L - 4), 1.3, "paint")
    H.box(0, 6, 0, 4, L - 4, L - 1, SOOT); H.box(18, 24, 0, 4, L - 4, L - 1, SOOT)
    H.box(8, 16, 11, 12, AZ - 2, AZ + 2, TEAM)
    T = VGrid(20, 10, 64, P)
    RX, RZ = 10, 46
    T.box(6, 14, 0, 6, RZ - 10, RZ + 8)                          # cradle
    T.cyl_z(7, 4.5, 1.0, RZ - 24, RZ + 6, "paint"); T.cyl_z(13, 4.5, 1.0, RZ - 24, RZ + 6, "paint")   # recoil cylinders
    T.cyl_z(RX, 3, 1.35, 3, RZ + 10, DGREY)                      # 39-calibre barrel
    T.cyl_z(RX, 3, 2.1, 0, 4, SOOT)                              # muzzle brake
    T.box(7, 13, 1, 5, RZ + 6, RZ + 12, STEEL)                   # breech
    T.box(5, 6, 1, 4, RZ - 4, RZ + 2, TEAM); T.box(14, 15, 1, 4, RZ - 4, RZ + 2, TEAM)
    write_vxt("m777", H, (W / 2 * VS, 0, L / 2 * VS), T, (RX * VS, 0, RZ * VS), (0, 11 * VS, (AZ - L / 2) * VS),
              (RX * VS, 3 * VS, 0), (RX * VS, 3 * VS, 0), W / 2 * VS, L / 2 * VS)


# =========================================================================== mortars
def mortar(name, W, L, plate_r, tube_len, tube_r, seed):
    random.seed(seed)
    P = Solid(OD, RU2, 0.1)
    H = VGrid(W, 8, L, P)
    cx, cz = W / 2, L - plate_r - 1
    for z in range(L):
        for x in range(W):
            if (x + 0.5 - cx) ** 2 + (z + 0.5 - cz) ** 2 <= plate_r * plate_r:
                H.set(x, 0, z, DGREY)
    H.box(int(cx) - 1, int(cx) + 1, 1, 2, int(cz) - 1, int(cz) + 1, SOOT)       # ball socket
    th = math.radians(60)
    top = (cx, 1 + tube_len * 0.6 * math.sin(th), cz - tube_len * 0.6 * math.cos(th))
    line3(H, (0.6, 0, top[2] - 3.5), top, 0.6, "paint")                         # bipod legs
    line3(H, (W - 1.4, 0, top[2] - 3.5), top, 0.6, "paint")
    line3(H, (1.5, 1.6, top[2] - 2.8), (W - 2.5, 1.6, top[2] - 2.8), 0.5, STEEL)  # spread chain / crossbar
    H.box(int(cx) - 1, int(cx) + 1, int(top[1]) - 1, int(top[1]) + 1, int(top[2]) - 1, int(top[2]) + 1, STEEL)   # traverse mechanism
    H.box(int(cx) - 1, int(cx) + 1, 0, 1, 0, 1, TEAM)
    S = int(tube_r * 2) + 2
    T = VGrid(S, S, tube_len + 1, P)
    RX, RY, RZ = S / 2, S / 2, tube_len
    T.cyl_z(RX, RY, tube_r, 0, tube_len, "paint")
    T.cyl_z(RX, RY, tube_r + 0.4, tube_len - 1, tube_len + 1, SOOT)              # base cap
    T.cyl_z(RX, RY, tube_r + 0.3, 0, 1, DGREY)
    T.box(int(RX), int(RX) + 1, S - 1, S, tube_len // 2, tube_len // 2 + 2, TEAM)
    write_vxt(name, H, (cx * VS, 0, cz * VS), T, (RX * VS, RY * VS, RZ * VS), (0, 1.5 * VS, 0),
              (RX * VS, RY * VS, 0), (RX * VS, RY * VS, 0), W / 2 * VS, L / 2 * VS)


# =========================================================================== helicopters
def canopy(H, cx, z0, z1, y0, hgt, hw, frames=(), frame_v="paint"):
    """rounded glass bubble: elliptical cross-sections, a raked windscreen up front and a short taper at the back,
    with framing ribs at the given z (and along the sill)"""
    for z in range(z0, z1):
        t = (z - z0 + 0.5) / max(1, z1 - z0)
        rise = min(1.0, t / 0.38) ** 0.8
        tail = 1.0 - max(0.0, (t - 0.82) / 0.18) * 0.45
        h = hgt * rise * tail
        w = hw * (0.55 + 0.45 * min(1.0, t / 0.3)) * (1.0 - max(0.0, (t - 0.85) / 0.15) * 0.3)
        if h < 0.6:
            continue
        rib = z in frames
        for y in range(y0, y0 + int(math.ceil(h))):
            u = (y - y0 + 0.5) / h
            if u > 1.0:
                continue
            half = w * math.sqrt(max(0.0, 1.0 - u * u))
            for x in range(int(math.floor(cx - half)), int(math.ceil(cx + half))):
                if abs(x + 0.5 - cx) > half + 0.25:
                    continue
                edge = abs(x + 0.5 - cx) > half - 0.9 and u < 0.25
                H.set(x, y, z, frame_v if (rib or y == y0 or edge) else GLASS)
        # spine down the middle of the roof
        top = y0 + int(math.ceil(h)) - 1
        H.set(int(cx), top, z, frame_v if t > 0.3 else GLASS)


def rotor(nblades, R, chord, hub):
    N = 2 * R + 1
    P = Solid(DGREY, SOOT, 0.04)
    T = VGrid(N, 4, N, P)
    c = R
    h0, h1 = c - chord // 2, c - chord // 2 + chord
    T.box(0, N, 1, 2, h0, h1)                                   # blades along x
    if nblades == 4:
        T.box(h0, h1, 1, 2, 0, N)                               # and along z
    for x in list(range(0, 3)) + list(range(N - 3, N)):
        for z in range(h0, h1):
            T.set(x, 1, z, OD)
    if nblades == 4:
        for z in list(range(0, 3)) + list(range(N - 3, N)):
            for x in range(h0, h1):
                T.set(x, 1, z, OD)
    T.box(c - hub, c + hub + 1, 0, 3, c - hub, c + hub + 1, STEEL)   # hub
    T.box(c - 1, c + 2, 3, 4, c - 1, c + 2, SOOT)
    return T, (c * VS + 0.5 * VS, 0, c * VS + 0.5 * VS)


def apache():
    random.seed(401)
    P = Solid(OD, DGREY, 0.12)
    W, Hh, L = 44, 36, 124
    c = W // 2
    H = VGrid(W, Hh, L, P)
    MZ = 44
    # nose sensors (TADS / PNVS)
    H.ell(c + 0.5, 9, 4, 3.5, 3.5, 3.5, DGREY)
    H.box(c - 2, c + 3, 8, 11, 0, 1, GLASS)
    H.box(c - 1, c + 2, 13, 15, 3, 6, DGREY)
    # tandem cockpit: gunner in front, pilot raised behind
    for z in range(4, 34):
        hw = min(5.0, 2.0 + (z - 4) * 0.4)
        H.box(int(c + 0.5 - hw), int(c + 0.5 + hw), 5, 12, z, z + 1)
    canopy(H, c + 0.5, 5, 21, 12, 5.5, 4.2, frames=(12, 20))          # gunner (front, lower)
    canopy(H, c + 0.5, 17, 35, 12, 9.0, 4.6, frames=(25, 34))         # pilot (raised behind)
    # fuselage
    for z in range(30, 66):
        H.box(c - 5, c + 6, 5, 20, z, z + 1)
    H.box(c - 3, c + 4, 20, 24, 34, 58)                          # rotor / gearbox housing
    for s in (-1, 1):
        cx = c + 0.5 + s * 8
        H.cyl_z(cx, 18, 3.0, 34, 60, "paint")                    # engine nacelles
        H.cyl_z(cx, 18, 2.0, 60, 63, SOOT)                       # exhaust
        H.box(int(cx) - 1, int(cx) + 2, 18, 19, 32, 34, SOOT)    # intakes
    # stub wings, pylons, Hellfire racks (outer), Hydra pods (inner)
    H.box(2, W - 2, 13, 15, 38, 47)
    H.box(2, 5, 13, 15, 38, 47, TEAM); H.box(W - 5, W - 2, 13, 15, 38, 47, TEAM)
    for s in (-1, 1):
        xi, xo = c + 0.5 + s * 10, c + 0.5 + s * 16.5
        H.box(int(xi) - 1, int(xi) + 1, 10, 13, 40, 45, DGREY)
        H.cyl_z(xi, 7.5, 2.4, 35, 52, "paint"); H.cyl_z(xi, 7.5, 2.0, 34, 35, SOOT)
        H.box(int(xo) - 1, int(xo) + 1, 10, 13, 40, 45, DGREY)
        for dx in (-2, 1):
            for yy in (5, 8):
                H.box(int(xo) + dx, int(xo) + dx + 1 + 1, yy, yy + 2, 37, 50, "paint")
                H.box(int(xo) + dx, int(xo) + dx + 2, yy, yy + 2, 36, 37, SOOT)
    # M230 chain gun under the chin
    H.box(c - 2, c + 3, 2, 5, 21, 27, DGREY)
    H.cyl_z(c + 0.5, 3.5, 0.7, 10, 22, SOOT)
    # landing gear
    for s in (-1, 1):
        x = int(c + 0.5 + s * 9)
        line3(H, (c + 0.5 + s * 4, 6, 30), (x + 0.5, 2, 30), 0.6, STEEL)
        wheel_x(H, x - 1, x + 1, 2, 30, 2.0, 0.8)
    line3(H, (c + 0.5, 12, 104), (c + 0.5, 2, 107), 0.6, STEEL)
    wheel_x(H, c, c + 1, 1.5, 107, 1.6, 0.6)
    # tail boom
    for z in range(66, 112):
        t = (z - 66) / 46.0
        hw = 4.0 - 2.5 * t
        y0 = int(8 + 5 * t); y1 = int(19 - 3 * t)
        H.box(int(c + 0.5 - hw), int(c + 0.5 + hw), y0, y1, z, z + 1)
    H.box(c - 3, c + 4, 12, 18, 80, 86, TEAM)
    # fin, stabilator
    for y in range(14, 35):
        z0 = int(104 + (y - 14) * 0.45)
        H.box(c - 1, c + 1, y, y + 1, z0, min(z0 + 10, L))
    H.box(c - 12, c + 13, 11, 12, 110, 117)
    H.box(c - 2, c + 1, 29, 32, 111, 115, DGREY)                 # tail rotor gearbox (left side)
    H.box(c, c + 1, 24, 32, 103, 105, TEAM)
    H.box(c - 1, c + 1, 24, 29, MZ - 1, MZ + 1, STEEL)           # mast
    T, tpiv = rotor(4, 58, 4, 3)
    write_vxt("apache", H, ((c + 0.5) * VS, 0, (MZ + 0.5) * VS), T, tpiv, (0, 28 * VS, 0),
              ((c + 0.5) * VS, 3.5 * VS, 10 * VS), ((c - 2.4) * VS, 30.5 * VS, 113 * VS), 2.75, 7.75)


def cobra():
    random.seed(402)
    P = Solid(OD, RU1, 0.1)
    W, Hh, L = 28, 32, 112
    c = W // 2
    H = VGrid(W, Hh, L, P)
    MZ = 46
    for z in range(0, 10):                                       # pointed nose
        hw = 1.4 + z * 0.4
        H.box(int(c + 0.5 - hw), int(c + 0.5 + hw), 5, int(8 + z * 0.5), z, z + 1)
    H.ell(c + 0.5, 4, 6, 2.3, 2.2, 2.3, DGREY)                   # chin turret
    H.cyl_z(c + 0.5, 4, 0.8, 0, 6, SOOT)                         # M197 20 mm
    for z in range(10, 62):                                      # fuselage: a touch wider, rounded belly
        H.box(c - 4, c + 5, 6, 12, z, z + 1)
        H.box(c - 3, c + 4, 5, 6, z, z + 1)
    canopy(H, c + 0.5, 9, 25, 12, 5.5, 3.6, frames=(16, 24))          # front seat
    canopy(H, c + 0.5, 21, 40, 12, 8.5, 3.9, frames=(28, 39))         # rear seat, raised
    H.box(c - 3, c + 4, 12, 19, 39, 62)                          # engine "doghouse"
    H.box(c - 2, c + 3, 19, 20, 42, 58)
    H.box(c - 2, c + 3, 14, 18, 62, 64, SOOT)
    H.box(c - 4, c - 3, 13, 17, 40, 46, SOOT); H.box(c + 4, c + 5, 13, 17, 40, 46, SOOT)   # intakes
    H.box(1, W - 1, 9, 11, 40, 48)                               # stub wings
    H.box(1, 3, 9, 11, 40, 48, TEAM); H.box(W - 3, W - 1, 9, 11, 40, 48, TEAM)
    for s in (-1, 1):
        xi, xo = c + 0.5 + s * 6.5, c + 0.5 + s * 11
        H.box(int(xi) - 1, int(xi) + 1, 7, 9, 42, 46, DGREY)
        H.cyl_z(xi, 5, 2.0, 37, 51, "paint"); H.cyl_z(xi, 5, 1.6, 36, 37, SOOT)       # Hydra pod
        H.box(int(xo) - 1, int(xo) + 1, 7, 9, 42, 46, DGREY)
        for dx in (-2, 0):
            for yy in (3, 5):
                H.box(int(xo) + dx, int(xo) + dx + 2, yy, yy + 2, 38, 52, "paint")    # TOW tubes
                H.box(int(xo) + dx, int(xo) + dx + 2, yy, yy + 2, 37, 38, SOOT)
    for s in (-1, 1):                                            # skids
        x = c + 0.5 + s * 6
        line3(H, (x, 0.5, 20), (x, 0.5, 66), 0.6, DGREY)
        line3(H, (x, 0.5, 20), (x, 2.5, 17), 0.6, DGREY)
        for zz in (28, 56):
            line3(H, (x, 0.5, zz), (c + 0.5 + s * 3, 5.5, zz), 0.6, STEEL)
    for z in range(62, 104):                                     # tail boom
        t = (z - 62) / 42.0
        hw = 3.4 - 2.0 * t
        H.box(int(c + 0.5 - hw), int(c + 0.5 + hw), int(9 + 3 * t), int(15 - 1 * t), z, z + 1)
    H.box(c - 2, c + 3, 11, 15, 74, 79, TEAM)
    H.box(c - 8, c + 9, 11, 12, 84, 90)                          # elevators
    for y in range(12, 29):
        z0 = int(97 + (y - 12) * 0.4)
        H.box(c, c + 2, y, y + 1, z0, min(z0 + 8, L))
    H.box(c - 2, c + 1, 22, 26, 101, 105, DGREY)                 # tail rotor gearbox (left)
    H.box(c - 1, c + 1, 20, 24, MZ - 1, MZ + 1, STEEL)           # mast
    T, tpiv = rotor(2, 58, 6, 4)
    write_vxt("cobra", H, ((c + 0.5) * VS, 0, (MZ + 0.5) * VS), T, tpiv, (0, 24 * VS, 0),
              ((c + 0.5) * VS, 4 * VS, 0.0), ((c - 2.4) * VS, 24 * VS, 103 * VS), 1.75, 7.0)


gun75()
m777()
mortar("mortar60", 8, 12, 2.6, 9, 0.9, 501)
mortar("mortar120", 12, 18, 4.2, 15, 1.6, 502)
apache()
cobra()


# =========================================================================== anti-air
CONC, CONC2, CONCD, WHITE = 35, 36, 37, 38


def cyl_y(G, cx, cz, r, y0, y1, v):
    for y in range(y0, y1):
        for z in range(int(cz - r) - 1, int(cz + r) + 2):
            for x in range(int(cx - r) - 1, int(cx + r) + 2):
                if (x + 0.5 - cx) ** 2 + (z + 0.5 - cz) ** 2 <= r * r:
                    G.set(x, y, z, v)


def cyl_x(G, cy, cz, r, x0, x1, v):
    for x in range(x0, x1):
        for y in range(int(cy - r) - 1, int(cy + r) + 2):
            for z in range(int(cz - r) - 1, int(cz + r) + 2):
                if (y + 0.5 - cy) ** 2 + (z + 0.5 - cz) ** 2 <= r * r:
                    G.set(x, y, z, v)


def ciws():
    """Phalanx-style CIWS on a cast concrete stand. Turret = the whole elevating mount (gun, drum, radar dome),
    pivoting about its trunnion drum, so it tilts naturally."""
    random.seed(601)
    P = Solid(CONC, CONC2, 0.25)
    W, L = 24, 24
    H = VGrid(W, 18, L, P)
    H.box(0, W, 0, 8, 0, L)                                       # plinth
    H.box(1, W - 1, 8, 10, 1, L - 1)                              # chamfered top
    for x in range(0, W, 6):
        H.box(x, x + 1, 1, 7, 0, 1, CONCD); H.box(x, x + 1, 1, 7, L - 1, L, CONCD)   # form-work lines
    H.box(4, 8, 10, 11, 4, 8, CONCD); H.box(16, 20, 10, 11, 16, 20, CONCD)          # anchor bolts
    cyl_y(H, 12, 12, 5.0, 10, 13, DGREY)                          # base ring
    cyl_y(H, 12, 12, 3.6, 13, 17, STEEL)                          # pedestal up to the trunnion drum
    H.box(10, 14, 2, 6, 0, 1, TEAM)
    T = VGrid(14, 20, 34, Solid(WHITE, CONC, 0.05))
    RX, RY, RZ = 7, 5, 20
    cyl_x(T, RY, RZ, 4.0, 1, 13, DGREY)                           # trunnion drum
    T.ell(7, 12.5, 24, 5.0, 6.5, 6.0, "paint")                    # radar dome
    T.box(2, 12, 7, 9, 19, 29, "paint")                           # dome base
    T.box(4, 10, 2, 8, 9, 21, DGREY)                              # gun body
    T.box(3, 11, 0, 4, 18, 27, STEEL)                             # ammo drum
    T.cyl_z(RX, RY, 1.9, 0, 10, DGREY)                            # six-barrel cluster
    T.cyl_z(RX, RY, 2.2, 0, 2, SOOT)                              # muzzle clamp
    T.box(2, 3, 11, 14, 22, 26, TEAM); T.box(11, 12, 11, 14, 22, 26, TEAM)
    write_vxt("ciws", H, (W / 2 * VS, 0, L / 2 * VS), T, (RX * VS, RY * VS, RZ * VS), (0, (17 + 4) * VS, 0),
              (RX * VS, RY * VS, 0), (RX * VS, RY * VS, 0), W / 2 * VS, L / 2 * VS)


def zu23():
    """twin 23 mm autocannon on its towed mount: the guns + cradle elevate about the trunnion; seats on the base"""
    random.seed(602)
    P = Solid(OD, RU2, 0.15)
    W, L = 18, 36
    H = VGrid(W, 12, L, P)
    H.box(2, W - 2, 1, 3, 4, L - 4)                               # platform
    for (x, z) in ((1, 3), (W - 3, 3), (W // 2 - 1, L - 3)):
        H.box(x, x + 2, 0, 1, z, z + 2, DGREY)                    # levelling jacks
    wheel_x(H, 0, 2, 3, 18, 2.6, 1.0); wheel_x(H, W - 2, W, 3, 18, 2.6, 1.0)
    H.box(6, 12, 3, 6, 14, 22, "paint")                           # traversing base
    H.box(2, 6, 3, 6, 22, 26, "paint"); H.box(2, 6, 6, 10, 26, 27, "paint")          # gunner seats + backs
    H.box(12, 16, 3, 6, 22, 26, "paint"); H.box(12, 16, 6, 10, 26, 27, "paint")
    H.box(7, 11, 1, 2, 30, 31, TEAM)
    T = VGrid(16, 11, 44, P)
    RX, RY, RZ = 8, 4, 30
    T.box(3, 13, 1, 7, 24, 36)                                    # cradle / receivers
    for bx in (5.0, 11.0):
        T.cyl_z(bx, RY, 0.85, 0, 26, DGREY)                       # barrels
        T.cyl_z(bx, RY, 1.2, 0, 2, SOOT)                          # flash hiders
        T.box(int(bx) - 2, int(bx) + 1, 7, 10, 25, 32, DGREY)     # box magazines
    T.box(7, 9, 7, 10, 33, 36, GLASS)                             # sight
    T.box(3, 4, 2, 5, 28, 34, TEAM); T.box(12, 13, 2, 5, 28, 34, TEAM)
    write_vxt("zu23", H, (W / 2 * VS, 0, L / 2 * VS), T, (RX * VS, RY * VS, RZ * VS), (0, 9 * VS, (18 - L / 2) * VS),
              (5.0 * VS, RY * VS, 0), (11.0 * VS, RY * VS, 0), W / 2 * VS, L / 2 * VS)


def flak88():
    """88 mm flak on its cruciform carriage: barrel, recuperator and breech elevate about the trunnion"""
    random.seed(603)
    P = Solid(DGREY, OD, 0.2)
    W, L = 40, 40
    H = VGrid(W, 14, L, P)
    H.box(0, W, 0, 2, 18, 22); H.box(18, 22, 0, 2, 0, L)          # cruciform outriggers
    for (x, z) in ((0, 17), (W - 3, 17), (17, 0), (17, L - 3)):
        H.box(x, x + 3, 0, 1, z, z + 6 if z in (17,) else z + 3, STEEL)
    cyl_y(H, 20, 20, 5.0, 2, 5, "paint")                          # traverse ring
    cyl_y(H, 20, 20, 3.8, 5, 13, "paint")                         # pedestal
    H.box(15, 25, 4, 5, 13, 15, TEAM)
    T = VGrid(16, 13, 54, P)
    RX, RY, RZ = 8, 6, 38
    T.box(3, 13, 2, 10, 32, 46)                                   # cradle + trunnion blocks
    cyl_x(T, RY, RZ, 2.2, 1, 15, DGREY)
    T.cyl_z(RX, RY, 1.15, 0, 46, DGREY)                           # barrel
    T.cyl_z(RX, RY, 1.5, 0, 2, SOOT)
    T.cyl_z(RX, RY + 3.0, 0.9, 12, 44, "paint")                   # recuperator over the barrel
    T.box(4, 12, 3, 9, 46, 54, STEEL)                             # breech
    T.box(3, 4, 4, 8, 36, 44, TEAM); T.box(12, 13, 4, 8, 36, 44, TEAM)
    write_vxt("flak88", H, (W / 2 * VS, 0, L / 2 * VS), T, (RX * VS, RY * VS, RZ * VS), (0, 17 * VS, 0),
              (RX * VS, RY * VS, 0), (RX * VS, RY * VS, 0), W / 2 * VS, L / 2 * VS)


ciws()
zu23()
flak88()
