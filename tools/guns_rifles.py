# Long guns. Centimetres, origin on the bore line above the trigger, -z toward the muzzle.
import math
from kit import *


# ---------------------------------------------------------------- shared parts
def rail(g, hw, y, z0, z1, col, part=None):
    """picatinny: base strip plus a tooth every centimetre"""
    g.box(-hw, hw, y, y + 0.35, min(z0, z1), max(z0, z1), col, part=part)
    z = min(z0, z1) + 0.25
    while z + 0.5 <= max(z0, z1):
        g.box(-hw - 0.05, hw + 0.05, y + 0.35, y + 0.7, z, z + 0.5, col, part=part)
        z += 1.0


def post(g, z, ybase, line, col, ears=True, hood=False, part=None):
    g.box(-0.15, 0.15, ybase, line, z - 0.3, z + 0.3, col, part=part)
    if ears:
        for sx in (-1, 1): g.box(sx * 0.6, sx * 1.1, ybase, line + 0.75, z - 0.4, z + 0.4, col, part=part)
        g.box(-1.1, 1.1, ybase - 0.5, ybase, z - 0.6, z + 0.6, col, part=part)
    if hood:
        g.cyl("z", 0, line - 0.5, 1.6, z - 0.6, z + 0.6, col, part=part)
        g.sub("cyl", "z", 0, line - 0.5, 1.25, z - 1, z + 1, part=part)
        g.box(-0.15, 0.15, ybase, line, z - 0.3, z + 0.3, col, part=part)


def aperture(g, z, ybase, line, col, r=0.45, part=None):
    g.box(-1.3, 1.3, line - 1.5, line + 1.3, z - 0.3, z + 0.3, col, part=part)
    g.sub("cyl", "z", 0, line, r, z - 1, z + 1, part=part)
    if ybase < line - 1.5: g.box(-0.9, 0.9, ybase, line - 1.5, z - 0.8, z + 0.8, col, part=part)


def notch(g, z, ybase, line, col, hw=1.4, part=None):
    g.box(-hw, hw, ybase, line, z - 0.3, z + 0.3, col, part=part)
    g.sub("box", -0.5, 0.5, line - 0.6, line + 1, z - 1, z + 1, part=part)


def scope(g, z_eye, z_obj, ybase, line, r_tube, r_obj, col, mounts=None):
    L = z_eye - z_obj
    for zm in (mounts or (z_eye - L * 0.3, z_obj + L * 0.32)):
        g.box(-1.0, 1.0, ybase, line - r_tube + 0.2, zm - 0.6, zm + 0.6, BLK)
        g.cyl("z", 0, line, r_tube + 0.35, zm - 0.6, zm + 0.6, BLK)
    g.cyl("z", 0, line, r_tube, z_eye - 6, z_obj + 4.5, col)
    g.cyl("z", 0, line, r_obj, z_obj, z_obj + 5, col, r2=r_tube)   # objective bell
    g.cyl("z", 0, line, r_tube + 0.55, z_eye - 6, z_eye, col)       # eyepiece
    mid = (z_eye + z_obj) / 2
    g.cyl("y", 0, mid, 0.9, line + r_tube - 0.2, line + r_tube + 1.2, col)   # elevation turret
    g.cyl("x", line, mid, 0.9, r_tube - 0.2, r_tube + 1.2, col)              # windage turret
    g.sub("cyl", "z", 0, line, r_tube - 0.45, z_eye + 1, z_obj - 1)          # hollow: you look through it
    g.sub("cyl", "z", 0, line, r_obj - 0.5, z_obj - 1, z_obj + 0.2)
    g.sub("cyl", "z", 0, line, r_obj - 0.5, z_obj + 0.2, z_obj + 5.0, r2=r_tube - 0.45)   # the bell is hollowed as a cone, so its wall stays whole
    g.sub("cyl", "z", 0, line, r_tube + 0.1, z_eye - 3, z_eye + 1)


def dot_sight(g, z_back, z_front, ybase, line, col, r=1.9):
    g.box(-1.3, 1.3, ybase, line - r + 0.4, z_front + 0.5, z_back - 0.5, col)
    g.cyl("z", 0, line, r, z_front, z_back, col)
    g.sub("cyl", "z", 0, line, r - 0.45, z_front - 1, z_back + 1)
    g.box(-0.7, 0.7, line + r - 0.3, line + r + 0.7, (z_front + z_back) / 2 - 0.8, (z_front + z_back) / 2 + 0.8, col)
    g.cyl("x", line, (z_front + z_back) / 2, 0.7, r - 0.3, r + 0.7, col)


def curved_mag(g, top_y, z_front, depth, length, curve_deg, hw, col, rib=None, base=None):
    """magazine outline: starts at the mag well (top_y, z_front .. z_front+depth) and bends forward over its length"""
    n = 14
    A = math.radians(curve_deg)
    front, back = [], []
    for i in range(n + 1):
        s = length * i / n
        th = A * i / n
        # integrate the axis
        if i == 0: ay, az = top_y, z_front + depth / 2
        else:
            th0 = A * (i - 1) / n
            ay += -math.cos((th0 + th) / 2) * length / n
            az += -math.sin((th0 + th) / 2) * length / n
        ny, nz = math.sin(th), -math.cos(th)
        dd = depth / 2 * (1 + 0.08 * i / n)
        front.append((ay + ny * dd, az + nz * dd)); back.append((ay - ny * dd, az - nz * dd))
    pts = front + list(reversed(back))
    g.side(pts, -hw, hw, col)
    if rib:
        for i in range(2, n - 1, 3):
            y, z = (front[i][0] + back[i][0]) / 2, (front[i][1] + back[i][1]) / 2
            g.box(-hw - 0.15, hw + 0.15, y - 0.25, y + 0.25, z - depth * 0.3, z + depth * 0.3, rib, rot=("x", A * i / n), pivot=(0, y, z))
    if base:
        y, z = (front[-1][0] + back[-1][0]) / 2, (front[-1][1] + back[-1][1]) / 2
        g.box(-hw - 0.2, hw + 0.2, y - 0.6, y + 0.3, z - depth * 0.6, z + depth * 0.6, base, rot=("x", A), pivot=(0, y, z))


def pistol_grip(g, top_y, bot_y, zf, zb, shear, col, hw=1.4, grooves=False):
    d = top_y - bot_y
    pts = [(top_y, zf), (bot_y + 0.6, zf + (d - 0.6) * shear), (bot_y, zf + d * shear + 0.6), (bot_y, zb + d * shear - 0.3), (bot_y + 0.5, zb + d * shear + 0.2), (top_y, zb)]
    g.side(pts, -hw, hw, col)
    if grooves:
        for k in range(3):
            y = top_y - 2.5 - k * 2.3
            g.sub("cyl", "x", y, zf + (top_y - y) * shear - 0.25, 0.55, -2, 2)


def trigger_guard(g, ytop, ybot, zf, zb, col, hw=0.5):
    g.side([(ytop, zf), (ybot + 0.6, zf), (ybot, zf + 0.6), (ybot, zb), (ytop, zb)], -hw, hw, col)
    g.sub("side", [(ytop - 0.1, zf + 0.5), (ybot + 0.5, zf + 0.5), (ybot + 0.5, zb - 0.5), (ytop - 0.1, zb - 0.5)], -2, 2)
    g.side([(ytop, -0.2), (ybot + 1.3, 0.1), (ybot + 1.3, 0.6), (ytop, 0.5)], -0.28, 0.28, STEEL)   # trigger


# ---------------------------------------------------------------- AR-15 family: M4A1, M110 SASS (real proportions)
# M4A1: 7.1" upper, 14.5" barrel, 83.8 cm overall (stock out), sights 6.6 cm over the bore, 36.8 cm sight radius.
def ar(name, sass=False):
    g = Gun(name)
    k = 1.2 if sass else 1.0                       # AR-10 receivers are bigger in every direction
    line = 6.5 if not sass else 6.4
    uf, ur = -11.7 * k, 6.3 * k                    # upper receiver front / rear
    # upper: flat-top, rail, forward assist, shell deflector, open ejection port (carrier visible)
    g.side([(-0.9, uf), (2.4, uf), (2.4, ur), (0.6, ur), (-0.9, ur - 0.8)], -1.2 * k, 1.2 * k, BLK)
    rail(g, 1.05, 2.4, uf + 0.3, ur - 0.3, BLK)
    g.sub("box", 0.7, 2.0, -0.5, 1.4, -6.0 * k, 0.4 * k)                             # ejection port
    g.box(1.25 * k, 1.42 * k, -1.7, -0.6, -6.0 * k, 0.4 * k, GRY)                    # dust cover hanging open
    g.side([(0.6, 0.8 * k), (2.0, 1.2 * k), (2.0, 2.2 * k), (0.6, 2.4 * k)], 1.1 * k, 1.75 * k, BLK)   # case deflector
    g.cyl("z", 1.55 * k, 1.0, 0.65, 2.6 * k, 5.4 * k, BLK); g.cyl("z", 1.55 * k, 1.0, 0.8, 5.4 * k, 6.0 * k, BLK)   # forward assist
    # lower: mag well, trigger guard, buffer tower, bolt catch, mag release
    g.side([(-0.9, uf + 1.8), (-0.9, ur), (-2.4, ur), (-3.8, ur - 1.4), (-3.9, 3.2), (-5.4, 3.0), (-5.4, -1.8), (-7.0, -1.8), (-7.4, -2.4), (-7.4, -9.6 * k), (-6.6, uf + 1.8)], -1.2 * k, 1.2 * k, BLK)
    g.side([(-6.4, -9.8 * k), (-7.5, -9.8 * k), (-7.5, -1.7), (-6.4, -1.7)], -1.5 * k, 1.5 * k, BLK)   # flared mouth
    g.sub("side", [(-1.0, -9.3 * k), (-8.0, -9.3 * k), (-8.0, -2.3), (-1.0, -2.3)], -1.12 * k, 1.12 * k)
    g.side([(-1.2, -2.6), (-1.4, -1.0), (-2.6, -1.0), (-2.4, -2.6)], -1.55 * k, -1.2 * k, BLK)   # bolt catch paddle (left)
    g.cyl("x", -3.3, -1.0, 0.45, 1.2 * k, 1.6 * k, BLK)                              # mag release (right)
    trigger_guard(g, -5.4, -6.3, -1.8, 3.0, BLK, hw=0.5)
    pistol_grip(g, -3.8, -14.6, 2.6, 6.4, 0.42, POLY, 1.4, grooves=False)
    g.sub("cyl", "x", -6.4, 2.6 + 2.6 * 0.42 - 0.2, 0.55, -2, 2)                    # A2 finger groove
    g.cyl("z", 0, -0.3, 1.45, ur, ur + 17.5, BLK)                                    # receiver extension (buffer tube)
    g.cyl("z", 0, -0.3, 1.7, ur, ur + 0.8, BLK)                                      # castle nut
    if sass:
        g.side([(2.6, ur + 6), (2.6, ur + 22), (2.2, ur + 26), (-11.0, ur + 26), (-11.0, ur + 23), (-3.2, ur + 14), (-3.2, ur + 6)], -2.0, 2.0, TAN)
        g.sub("side", [(-2.8, ur + 13), (-9.5, ur + 22.6), (-9.5, ur + 18.6), (-2.8, ur + 10.5)], -3, 3)
        g.box(-2.1, 2.1, -11.2, 2.8, ur + 25.6, ur + 26.8, RUBBER)
    else:
        # M4 six-position stock (third notch): slider over the tube, sloping underside, ribbed butt
        st0, st1 = 17.5, 31.0
        g.side([(1.75, st0), (2.0, st1 - 1.8), (1.3, st1), (-10.6, st1), (-10.6, st1 - 1.6), (-3.4, st0 + 6.5), (-2.3, st0)], -1.85, 1.85, POLY)
        g.sub("side", [(-2.6, st0 + 7.6), (-8.6, st1 - 2.0), (-8.6, st1 - 5.0), (-2.6, st0 + 4.4)], -3, 3)
        g.sub("cyl", "z", 0, -0.3, 1.3, st0 - 1, st0 + 7.5)
        g.box(-1.95, 1.95, -10.8, 1.5, st1, st1 + 1.0, RUBBER)
        g.box(-0.9, 0.9, -2.2, -1.2, st0 + 0.5, st0 + 4.5, POLY)                      # adjustment lever
    bnut = uf
    muzzle = bnut - (47.0 if sass else 34.6)                                         # barrel exits the barrel nut
    hider = 4.6 if not sass else 4.0
    g.cyl("z", 0, 0, 0.95 if not sass else 1.15, bnut, muzzle + hider, BLK)
    g.cyl("z", 0, 0, 1.1 if not sass else 1.3, muzzle + hider, muzzle, BLK)        # A2 bird-cage flash hider
    for kk in range(5): g.sub("box", -0.22, 0.22, 0.55, 1.5, muzzle + 0.5 + kk * 0.65, muzzle + 0.85 + kk * 0.65, rot=("z", -1.0 + kk * 0.5))
    g.sub("cyl", "z", 0, 0, 0.32, muzzle - 1, muzzle + 3)
    if not sass:
        g.cyl("z", 0, 0, 3.0, bnut, bnut - 0.9, BLK)                                 # delta ring
        g.cyl("z", 0, -0.25, 2.65, bnut - 0.9, -29.4, POLY, segs=48)                # M4 handguard (round, double heat shield)
        for kk in range(6):
            z = -14.4 - kk * 2.5
            for a in (0.6, 0.0, -0.6):
                g.sub("box", -0.28, 0.28, 2.0, 3.0, z, z + 0.9, rot=("z", a), pivot=(0, -0.25, 0))
        g.cyl("z", 0, -0.25, 2.75, -29.4, -30.2, BLK)                               # handguard cap
        # A2 front sight base: clamp on the barrel, A-frame up to the post, sling swivel and bayonet lug below
        g.side([(1.0, -30.3), (4.0, -30.9), (4.0, -32.5), (1.0, -33.0), (-1.3, -33.0), (-1.3, -30.3)], -0.95, 0.95, BLK)
        g.sub("box", -2, 2, 1.6, 3.5, -31.4, -32.1)                                  # the A-frame's window
        g.box(-0.55, 0.55, -2.9, -1.3, -32.7, -30.6, BLK)                             # bayonet lug
        g.cyl("x", -2.0, -31.6, 0.75, -0.35, 0.35, BLK); g.sub("cyl", "x", -2.0, -31.6, 0.45, -1, 1)   # swivel
        post(g, -31.7, 4.0, line, BLK)
        # flip-up rear sight at the back of the rail
        g.box(-1.3, 1.3, 3.1, 3.9, 3.4, 5.8, BLK)
        aperture(g, 4.6, 3.9, line, BLK)
        rear_z, eye, front_z = 4.6, 8.0, -31.7
    else:
        g.section([(-2.0, -2.6), (2.0, -2.6), (2.35, -1.4), (2.35, 2.4), (2.0, 2.8), (-2.0, 2.8), (-2.35, 2.4), (-2.35, -1.4)], bnut, -52.0, TAN)   # free-float rail
        rail(g, 1.05, 2.8, bnut, -52.0, TAN)
        for kk in range(10):
            z = bnut - 3.0 - kk * 3.4
            g.sub("box", -3, 3, -0.7, 0.7, z, z + 1.8)
        scope(g, 7.0, -26.0, 3.6, line, 1.5, 2.6, BLK)
        rear_z, eye, front_z = 7.0, 7.0, -40.0
    # bolt carrier seen through the open port (it slams back on every shot, stays back on an empty mag)
    g.part = "extra"
    g.box(-0.85, 0.95 * k, -0.7, 1.3, -6.6 * k, 3.0 * k, STEEL)
    g.box(-0.4, 0.4, 1.3, 2.0, -5.0 * k, -1.6 * k, GRY)
    g.cyl("z", 0.6, 0.2, 0.45, -7.2 * k, -6.4 * k, BRASS)                            # the round on the bolt face
    g.part = "bolt"
    g.side([(1.6, ur - 0.2), (2.35, ur - 0.2), (2.35, ur + 1.6), (1.6, ur + 1.6)], -0.6, 0.6, BLK)   # charging handle
    g.box(-2.0, 2.0, 1.6, 2.35, ur + 0.9, ur + 1.6, BLK)
    g.part = "mag"
    if sass: curved_mag(g, -0.9, -9.1 * k, 6.6, 19.5, 3, 1.3, BLK, rib=BLK, base=BLK)
    else: curved_mag(g, -0.9, -9.1, 6.4, 19.2, 12, 1.1, GUNM, rib=GUNM, base=BLK)
    g.meta = dict(line=line, rear_z=rear_z, eye=eye, sight="scope" if sass else "iron", front_z=front_z, style="mag", anim="ar", hold_open=True,
                  cycle="carrier", carrier_axis=[0, 0, 1], carrier_travel=6.5 * k, extra_pivot=[0, 0, 0], catch=[-1.5, -1.8, -1.6],
                  eject=[1.7 * k, 0.6, -2.6 * k], eject_dir=[1.0, 0.35, -0.25], eject_kind="rifle",
                  grip_r=[0, -8.5, 4.6], grip_l=[0, -3.0, -22.0], mag_pivot=[0, -0.9, -5.9 * k], bolt_pivot=[0, 0, 0], bolt_axis=[0, 0, 1],
                  bolt_travel=7.0, bolt_hand=[0, 2.0, ur + 1.2], muzzle=[0, 0, muzzle - 0.5])
    return g


# ---------------------------------------------------------------- FN SCAR-L
def scar():
    g = Gun("scar")
    line = 7.25
    g.section([(-1.6, -1.2), (1.6, -1.2), (1.7, 0.0), (1.7, 2.6), (1.5, 3.0), (-1.5, 3.0), (-1.7, 2.6), (-1.7, 0.0)], -26.0, 12.0, TAN)   # monolithic upper
    rail(g, 1.05, 3.0, -26.0, 11.5, TAN)
    g.sub("box", -2, -1.4, 0.3, 1.5, -12.0, 2.0)                                    # charging slot (left)
    g.side([(-1.2, -26.0), (-1.2, -14.0), (-2.4, -14.0), (-2.4, -24.0), (-2.0, -26.0)], -1.8, 1.8, TAN)
    for k in range(4): g.sub("box", -2, 2, -2.0, -1.3, -24.5 + k * 2.5, -23.5 + k * 2.5)
    g.side([(-1.2, -10.0), (-1.2, 9.0), (-4.0, 9.0), (-4.4, 4.0), (-4.4, -1.2), (-7.2, -1.4), (-7.4, -10.0)], -1.3, 1.3, TAN)   # lower
    g.sub("side", [(-1.3, -9.2), (-8.0, -9.2), (-8.0, -2.4), (-1.3, -2.4)], -1.15, 1.15)
    trigger_guard(g, -3.4, -6.4, -1.2, 4.2, TAN)
    pistol_grip(g, -4.0, -15.4, 3.3, 7.2, 0.38, BLK, 1.45, grooves=True)
    g.cyl("z", 0, 0, 0.95, -26.0, -41.0, BLK)
    g.cyl("z", 0, 0, 1.2, -41.0, -45.5, BLK)
    for k in range(3): g.sub("box", -0.25, 0.25, 0.6, 1.4, -44.5 + k * 1.2, -44.0 + k * 1.2, rot=("z", k * 1.0))
    g.sub("cyl", "z", 0, 0, 0.32, -46, -43)
    # folding stock with cheek riser
    g.side([(2.6, 9.0), (2.6, 28.0), (2.2, 36.0), (-10.0, 36.0), (-10.0, 33.0), (-3.0, 26.0), (-3.0, 9.0)], -1.9, 1.9, TAN)
    g.sub("side", [(-2.6, 24.0), (-8.6, 32.5), (-8.6, 28.0), (-2.6, 20.0)], -3, 3)
    g.box(-1.9, 1.9, 2.6, 3.4, 16.0, 27.0, BLK)
    g.box(-2.0, 2.0, -10.2, 2.4, 35.6, 36.6, RUBBER)
    # folding sights on the rail
    g.box(-1.1, 1.1, 3.7, 4.6, -25.0, -22.8, BLK); post(g, -23.9, 4.6, line, BLK)
    g.box(-1.3, 1.3, 3.7, 4.6, 8.0, 10.4, BLK); aperture(g, 9.2, 4.6, line, BLK)
    g.part = "bolt"
    g.side([(0.2, -9.5), (1.3, -9.5), (1.3, -7.5), (0.2, -7.5)], -3.4, -1.6, BLK)    # reciprocating handle (left)
    g.part = "mag"
    curved_mag(g, -1.5, -8.9, 6.0, 21.0, 12, 1.12, BLK, rib=BLK, base=BLK)
    g.meta = dict(line=line, rear_z=9.2, eye=9, sight="iron", front_z=-23.9, style="mag",
                  grip_r=[0, -9.5, 5.6], grip_l=[0, -3.0, -20.0], mag_pivot=[0, -1.5, -5.9], bolt_pivot=[0, 0, 0], bolt_axis=[0, 0, 1],
                  bolt_travel=8.0, bolt_hand=[-2.6, 0.8, -8.5], muzzle=[0, 0, -46.0])
    return g


# ---------------------------------------------------------------- H&K G36C (carry handle + red dot)
def g36c():
    g = Gun("g36c")
    line = 13.0
    g.side([(-1.0, -22.0), (3.4, -22.0), (3.4, 12.0), (-1.0, 12.0)], -1.6, 1.6, POLY)
    g.side([(3.4, -13.0), (11.0, -11.0), (11.0, 7.0), (3.4, 9.0), (3.4, 5.5), (8.6, 4.4), (8.6, -9.0), (3.4, -9.5)], -1.3, 1.3, POLY)   # carry handle
    notch(g, 4.5, 11.0, 12.0, BLK, hw=1.0); post(g, -6.0, 11.0, 12.0, BLK)       # backup irons on the carry handle
    g.side([(-1.0, -9.5), (-1.0, 12.0), (-4.2, 12.0), (-4.2, -1.0), (-7.0, -1.2), (-7.2, -9.5)], -1.4, 1.4, POLY)
    g.sub("side", [(-1.1, -9.0), (-8.0, -9.0), (-8.0, -2.4), (-1.1, -2.4)], -1.15, 1.15)
    trigger_guard(g, -4.2, -7.2, -1.2, 4.6, POLY, hw=0.6)
    pistol_grip(g, -4.2, -15.0, 3.2, 7.4, 0.32, POLY, 1.5)
    g.section([(-2.2, -3.6), (2.2, -3.6), (2.4, -1.0), (2.4, 0.6), (-2.4, 0.6), (-2.4, -1.0)], -12.0, -26.0, POLY)   # handguard
    for k in range(4): g.sub("box", -3, 3, -2.4, -1.6, -14.0 - k * 3, -12.8 - k * 3)
    g.cyl("z", 0, 0, 0.95, -22.0, -37.0, BLK)
    g.cyl("z", 0, 0, 1.25, -37.0, -41.0, BLK); g.sub("cyl", "z", 0, 0, 0.32, -42, -39)
    # skeleton folding stock
    g.side([(2.0, 12.0), (2.0, 34.0), (-10.0, 34.0), (-10.0, 31.0), (-1.5, 31.0), (-1.5, 15.0), (-6.0, 22.0), (-6.0, 25.0), (-3.0, 25.0), (-3.0, 12.0)], -1.5, 1.5, POLY)
    g.sub("side", [(1.0, 15.0), (1.0, 30.0), (-8.5, 30.0), (-8.5, 28.0), (-0.5, 28.0), (-0.5, 15.0)], -3, 3)
    g.part = "bolt"
    g.side([(7.0, 1.5), (8.5, 1.5), (8.5, 4.0), (7.0, 4.0)], -0.6, 0.6, BLK)        # handle-mounted charger
    g.part = "mag"
    curved_mag(g, -1.5, -8.6, 6.0, 22.0, 13, 1.12, POLY, base=POLY)
    for k in range(3): g.paint("box", -1.13, -1.0, -4 - k * 5, -2 - k * 5, -12, -1, col=GUNM)   # translucent window look
    g.meta = dict(line=12.0, rear_z=4.5, front_z=-6.0, eye=13, sight="iron", style="mag",
                  grip_r=[0, -9.2, 5.6], grip_l=[0, -2.6, -19.0], mag_pivot=[0, -1.5, -5.6], bolt_pivot=[0, 0, 0], bolt_axis=[0, 0, 1],
                  bolt_travel=6.0, bolt_hand=[0, 7.8, 2.8], muzzle=[0, 0, -41.5])
    return g


# ---------------------------------------------------------------- Kalashnikov family (real proportions)
# AK-74M / AKM: 24.5 cm stamped receiver, 41.5 cm barrel, front sight block at the muzzle, 37.8 cm sight radius.
def ak(name, kind):
    g = Gun(name)
    svd = kind == "svd"; saiga = kind == "saiga"
    line = 4.25 if not svd else 6.0
    fur = {"ak74": PLUM, "akm": WOOD, "saiga": POLY, "svd": WOOD}[kind]
    rf, rr = (-15.5, 9.0) if not svd else (-17.5, 11.0)                              # receiver front / rear
    if saiga: rf, rr = -16.5, 10.0
    # stamped receiver: flat sides with the rivets, rounded dust cover (ribbed on the 74M), recoil-spring button at the back
    g.side([(-4.3, rf), (1.0, rf), (1.0, rr), (-1.6, rr), (-4.3, rr - 3.0)], -1.3, 1.3, BLK)
    g.box(-1.42, 1.42, -4.5, -4.0, rf + 0.5, rr - 3.0, BLK)                          # bottom rails
    for zz in (rf + 2.0, rf + 2.65, rr - 4.0, rr - 2.4):                                  # rivet heads on both sides
        g.cyl("x", -3.2, zz, 0.28, -1.45, -1.25, GRY); g.cyl("x", -3.2, zz, 0.28, 1.25, 1.45, GRY)
    g.cyl("z", 0, 0.9, 1.35, rf + 5.5, rr - 0.2, BLK, segs=40)                       # dust cover
    g.box(-1.35, 1.35, -0.4, 0.9, rf + 5.5, rr - 0.2, BLK)
    if kind == "ak74":
        for zz in range(int(rf + 7), int(rr - 1), 2): g.paint("box", -1.5, 1.5, 1.9, 2.4, zz, zz + 0.5, col=GRY)
    g.cyl("z", 0, 0.4, 0.55, rr - 0.2, rr + 0.5, STEEL)
    g.sub("box", 1.0, 2.0, -0.6, 0.8, rf + 8.0, rf + 14.0)                           # ejection port (right)
    g.side([(-0.2, rf + 14.0), (0.9, rf + 13.5), (0.9, rr - 1.0), (-0.2, rr - 1.0)], 1.3, 1.6, BLK)   # safety lever
    g.sub("box", -1.15, 1.15, -4.8, -1.8, rf + 3.0, rf + 10.5)                       # mag well
    # front trunnion + rear sight block with the tangent leaf (the notch is at the leaf's back end)
    g.side([(-1.2, rf), (2.0, rf), (2.0, rf + 5.5), (-1.2, rf + 5.5)], -1.35, 1.35, BLK)
    if not svd:
        g.side([(2.0, rf - 1.0), (2.9, rf - 0.6), (2.9, rf + 4.8), (2.0, rf + 5.5)], -1.15, 1.15, BLK)   # rear sight base
        g.side([(2.9, rf - 0.4), (3.5, rf - 0.4), (line, rf + 4.0), (line, rf + 4.8), (2.9, rf + 4.8)], -0.9, 0.9, BLK)   # tangent leaf
        g.box(-1.1, 1.1, 2.9, 3.6, rf + 1.0, rf + 2.0, BLK)                              # range slider
        g.sub("box", -0.5, 0.5, line - 0.7, line + 1, rf - 1.0, rf + 4.05)              # the sight channel down the leaf
        notch(g, rf + 4.4, 2.9, line, BLK, hw=0.9)
    L = (-55.0 if not saiga else -58.0) if not svd else -76.0
    g.cyl("z", 0, 0, 0.9 if not saiga else 1.15, rf, L, BLK)
    # handguards, gas tube, gas block, front sight block with the hooded post
    gb = L + 17.0 if not svd else L + 22.0
    if svd:
        g.side([(-1.7, rf - 0.5), (2.2, rf - 0.5), (2.2, gb + 3.5), (-1.7, gb + 3.5)], -1.8, 1.8, WOOD)
        for kk in range(6): g.sub("box", -2, 2, 0.6, 1.6, rf - 3.0 - kk * 4.0, rf - 1.6 - kk * 4.0)
        g.cyl("z", 0, 2.8, 1.1, rf, gb, BLK)
    else:
        g.side([(-1.1, rf - 0.5), (-3.6, rf - 1.5), (-3.8, rf - 6.0), (-3.6, gb + 6.0), (-1.1, gb + 4.5)], -1.85, 1.85, fur)   # lower handguard
        g.cyl("z", 0, 2.55, 1.3, rf - 0.6, gb + 5.0, fur, segs=40)                    # upper handguard over the gas tube
        g.cyl("z", 0, 2.55, 0.95, gb + 5.0, gb + 1.0, BLK)
        if kind == "ak74":
            for kk in range(3): g.sub("box", -2.2, 2.2, -3.0, -2.4, rf - 4.0 - kk * 3.5, rf - 2.8 - kk * 3.5)
        if kind == "akm":
            g.sub("box", -2.2, -1.7, -3.0, -1.6, rf - 9.0, rf - 4.0); g.sub("box", 1.7, 2.2, -3.0, -1.6, rf - 9.0, rf - 4.0)   # finger swells
    g.side([(-1.1, gb + 1.0), (3.5, gb + 0.6), (3.5, gb - 1.6), (-1.1, gb - 2.0)], -1.0, 1.0, BLK)   # gas block
    fsb = L + 3.0
    fh = 2.5 if not svd else 3.4
    g.side([(-1.3, fsb + 1.6), (fh, fsb + 1.2), (fh, fsb - 1.2), (-1.3, fsb - 1.6)], -0.95, 0.95, BLK)
    if not svd: post(g, fsb, fh, line, BLK, ears=False, hood=True)
    else: g.box(-0.15, 0.15, 3.4, 5.0, fsb - 0.3, fsb + 0.3, BLK)
    if kind == "ak74":
        g.cyl("z", 0, 0, 1.2, L, L - 8.0, BLK)                                       # the AK-74 two-chamber brake
        g.sub("box", -2, 2, -0.35, 0.35, L - 6.2, L - 3.6)
        for kk in range(3): g.sub("cyl", "x", 0.8, L - 1.0 - kk * 0.9, 0.3, -2, 2)
        g.sub("cyl", "z", 0, 0, 0.45, L - 9, L + 1)
        muzzle = L - 8.0
    elif kind == "akm":
        g.cyl("z", 0, 0, 1.0, L, L - 3.0, BLK)                                       # slant compensator: cut lower-right
        g.sub("box", 0.0, 2.0, -2.0, 0.0, L - 3.5, L - 2.0, rot=("z", 0.5))
        g.sub("cyl", "z", 0, 0, 0.42, L - 4, L + 1)
        muzzle = L - 3.0
    elif saiga:
        g.cyl("z", 0, 0, 1.4, L, L - 2.0, BLK); g.sub("cyl", "z", 0, 0, 0.95, L - 3, L + 1)
        muzzle = L - 2.0
    else:
        g.cyl("z", 0, 0, 1.15, L, L - 8.0, BLK)                                      # SVD flash hider (five slots)
        for kk in range(5): g.sub("box", -0.22, 0.22, -2, 2, L - 1.0 - kk * 1.3, L - 0.4 - kk * 1.3, rot=("z", kk * 1.2566))
        g.sub("cyl", "z", 0, 0, 0.42, L - 9, L + 1)
        muzzle = L - 8.0
    if svd:
        g.box(-2.0, -1.35, -0.6, 1.2, rr - 14.0, rr - 3.0, BLK)                       # side rail for the PSO-1 (left)
        g.side([(1.2, rr - 13.0), (line - 1.0, rr - 12.0), (line - 1.0, rr - 4.0), (1.2, rr - 3.5)], -2.0, -0.9, BLK)   # side mount
        g.box(-1.0, 1.0, line - 1.6, line - 0.9, rr - 12.0, rr - 4.0, BLK)             # saddle under the tube
        scope(g, rr - 2.0, rr - 26.0, line - 1.6, line, 1.25, 2.0, BLK, mounts=(rr - 10.5, rr - 5.5))
        g.cyl("z", 0, line, 2.0, rr - 31.0, rr - 26.0, BLK)                          # sunshade
        g.sub("cyl", "z", 0, line, 1.6, rr - 32, rr - 25.9)
        g.cyl("z", 0, line, 1.55, rr - 2.0, rr + 1.5, RUBBER, segs=40)               # rubber eyecup
        g.sub("cyl", "z", 0, line, 1.1, rr - 3, rr + 2)
    trigger_guard(g, -4.3, -6.9, rf + 10.8, rf + 17.5, BLK, hw=0.5)
    pistol_grip(g, -4.3, -14.8, rf + 17.6, rf + 21.6, 0.36, fur if not svd else WOOD, 1.35, grooves=kind == "ak74")
    # stocks
    if svd:
        g.side([(1.6, rr), (3.0, rr + 30.0), (-12.0, rr + 31.0), (-11.6, rr + 28.0), (-4.3, rr)], -1.8, 1.8, WOOD)
        g.sub("side", [(-0.6, rr + 4.0), (1.0, rr + 24.0), (-7.6, rr + 24.0), (-3.4, rr + 4.0)], -3, 3)   # skeleton thumbhole
        g.box(-1.8, 1.8, 2.4, 4.4, rr + 7.0, rr + 19.0, WOOD)                           # cheek rest
        g.box(-1.9, 1.9, -12.2, 3.0, rr + 30.0, rr + 31.2, RUBBER)
    elif saiga:
        g.side([(1.2, rr), (2.0, rr + 24.0), (-11.0, rr + 24.0), (-11.0, rr + 21.0), (-4.3, rr)], -1.8, 1.8, POLY)
        g.sub("side", [(0.2, rr + 3.0), (0.8, rr + 19.5), (-8.4, rr + 19.5), (-3.4, rr + 3.0)], -3, 3)
    else:
        top = 1.3 if kind == "ak74" else 1.0
        g.side([(top, rr), (1.7, rr + 23.8), (-12.0, rr + 23.8), (-12.2, rr + 21.5), (-4.3, rr + 2.0), (-4.3, rr)], -1.9, 1.9, fur)
        g.box(-2.0, 2.0, -12.2, 1.8, rr + 23.4, rr + 24.6, BLK if kind == "ak74" else STEEL)   # butt plate
        if kind == "ak74": g.side([(-0.4, rr + 1.0), (0.8, rr + 1.0), (0.8, rr + 3.0), (-0.4, rr + 3.0)], -2.2, -1.85, BLK)   # folding hinge
    g.part = "bolt"                                                                     # bolt carrier handle (reciprocates)
    g.side([(-0.3, rr - 6.0), (0.7, rr - 6.0), (0.7, rr - 3.0), (-0.3, rr - 3.0)], 1.3, 3.0, STEEL)
    g.cyl("x", 0.2, rr - 3.4, 0.62, 2.2, 3.4, STEEL)
    g.box(0.9, 1.3, -0.5, 0.8, rf + 8.0, rr - 3.0, STEEL)                               # carrier side seen in the port
    g.part = "mag"
    if saiga: curved_mag(g, -4.3, rf + 3.2, 7.2, 14.0, 0, 1.65, POLY, base=POLY)
    elif svd: curved_mag(g, -4.3, rf + 3.2, 6.6, 12.0, 6, 1.1, BLK, base=BLK)
    else: curved_mag(g, -4.3, rf + 3.2, 6.6, 21.0, 34, 1.15, PLUM if kind == "ak74" else GUNM, rib=PLUM if kind == "ak74" else GUNM, base=BLK)
    g.meta = dict(line=line, rear_z=rf + 4.4 if not svd else rr - 2.0, eye=26 if not svd else 7, sight="iron" if not svd else "scope", front_z=fsb,
                  style="mag", anim="ak", hold_open=False, cycle="bolt",
                  eject=[1.6, 0.3, rf + 11.0], eject_dir=[1.0, 0.55, 0.15], eject_kind="rifle" if not saiga else "shell",
                  grip_r=[0, -8.6, rf + 21.0], grip_l=[0, -2.4, rf - 8.0], mag_pivot=[0, -4.3, rf + 6.5],
                  bolt_pivot=[0, 0, 0], bolt_axis=[0, 0, 1], bolt_travel=9.0, bolt_hand=[2.8, 0.2, rr - 3.6], muzzle=[0, 0, muzzle - 0.5])
    return g


# ---------------------------------------------------------------- H&K MP5A3
def mp5():
    g = Gun("mp5")
    line = 5.0
    g.cyl("z", 0, 0, 2.1, -21.0, 13.0, BLK, segs=48)                               # receiver tube
    g.side([(-2.1, -12.0), (-4.3, -12.0), (-4.3, 13.0), (-1.0, 13.0)], -1.4, 1.4, BLK)
    g.sub("box", -1.15, 1.15, -6, -1.5, -9.5, -3.3)
    g.cyl("z", 0, 1.4, 1.2, -21.0, -30.0, BLK)                                      # cocking tube
    g.side([(-0.4, -12.0), (-3.6, -13.0), (-3.6, -28.0), (-0.6, -29.0)], -2.2, 2.2, POLY)   # tropical handguard
    for k in range(4): g.sub("box", -3, 3, -3.2, -2.4, -15.5 - k * 3.2, -14.3 - k * 3.2)
    g.cyl("z", 0, -0.8, 0.85, -21.0, -35.0, BLK)                                    # barrel
    g.cyl("z", 0, -0.8, 1.05, -32.0, -36.0, BLK); g.sub("cyl", "z", 0, -0.8, 0.3, -37, -33)
    g.box(-0.9, 0.9, 1.8, 3.3, -31.6, -29.4, BLK)
    post(g, -30.5, 3.3, line, BLK, ears=False, hood=True)
    g.cyl("x", line - 0.4, 10.0, 2.0, -1.4, 1.4, BLK)                               # rotary drum rear sight
    g.sub("cyl", "z", 0, line, 0.42, 8, 12)
    g.box(-0.9, 0.9, 1.8, 3.6, 9.0, 11.0, BLK)
    trigger_guard(g, -4.3, -7.0, -1.4, 4.0, POLY, hw=0.55)
    pistol_grip(g, -4.3, -14.6, 3.0, 6.8, 0.30, POLY, 1.45, grooves=True)
    g.cyl("z", 1.3, -1.0, 0.75, 13.0, 34.0, BLK); g.cyl("z", -1.3, -1.0, 0.75, 13.0, 34.0, BLK)   # retractable stock rails
    g.side([(1.6, 32.0), (1.6, 34.5), (-9.0, 34.5), (-9.0, 32.0)], -2.0, 2.0, BLK)
    g.part = "bolt"
    g.side([(0.4, -27.5), (1.4, -27.5), (1.4, -25.8), (0.4, -25.8)], -3.4, -1.3, BLK)
    g.part = "mag"
    curved_mag(g, -2.0, -9.4, 5.6, 18.0, 30, 1.1, BLK, base=BLK)
    g.meta = dict(line=line, rear_z=10.0, eye=8, sight="iron", front_z=-30.5, style="mag",
                  grip_r=[0, -8.5, 5.0], grip_l=[0, -3.4, -19.0], mag_pivot=[0, -2.0, -6.6], bolt_pivot=[0, 0, 0], bolt_axis=[0, 0, 1],
                  bolt_travel=6.0, bolt_hand=[-2.6, 0.9, -26.6], muzzle=[0, -0.8, -36.5])
    return g


# ---------------------------------------------------------------- H&K UMP45
def ump():
    g = Gun("ump")
    line = 6.75
    g.side([(-1.2, -24.0), (2.8, -24.0), (2.8, 12.0), (-1.2, 12.0)], -1.9, 1.9, POLY)
    rail(g, 1.05, 2.8, -20.0, 10.0, POLY)
    g.side([(-1.2, -24.0), (-4.6, -23.0), (-4.6, -12.5), (-1.2, -12.5)], -1.9, 1.9, POLY)
    for k in range(3): g.sub("box", -2.5, 2.5, -4.0, -2.0, -22.0 + k * 3, -21.0 + k * 3)
    g.side([(-1.2, -12.5), (-9.0, -12.5), (-9.0, -5.0), (-1.2, -5.0)], -1.45, 1.45, POLY)
    g.sub("side", [(-1.3, -12.0), (-10, -12.0), (-10, -5.6), (-1.3, -5.6)], -1.3, 1.3)
    g.side([(-1.2, -5.0), (-4.4, -5.0), (-4.4, 12.0), (-1.2, 12.0)], -1.6, 1.6, POLY)
    g.side([(-4.4, -4.6), (-7.6, -4.6), (-14.6, 0.0), (-14.6, 4.8), (-8.0, 2.2), (-4.4, 8.0), (-4.4, 12.0)], -1.45, 1.45, POLY)   # grip + guard in one moulding
    g.sub("side", [(-4.6, -3.8), (-6.8, -3.8), (-6.8, 1.6), (-4.6, 3.2)], -2, 2)
    g.side([(-4.4, -1.4), (-6.2, -1.0), (-6.2, -0.4), (-4.4, -0.6)], -0.3, 0.3, POLY)
    g.cyl("z", 0, 0, 0.95, -24.0, -32.0, BLK); g.sub("cyl", "z", 0, 0, 0.6, -33, -29)
    g.side([(2.0, 12.0), (2.0, 35.0), (-10.0, 35.0), (-10.0, 32.0), (-1.0, 32.0), (-1.0, 15.0), (-4.4, 15.0), (-4.4, 12.0)], -1.6, 1.6, POLY)   # side-folding stock
    g.sub("side", [(0.8, 16.0), (0.8, 31.0), (-8.6, 31.0), (-8.6, 29.0), (-0.2, 29.0), (-0.2, 16.0)], -3, 3)
    g.box(-0.9, 0.9, 3.5, 4.4, -18.6, -16.6, POLY); post(g, -17.6, 4.4, line, POLY)
    g.box(-1.3, 1.3, 3.5, 4.4, 6.0, 8.6, POLY); aperture(g, 7.3, 4.4, line, POLY)
    g.part = "bolt"
    g.side([(0.2, -21.5), (1.2, -21.5), (1.2, -19.8), (0.2, -19.8)], -3.2, -1.9, POLY)
    g.part = "mag"
    curved_mag(g, -1.5, -12.0, 6.4, 19.0, 0, 1.25, POLY, base=POLY)
    g.meta = dict(line=line, rear_z=7.3, eye=9, sight="iron", front_z=-17.6, style="mag",
                  grip_r=[0, -9.5, 3.0], grip_l=[0, -3.6, -19.0], mag_pivot=[0, -1.5, -8.8], bolt_pivot=[0, 0, 0], bolt_axis=[0, 0, 1],
                  bolt_travel=6.0, bolt_hand=[-2.6, 0.7, -20.6], muzzle=[0, 0, -32.5])
    return g


# ---------------------------------------------------------------- FN P90 (bullpup, top magazine, ring sight)
def p90():
    g = Gun("p90")
    line = 9.5
    shell = [(-2.0, -22.0), (3.6, -22.0), (3.6, 26.0), (-5.0, 26.0), (-9.6, 22.0), (-12.0, 14.0), (-9.8, 10.0), (-5.6, 11.0), (-4.8, 4.0),
             (-9.6, -2.0), (-12.0, -8.0), (-9.6, -12.0), (-5.2, -12.0), (-2.4, -17.0)]
    g.side(shell, -2.2, 2.2, POLY)
    g.sub("side", [(-5.0, -8.6), (-8.8, -8.0), (-9.0, -3.6), (-5.6, -1.0)], -3, 3)   # front thumb hole
    g.sub("side", [(-5.6, 11.8), (-9.0, 12.6), (-10.0, 17.0), (-5.4, 20.0)], -3, 3)
    g.box(-0.3, 0.3, -5.0, -3.2, -2.2, -1.4, POLY)
    g.cyl("z", 0, 0, 0.85, -22.0, -28.0, BLK); g.sub("cyl", "z", 0, 0, 0.3, -29, -26)
    # low sight bridge at the front: a pillar ahead of the magazine and a roof over the mag's front end
    g.side([(3.6, -19.0), (6.6, -18.4), (7.6, -17.0), (7.6, -3.0), (5.7, -2.2), (5.7, -9.2), (3.6, -9.2)], -1.6, 1.6, POLY)
    g.sub("box", -1.0, 1.0, 5.6, 6.9, -8.0, -4.0)                                     # window through the roof
    notch(g, -3.8, 7.6, 8.6, BLK, hw=1.1); post(g, -16.0, 7.6, 8.6, BLK)            # irons on the bridge
    g.part = "bolt"
    g.side([(-1.0, -17.0), (0.0, -17.0), (0.0, -15.0), (-1.0, -15.0)], -3.0, -2.2, BLK)
    g.part = "mag"
    g.side([(3.6, -9.0), (5.4, -9.0), (5.4, 17.0), (3.6, 17.0)], -1.9, 1.9, GLASS)   # translucent top magazine
    for k in range(13): g.box(-1.0, 1.0, 4.0, 5.2, -8.0 + k * 2.0, -7.0 + k * 2.0, DBRASS)
    g.meta = dict(line=8.6, rear_z=-3.8, front_z=-16.0, eye=18, sight="iron", style="topmag", anim="p90",
                  grip_r=[0, -9.6, 15.0], grip_l=[0, -9.0, -5.0], mag_pivot=[0, 4.5, 4.0], bolt_pivot=[0, 0, 0], bolt_axis=[0, 0, 1],
                  bolt_travel=4.0, bolt_hand=[-2.6, -0.5, -16.0], muzzle=[0, 0, -28.5])
    return g


# ---------------------------------------------------------------- M249 SAW / M60
def mg(name, m60):
    if m60: return m60_gun()
    return m249_gun()


def m249_gun():
    """M249 SAW: boxy receiver, hinged feed cover, STANAG well on the left, ribbed handguard, heat shield and
    carry handle on the barrel, gas block with the bipod and the front post, skeleton butt, 200-round box underneath"""
    g = Gun("m249")
    line = 7.0
    g.side([(-4.4, -12.0), (2.6, -12.0), (2.6, 14.0), (-4.4, 14.0)], -2.0, 2.0, BLK)    # receiver
    for k in range(5): g.sub("box", 1.9, 2.2, -3.6, -1.0, -10.0 + k * 1.6, -9.3 + k * 1.6)   # side stampings
    g.box(-4.6, -2.0, -4.0, -0.4, -9.5, -5.0, BLK)                                     # STANAG magazine well (left)
    g.sub("box", -4.2, -2.4, -4.5, -1.0, -9.0, -5.5)
    g.side([(-0.2, -8.6), (1.6, -8.6), (1.6, -5.4), (-0.2, -5.4)], -2.3, -2.0, DBRASS)  # belt entering the feed tray
    g.cyl("z", 0, 0, 1.15, -12.0, -62.0, BLK)                                         # barrel
    g.cyl("z", 0, 0, 1.4, -62.0, -66.5, BLK)                                          # birdcage
    for k in range(4): g.sub("box", -0.25, 0.25, 0.7, 1.6, -63.0 - k * 0.9, -62.6 - k * 0.9, rot=("z", k * 1.57))
    g.sub("cyl", "z", 0, 0, 0.4, -67, -60)
    g.cyl("z", 0, -2.6, 0.7, -12.0, -46.0, BLK)                                       # gas tube
    g.side([(-4.2, -12.0), (-0.6, -12.0), (-0.6, -34.0), (-3.6, -34.0), (-4.2, -32.5)], -2.4, 2.4, POLY)   # handguard
    for k in range(6): g.sub("box", -3, 3, -3.3, -2.9, -14.5 - k * 3.2, -13.3 - k * 3.2)
    g.section([(-1.6, 0.9), (1.6, 0.9), (1.7, 1.3), (1.2, 1.75), (-1.2, 1.75), (-1.7, 1.3)], -30.0, -12.5, BLK)   # heat shield
    for k in range(5): g.sub("box", -0.9, 0.9, 1.0, 2.0, -28.5 + k * 3.2, -27.0 + k * 3.2)
    g.side([(1.7, -24.0), (4.4, -25.0), (4.4, -26.0), (2.6, -26.0), (2.6, -30.0), (4.4, -30.0), (4.4, -31.0), (1.7, -32.0)], -0.45, 0.45, BLK)   # carry handle
    g.box(-1.3, 1.3, 4.3, 4.9, -31.2, -24.8, POLY)
    g.cyl("z", 0, -1.2, 2.0, -45.0, -48.0, BLK, segs=32)                              # gas block
    g.box(-0.9, 0.9, 0.6, 3.6, -47.4, -45.6, BLK)
    post(g, -46.5, 3.6, line, BLK)                                                    # front post with ears
    g.box(-1.4, 1.4, -4.2, -2.8, -47.5, -44.5, BLK)                                   # bipod yoke
    for sx in (-1, 1): g.box(sx * 0.9 - 0.35, sx * 0.9 + 0.35, -3.9, -3.2, -44.5, -35.0, BLK)   # legs folded back
    g.box(-0.9, 0.9, 2.6, 3.4, 5.0, 9.0, BLK)                                          # rear sight base (on the receiver, behind the cover)
    aperture(g, 7.5, 3.4, line, BLK)
    trigger_guard(g, -4.4, -7.4, -1.6, 4.8, BLK, hw=0.6)
    pistol_grip(g, -4.4, -15.0, 3.4, 7.2, 0.34, POLY, 1.5)
    stock = [(2.0, 14.0), (1.6, 36.0), (-9.6, 36.0), (-9.6, 33.0), (-6.4, 27.0), (-4.4, 14.0)]
    g.side(stock, -2.1, 2.1, POLY)                                                     # skeleton butt
    g.sub("side", [(0.4, 17.5), (0.0, 30.5), (-4.8, 30.5), (-3.0, 17.5)], -3, 3)
    g.box(-2.3, 2.3, -9.8, 2.2, 35.6, 37.0, RUBBER)                                    # butt pad
    g.part = "bolt"                                                                   # feed cover, hinged at the front, lifts at the back
    g.side([(2.6, -11.5), (3.4, -11.5), (3.5, 3.2), (2.6, 3.6)], -2.1, 2.1, BLK)
    g.box(-1.2, 1.2, 3.3, 3.9, 2.4, 3.6, BLK)                                          # cover latch
    rail(g, 1.05, 3.4, -10.5, 1.0, BLK)
    g.part = "mag"                                                                    # 200-round box under the receiver, belt up into the tray
    g.box(-5.6, -0.4, -14.2, -4.4, -10.5, -0.5, OD)
    g.box(-5.75, -0.25, -14.4, -13.2, -10.65, -0.35, BLK)                              # base band
    for k in range(3): g.paint("box", -5.7, -0.3, -11.4 + k * 2.4, -11.0 + k * 2.4, -10.6, -0.4, col=BLK)
    g.box(-3.2, -2.2, -4.6, 1.6, -8.4, -5.6, DBRASS)                                   # belt
    for k in range(5): g.paint("box", -3.3, -2.1, -4.0 + k * 1.2, -3.85 + k * 1.2, -8.5, -5.5, col=BLK)
    g.meta = dict(line=line, rear_z=7.5, eye=9, sight="iron", front_z=-46.5, style="belt",
                  grip_r=[0, -10.0, 6.0], grip_l=[0, -4.6, -22.0], mag_pivot=[-3.0, -9.3, -5.5], bolt_pivot=[0, 2.6, -11.5],
                  bolt_hinge=True, bolt_travel=-1.0, bolt_hand=[0, 3.8, 3.0], muzzle=[0, 0, -67.0],
                  eject=[0, -4.6, -2.0], eject_dir=[0.1, -1.0, 0.15], eject_kind="rifle")
    return g


def m60_gun():
    """M60: long receiver with the feed cover at its front and the rear sight leaf behind it, slim barrel with the
    front post near the muzzle, big ribbed forearm round the gas cylinder, bipod on the barrel, long fixed butt,
    100-round belt in a canvas pouch on the left"""
    g = Gun("m60")
    line = 7.0
    g.side([(-4.0, -14.0), (2.4, -14.0), (2.4, 16.0), (-1.6, 16.0), (-4.0, 13.0)], -1.8, 1.8, BLK)   # receiver
    g.side([(-0.4, -10.0), (1.6, -10.0), (1.6, -4.0), (-0.4, -4.0)], -2.4, -1.8, BLK)   # feed tray guide (left)
    g.sub("box", 1.7, 2.0, -1.0, 1.2, -3.0, 3.0)                                        # ejection port (right)
    g.cyl("z", 0, 0, 1.25, -14.0, -70.0, BLK)                                         # barrel
    g.cyl("z", 0, 0, 1.45, -70.0, -74.5, BLK)                                         # flash hider
    for k in range(5): g.sub("box", -0.3, 0.3, 0.8, 1.6, -70.5 - k * 0.8, -70.1 - k * 0.8, rot=("z", k * 1.25))
    g.sub("cyl", "z", 0, 0, 0.38, -75, -68)
    g.cyl("z", 0, -2.8, 1.0, -30.0, -50.0, BLK)                                       # gas cylinder
    g.side([(0.4, -14.5), (-5.2, -15.5), (-5.2, -32.0), (0.4, -33.0)], -2.7, 2.7, POLY)   # forearm
    for k in range(7): g.sub("box", -3, 3, -4.0, -1.0, -17.0 - k * 2.2, -16.4 - k * 2.2)   # cooling ribs
    g.box(-1.6, 1.6, -4.2, -1.6, -51.0, -48.5, BLK)                                    # bipod yoke on the gas cylinder
    for sx in (-1, 1): g.box(sx * 1.0 - 0.35, sx * 1.0 + 0.35, -3.9, -3.2, -66.0, -50.5, BLK)   # legs folded forward
    g.box(-1.3, 1.3, -4.2, -3.4, -66.6, -65.4, BLK)
    g.cyl("x", 0.0, -24.0, 0.9, -2.0, -1.2, BLK)                                       # carry handle on the left of the barrel
    g.side([(-0.5, -21.5), (0.5, -21.5), (0.5, -26.5), (-0.5, -26.5)], -5.0, -4.2, POLY)
    for zz in (-21.9, -26.1): g.box(-4.5, -1.2, -0.3, 0.3, zz - 0.3, zz + 0.3, BLK)
    g.box(-0.9, 0.9, 1.1, 3.4, -68.5, -66.5, BLK)                                      # front sight base
    post(g, -67.5, 3.4, line, BLK, ears=False)
    g.box(-1.0, 1.0, 2.4, 3.6, 4.0, 9.5, BLK)                                          # rear sight base on the receiver
    aperture(g, 7.0, 3.6, line, BLK)
    trigger_guard(g, -4.0, -7.0, -1.6, 4.4, BLK, hw=0.6)
    pistol_grip(g, -4.0, -14.8, 3.4, 7.2, 0.36, POLY, 1.5)
    g.side([(1.6, 16.0), (2.0, 40.0), (-10.4, 40.0), (-10.4, 37.0), (-4.4, 20.0), (-1.6, 16.0)], -2.1, 2.1, POLY)   # butt
    g.box(-1.0, 1.0, -3.0, 0.4, 39.4, 41.0, BLK)                                       # shoulder rest hinge
    g.box(-2.3, 2.3, -10.6, 2.2, 40.0, 41.2, RUBBER)
    g.part = "bolt"                                                                   # feed cover at the front of the receiver
    g.side([(2.4, -13.6), (3.2, -13.6), (3.4, 1.8), (2.4, 2.4)], -1.9, 1.9, BLK)
    g.box(-1.0, 1.0, 3.2, 3.8, 1.0, 2.2, BLK)                                          # cover latch
    for k in range(3): g.box(-1.9, 1.9, 3.15, 3.45, -11.0 + k * 3.5, -10.2 + k * 3.5, BLK)   # stiffening ribs
    g.part = "mag"                                                                    # canvas belt pouch on the left, belt up to the tray
    g.box(-8.6, -2.6, -14.6, -4.6, -10.4, -1.6, GGREEN)
    g.box(-8.9, -2.3, -5.4, -4.3, -10.7, -1.3, GGREEN)                                 # flap (overlaps the bag: no shared faces)
    g.paint("box", -9.0, -2.2, -11.2, -10.6, -10.8, -1.2, col=OD)
    g.box(-3.0, -2.0, -4.8, 1.4, -9.4, -4.6, DBRASS)                                   # belt
    for k in range(5): g.paint("box", -3.1, -1.9, -4.2 + k * 1.2, -4.05 + k * 1.2, -9.5, -4.5, col=BLK)
    g.meta = dict(line=line, rear_z=7.0, eye=9, sight="iron", front_z=-67.5, style="belt",
                  grip_r=[0, -9.6, 6.0], grip_l=[0, -4.6, -24.0], mag_pivot=[-5.6, -9.6, -6.0], bolt_pivot=[0, 2.4, -13.6],
                  bolt_hinge=True, bolt_travel=-1.0, bolt_hand=[0, 3.8, 1.6], muzzle=[0, 0, -75.0],
                  eject=[2.0, 0.4, -1.0], eject_dir=[1.0, 0.2, 0.1], eject_kind="rifle")
    return g


# ---------------------------------------------------------------- M14 EBR (chassis + ACOG)
def m14():
    g = Gun("m14")
    line = 6.8
    g.cyl("z", 0, 0.4, 1.5, -18.0, 10.0, GRY)                                        # receiver
    g.section([(-2.6, -6.6), (2.6, -6.6), (2.6, 0.6), (2.2, 1.2), (-2.2, 1.2), (-2.6, 0.6)], -40.0, 12.0, BLK)   # EBR chassis
    rail(g, 1.05, 1.9, -38.0, 8.0, BLK)
    g.box(-1.05, 1.05, 1.2, 1.9, -38.0, 8.0, BLK)
    for k in range(6): g.sub("box", -3, 3, -4.6, -2.4, -36.0 + k * 3.8, -34.2 + k * 3.8)
    g.sub("box", -1.3, 1.3, -7, -1.0, -11.0, -3.8)
    g.cyl("z", 0, 0, 1.05, -40.0, -58.0, BLK)
    g.cyl("z", 0, 0, 1.3, -58.0, -63.0, BLK); g.sub("cyl", "z", 0, 0, 0.35, -64, -60)
    trigger_guard(g, -6.6, -9.0, -1.4, 4.6, BLK, hw=0.6)
    pistol_grip(g, -6.6, -16.6, 4.0, 7.8, 0.32, POLY, 1.45, grooves=True)
    g.cyl("z", 0, -2.0, 1.6, 12.0, 30.0, BLK)
    g.side([(1.6, 22.0), (2.0, 38.0), (-10.0, 38.0), (-10.0, 35.0), (-4.0, 28.0), (-3.6, 22.0)], -2.0, 2.0, POLY)
    g.box(-2.0, 2.0, 2.0, 3.4, 24.0, 34.0, POLY)
    # ACOG TA31: squared body, flared objective, short eyepiece
    g.box(-1.3, 1.3, 2.6, line - 2.8, -8.0, 1.0, BLK)
    g.side([(line - 2.8, -12.0), (line + 2.4, -12.0), (line + 2.8, -5.0), (line + 2.8, 2.0), (line - 2.8, 2.0)], -2.4, 2.4, BLK)
    g.cyl("z", 0, line, 2.9, -12.0, -16.0, BLK, r2=2.4)
    g.cyl("z", 0, line, 2.0, 2.0, 5.0, BLK)
    g.box(-0.6, 0.6, line + 2.8, line + 4.6, -6.0, -4.0, BLK)
    g.sub("cyl", "z", 0, line, 1.6, -17, 6)
    g.sub("cyl", "z", 0, line, 2.4, -17, -12.5)
    g.part = "bolt"
    g.side([(0.0, -8.0), (1.2, -8.0), (1.2, -6.0), (0.0, -6.0)], 1.5, 3.2, STEEL)
    g.part = "mag"
    curved_mag(g, -4.0, -10.6, 6.2, 15.0, 4, 1.15, BLK, base=BLK)
    g.meta = dict(line=line, rear_z=5.0, eye=7, sight="scope", style="mag",
                  grip_r=[0, -11.0, 6.0], grip_l=[0, -6.0, -28.0], mag_pivot=[0, -4.0, -7.5], bolt_pivot=[0, 0, 0], bolt_axis=[0, 0, 1],
                  bolt_travel=8.0, bolt_hand=[2.6, 0.6, -7.0], muzzle=[0, 0, -63.5])
    return g


# ---------------------------------------------------------------- Barrett M82A1
def barrett():
    g = Gun("barrett")
    line = 7.4
    g.side([(-2.6, -32.0), (3.4, -32.0), (3.4, 22.0), (-2.6, 22.0)], -2.4, 2.4, BLK)   # upper receiver box
    rail(g, 1.05, 3.4, -26.0, 14.0, BLK)
    for k in range(5): g.sub("box", -3, 3, -1.0, 2.0, -29.0 + k * 3.5, -27.6 + k * 3.5)   # cooling holes
    g.side([(-2.6, -12.0), (-7.6, -12.0), (-7.6, 22.0), (-2.6, 22.0)], -2.1, 2.1, BLK)   # lower
    g.sub("box", -1.75, 1.75, -8, -2.4, -16.5, -6.0)
    g.cyl("z", 0, 0, 1.55, -32.0, -88.0, BLK, segs=48)
    g.cyl("z", 0, 0, 1.2, -88.0, -91.0, BLK)
    # the double-chamber arrowhead brake
    g.side([(1.8, -91.0), (2.4, -94.0), (2.4, -99.0), (1.6, -101.0), (-1.6, -101.0), (-2.4, -99.0), (-2.4, -94.0), (-1.8, -91.0)], -3.6, 3.6, BLK)
    g.sub("box", -4, 4, -1.2, 1.2, -98.4, -96.6); g.sub("box", -4, 4, -1.2, 1.2, -94.8, -93.0)
    g.sub("cyl", "z", 0, 0, 0.7, -102, -90)
    trigger_guard(g, -7.6, -10.2, -1.6, 5.0, BLK, hw=0.6)
    pistol_grip(g, -7.6, -18.0, 4.2, 8.4, 0.34, POLY, 1.55)
    g.side([(3.4, 22.0), (3.4, 44.0), (-11.0, 46.0), (-11.0, 42.0), (-7.6, 22.0)], -2.1, 2.1, BLK)   # stock
    g.sub("side", [(0.6, 26.0), (0.6, 38.0), (-6.6, 38.0), (-6.6, 26.0)], -3, 3)
    g.box(-2.2, 2.2, -12.0, 3.6, 44.0, 46.6, RUBBER)
    g.side([(-2.6, -44.0), (-3.6, -44.0), (-3.6, -34.0), (-2.6, -34.0)], -3.0, 3.0, BLK)   # bipod hinge
    g.box(-2.4, -1.6, -3.6, -2.6, -70.0, -34.0, BLK); g.box(1.6, 2.4, -3.6, -2.6, -70.0, -34.0, BLK)
    g.box(-2.0, 2.0, -3.0, -1.2, -44.0, -40.0, BLK)                                       # bipod clamp round the barrel
    scope(g, 10.0, -26.0, 4.1, line, 1.5, 2.8, BLK)
    g.part = "bolt"
    g.side([(-0.4, -2.0), (1.2, -2.0), (1.2, 1.6), (-0.4, 1.6)], 2.4, 4.8, STEEL)
    g.part = "mag"
    g.side([(-2.6, -16.4), (-14.0, -16.4), (-14.0, -6.2), (-2.6, -6.2)], -1.7, 1.7, BLK)
    g.meta = dict(line=line, rear_z=10.0, eye=7, sight="scope", style="mag",
                  grip_r=[0, -12.0, 7.6], grip_l=[0, -3.4, -24.0], mag_pivot=[0, -2.6, -11.3], bolt_pivot=[0, 0, 0], bolt_axis=[0, 0, 1],
                  bolt_travel=10.0, bolt_hand=[3.6, 0.4, -0.2], muzzle=[0, 0, -101.5])
    return g


# ---------------------------------------------------------------- bolt actions: M24, AI AWM, Mosin-Nagant
def boltgun(name, kind):
    g = Gun(name)
    mosin = kind == "mosin"; awm = kind == "awm"
    stock = OLDWOOD if mosin else (AWMG if awm else OD)
    line = 5.25 if mosin else 4.8
    g.cyl("z", 0, 0, 1.55, -14.0, 9.0, GRY if not mosin else BLK, segs=48)          # receiver
    L = -86.0 if mosin else -73.0
    g.cyl("z", 0, 0, 1.0 if not awm else 1.2, -14.0, L + (5 if awm else 0), BLK)
    if awm:
        g.cyl("z", 0, 0, 1.55, L + 5, L, BLK); g.sub("box", -2, 2, -0.3, 0.3, L + 0.6, L + 3.4)
    g.sub("cyl", "z", 0, 0, 0.36, L - 1, L + 3)
    if mosin:
        # full-length wood, barrel bands, hooded front post, rear tangent sight
        g.side([(-1.2, -66.0), (2.0, -66.0), (2.0, -14.0), (-1.2, -14.0)], -1.6, 1.6, OLDWOOD)
        g.side([(-1.2, -66.0), (-4.6, -64.0), (-4.6, 9.0), (-1.2, 9.0)], -1.9, 1.9, OLDWOOD)
        for z in (-22.0, -60.0): g.cyl("z", 0, -1.0, 2.4, z - 0.6, z + 0.6, BLK)
        g.cyl("z", 0, line - 0.5, 1.6, L + 1.0, L + 2.4, BLK); g.sub("cyl", "z", 0, line - 0.5, 1.2, L, L + 3)
        g.box(-0.8, 0.8, 0.8, 3.6, L + 1.2, L + 2.2, BLK); post(g, L + 1.7, 3.6, line, BLK, ears=False)
        g.side([(1.2, -18.0), (3.6, -17.6), (3.6, -12.0), (1.2, -10.4)], -1.3, 1.3, BLK)
        notch(g, -16.6, 3.6, line, BLK, hw=1.1)
        g.side([(-1.0, 9.0), (1.2, 9.0), (2.2, 40.0), (-12.0, 42.0), (-11.0, 38.0), (-4.6, 15.0), (-4.6, 9.0)], -1.9, 1.9, OLDWOOD)
        g.box(-2.0, 2.0, -12.0, 2.3, 41.0, 42.4, BLK)
        front_z = L + 1.7; rear_z = -16.6; eye = 34
    else:
        g.side([(-0.8, -40.0), (0.6, -40.0), (0.6, 9.0), (-0.8, 9.0)], -2.0, 2.0, stock)
        g.side([(-0.8, -40.0), (-4.4, -38.0), (-4.4, 9.0), (-0.8, 9.0)], -2.2, 2.2, stock)
        if awm:
            g.side([(0.6, 9.0), (3.6, 12.0), (3.6, 35.0), (-12.0, 36.6), (-12.0, 32.0), (-6.0, 26.0), (-6.0, 20.0), (-15.0, 12.0), (-15.0, 9.0)], -2.0, 2.0, AWMG)   # thumbhole
            g.sub("side", [(-1.6, 13.0), (-1.6, 21.0), (-4.6, 19.5), (-9.0, 13.0)], -3, 3)
            g.box(-2.1, 2.1, -12.4, 3.8, 36.0, 37.4, RUBBER)
            g.box(-2.0, 2.0, 3.6, 4.6, 20.0, 31.0, AWMG)
        else:
            g.side([(0.6, 9.0), (2.4, 12.0), (2.8, 34.6), (-12.0, 36.0), (-11.0, 31.0), (-4.4, 17.0), (-8.0, 9.0)], -2.1, 2.1, OD)
            g.box(-2.2, 2.2, -12.2, 3.0, 35.4, 36.8, RUBBER)
        scope(g, 6.0, -30.0, 1.6, line, 1.27, 2.4, BLK, mounts=(-1.0, -14.0))
        front_z = -60.0; rear_z = 6.0; eye = 7
    trigger_guard(g, -2.0 if not mosin else -4.0, -5.4 if not mosin else -6.6, -1.6, 4.2, BLK, hw=0.6)
    g.part = "bolt"                                                                   # bolt with its handle (lifts and slides)
    g.cyl("z", 0, 0, 1.05, -2.0, 9.6, STEEL)
    g.box(1.0, 4.6, -0.3, 0.4, 6.4, 7.2, STEEL, rot=("z", -0.35 if mosin else -0.15), pivot=(1.0, 0, 6.8))
    g.cyl("z", 4.8, -1.4 if mosin else -0.8, 0.85, 6.2, 7.6, STEEL if not mosin else BLK)
    g.part = "mag"
    if awm: g.side([(-4.4, -6.6), (-10.6, -6.6), (-10.6, -0.4), (-4.4, -0.4)], -1.2, 1.2, BLK)
    elif mosin:
        for k in range(5):                                                            # five 7.62x54R rounds, noses forward, stacked in the clip
            y = 2.3 + k * 1.22
            g.cyl("z", 0, y, 0.72, 0.15, 0.4, BRASS, segs=24)                         # rim
            g.cyl("z", 0, y, 0.62, -4.9, 0.15, BRASS, segs=24, r2=0.6)               # case
            g.cyl("z", 0, y, 0.44, -5.7, -4.9, BRASS, segs=24, r2=0.62)              # shoulder / neck
            g.cyl("z", 0, y, 0.4, -7.6, -5.7, DBRASS, segs=24, r2=0.12)              # bullet
        g.part = "extra"                                                              # the stripper clip itself, gripping the rims
        g.box(-0.85, 0.85, 1.5, 8.2, 0.4, 0.6, STEEL)
        for sx in (-1, 1): g.box(min(sx * 0.85, sx * 1.0), max(sx * 0.85, sx * 1.0), 1.5, 8.2, -0.1, 0.6, STEEL)
    g.meta = dict(line=line, rear_z=rear_z, eye=eye, sight="iron" if mosin else "scope", front_z=front_z,
                  style="boltmag" if awm else "bolt", bolt_action=True,
                  grip_r=[0, -6.5, 8.0], grip_l=[0, -4.0, -28.0], mag_pivot=[0, 1.6 if mosin else -4.4, -1.0], bolt_pivot=[0, 0, 4.0],
                  bolt_axis=[0, 0, 1], bolt_travel=9.0, bolt_hand=[4.8, -1.0, 6.9], muzzle=[0, 0, L - 0.5])
    if mosin:
        g.meta.update(mag_pivot=[0, 1.6, -3.0], extra_pivot=[0, 1.5, 0.5], mag_hidden=True, extra_hidden=True, anim="mosin")
    return g



# ---------------------------------------------------------------- FN FAL (50.00, fixed stock, wood furniture)
def fal():
    g = Gun("fal")
    line = 5.2                                                                          # bore to sight line
    rf, rr = -19.0, 9.5                                                                 # receiver front / rear
    # upper receiver: tall machined body with the stepped flats, top cover over the carrier
    g.side([(-3.4, rf), (1.6, rf), (2.2, rf + 3.0), (2.2, rr - 3.0), (1.7, rr), (-3.4, rr)], -1.45, 1.45, BLK)
    g.box(-1.55, 1.55, -1.6, 0.4, rf + 2.0, rr - 1.0, BLK)                               # side flats (the machining step)
    g.sub("box", -1.7, -1.5, -1.3, 0.1, rf + 3.0, rr - 2.0); g.sub("box", 1.5, 1.7, -1.3, 0.1, rf + 3.0, rr - 2.0)
    g.cyl("z", 0, 1.9, 1.3, rf + 9.0, rr - 0.6, BLK, segs=40)                             # rounded top cover
    g.sub("box", -2, 2, -1, 1.9, rf + 8.9, rr - 0.5)
    for zz in (rf + 11.0, rf + 13.0, rf + 15.0): g.paint("box", -1.4, 1.4, 2.6, 2.8, zz, zz + 0.4, col=GRY)
    g.sub("box", 1.0, 2.0, -0.6, 1.4, rf + 9.5, rf + 16.0)                              # ejection port (right)
    g.box(1.2, 1.6, 1.4, 2.0, rf + 9.0, rf + 16.5, BLK)                                  # brass deflector lip
    # lower receiver: magazine well with the front hook, trigger housing, the bolt release lever under the port
    g.side([(-3.4, rf + 2.0), (-5.6, rf + 2.0), (-5.6, rr - 5.5), (-3.4, rr - 4.0)], -1.55, 1.55, BLK)
    g.sub("box", -1.2, 1.2, -6.0, -2.8, rf + 3.4, rf + 12.4)                             # mag well
    g.box(-1.6, 1.6, -6.4, -5.4, rf + 2.0, rf + 3.4, BLK)                                # front lip of the well
    g.side([(-5.6, rf + 12.4), (-6.4, rf + 12.4), (-6.4, rf + 14.0), (-5.6, rf + 14.6)], -0.9, 0.9, STEEL)   # mag catch
    g.box(-1.75, -1.55, -4.6, -3.8, rf + 13.6, rf + 16.0, STEEL)                          # bolt release (left)
    g.cyl("x", -2.0, rf + 21.0, 0.6, -1.85, -1.55, STEEL)                                 # selector (left)
    g.box(-1.9, -1.75, -2.4, -1.6, rf + 20.0, rf + 22.4, STEEL)
    g.cyl("x", -4.4, rr - 6.5, 0.45, -1.7, 1.7, STEEL)                                    # takedown pin
    # rear sight: folding aperture on the back of the receiver
    # rear sight: a low sliding base on the top cover and a thin folding aperture leaf between two small ears
    g.side([(2.2, rr - 4.6), (2.9, rr - 4.2), (2.9, rr - 0.8), (2.2, rr - 0.6)], -0.85, 0.85, BLK)
    g.cyl("x", 3.1, rr - 2.0, 0.45, -0.95, 0.95, BLK, segs=24)                          # leaf hinge
    g.side([(2.9, rr - 2.25), (line + 0.55, rr - 2.15), (line + 0.75, rr - 2.0), (line + 0.55, rr - 1.85), (2.9, rr - 1.75)], -0.62, 0.62, BLK)
    g.sub("cyl", "z", 0, line, 0.45, rr - 3, rr - 1)                                     # the peep hole
    for sx in (-1, 1):
        g.side([(2.9, rr - 2.9), (line + 0.5, rr - 2.5), (line + 0.5, rr - 1.5), (2.9, rr - 1.1)], sx * 0.75, sx * 0.95, BLK)   # ears
    # carry handle folded down on the left side
    g.box(-2.0, -1.6, -0.4, 0.4, rf + 0.5, rf + 7.0, BLK)
    g.box(-2.6, -2.0, -0.8, 0.8, rf + 1.0, rf + 6.5, BLK)
    # barrel, gas block with the regulator, front sight tower, the long FAL flash hider
    L = -64.0
    g.cyl("z", 0, 0, 0.95, rf, L, BLK)
    gb = -45.0
    g.side([(-1.2, gb + 2.5), (3.8, gb + 2.0), (3.8, gb - 3.0), (-1.2, gb - 3.5)], -1.15, 1.15, BLK)   # gas block
    g.cyl("z", 0, 3.0, 0.8, gb - 3.0, gb - 5.0, STEEL)                                    # gas plug / regulator
    g.box(-1.0, 1.0, 2.6, 3.4, gb - 4.4, gb - 3.6, STEEL)                                 # regulator sleeve
    g.cyl("z", 0, 3.0, 0.55, rf - 1.0, gb + 2.0, BLK)                                     # gas tube (under the handguard top)
    fsb = L + 3.5
    g.side([(-1.3, fsb + 2.0), (2.4, fsb + 1.4), (2.4, fsb - 1.4), (-1.3, fsb - 1.8)], -1.0, 1.0, BLK)   # front sight block
    post(g, fsb, 2.4, line, BLK, ears=True)
    g.cyl("z", 0, 0, 1.15, L, L - 9.0, BLK)                                               # long slotted flash hider
    for kk in range(6): g.sub("box", -0.24, 0.24, -2, 2, L - 2.0, L - 8.4, rot=("z", kk * 1.0472))
    g.sub("cyl", "z", 0, 0, 0.5, L - 10, L + 1)
    g.cyl("z", 0, 0, 1.3, L + 0.6, L - 0.4, BLK)                                          # flash hider nut
    # wooden handguard: two halves, round-bottomed, with the ventilation slots
    g.side([(-1.0, rf - 0.2), (-3.3, rf - 1.2), (-3.5, rf - 6.0), (-3.3, gb + 5.0), (-1.0, gb + 3.0)], -2.0, 2.0, WOOD)
    g.cyl("z", 0, -1.4, 2.05, rf - 1.0, gb + 3.6, WOOD, segs=40)
    g.side([(0.0, rf - 0.2), (2.6, rf - 0.4), (3.0, gb + 4.0), (0.0, gb + 3.0)], -1.75, 1.75, WOOD)
    g.sub("box", -1.0, 1.0, 2.9, 4.0, rf - 1, gb + 4)                                     # groove for the gas tube
    for kk in range(5):
        z0 = rf - 3.5 - kk * 4.0
        g.sub("box", -2.6, 2.6, 0.6, 1.6, z0 - 1.6, z0)                                   # vent slots through both halves
    g.box(-2.15, 2.15, -1.6, 1.6, rf - 1.0, rf + 0.2, STEEL)                             # handguard ferrule
    # trigger guard + pistol grip (wood-coloured synthetic on the 50.00)
    trigger_guard(g, -5.6, -8.0, rf + 14.6, rf + 20.8, BLK, hw=0.55)
    g.box(-0.18, 0.18, -7.2, -5.6, rf + 18.0, rf + 18.6, STEEL)                          # trigger
    pistol_grip(g, -5.6, -15.6, rf + 20.8, rf + 24.8, 0.34, WOOD, 1.45, grooves=True)
    # fixed stock: long and straight, steel butt plate
    g.side([(1.7, rr), (1.4, rr + 28.0), (-12.6, rr + 28.0), (-12.4, rr + 25.0), (-5.4, rr + 4.0), (-5.4, rr)], -1.95, 1.95, WOOD)
    g.box(-2.05, 2.05, -12.8, 1.6, rr + 27.6, rr + 29.0, STEEL)                           # butt plate
    g.cyl("x", -9.0, rr + 22.0, 0.55, -2.1, 2.1, STEEL)                                   # rear sling swivel
    g.box(-0.4, 0.4, -3.8, -3.4, gb + 4.0, gb + 6.0, STEEL)                               # front swivel band
    # charging handle on the LEFT, non-reciprocating: only the left hand moves it (bolt part)
    g.part = "bolt"
    g.box(-2.0, -1.45, 0.0, 0.9, rf + 2.0, rf + 6.0, STEEL)
    g.side([(0.0, rf + 2.0), (0.9, rf + 2.0), (0.9, rf + 3.4), (0.0, rf + 3.4)], -3.8, -1.9, STEEL)   # the folding knob, out to the side
    g.cyl("x", 0.45, rf + 2.7, 0.62, -4.4, -3.6, STEEL)
    # bolt carrier seen in the port: slams back on every shot, locks back on the empty mag (extra part)
    g.part = "extra"
    g.box(0.6, 1.25, -0.4, 1.2, rf + 9.0, rf + 17.0, STEEL)
    g.box(1.25, 1.4, 0.0, 0.8, rf + 11.0, rf + 14.5, GRY)                                 # extractor
    # 20-round steel magazine (front hook, rocked in)
    g.part = "mag"
    g.box(-1.15, 1.15, -12.0, -3.4, rf + 3.5, rf + 12.3, BLK, rot=("x", -0.06), pivot=(0, -3.4, rf + 8.0))
    for kk in range(4): g.paint("box", -1.25, 1.25, -11.0 + kk * 1.9, -10.4 + kk * 1.9, rf + 3.3, rf + 12.5, col=GRY)   # pressed ribs
    g.box(-1.35, 1.35, -12.8, -12.0, rf + 3.2, rf + 12.7, BLK)                            # floor plate
    g.box(-0.8, 0.8, -3.4, -2.8, rf + 4.0, rf + 11.6, BRASS)                              # the top round
    g.meta = dict(line=line, rear_z=rr - 2.0, eye=16, sight="iron", front_z=fsb, style="mag", anim="fal", hold_open=True,
                  cycle="carrier", carrier_axis=[0, 0, 1], carrier_travel=6.0, extra_pivot=[0, 0, 0],
                  eject=[1.8, 0.8, rf + 12.5], eject_dir=[1.0, 0.5, 0.1], eject_kind="rifle",
                  grip_r=[0, -10.0, rf + 24.0], grip_l=[0, -2.8, rf - 10.0], mag_pivot=[0, -3.6, rf + 7.5],
                  bolt_pivot=[0, 0, 0], bolt_axis=[0, 0, 1], bolt_travel=7.0, bolt_hand=[-3.9, 0.5, rf + 2.7], muzzle=[0, 0, L - 9.5])
    return g

RIFLES = {
    "M4": lambda: ar("m4"), "M110": lambda: ar("m110", True), "SCAR": scar, "G36C": g36c,
    "AK74": lambda: ak("ak74", "ak74"), "AKM": lambda: ak("akm", "akm"), "SAIGA": lambda: ak("saiga", "saiga"), "SVD": lambda: ak("svd", "svd"),
    "MP5": mp5, "UMP45": ump, "P90": p90, "MACHINEGUN": lambda: mg("m249", False), "M60": lambda: mg("m60", True),
    "M14": m14, "FAL": fal, "BARRETT": barrett, "SNIPER": lambda: boltgun("m24", "m24"), "AWM": lambda: boltgun("awm", "awm"), "MOSIN": lambda: boltgun("mosin", "mosin"),
}
