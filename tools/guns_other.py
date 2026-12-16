# Shotguns, launchers, flamethrower, detonator.
import math
from kit import *
from guns_rifles import rail, post, aperture, notch, dot_sight, curved_mag, pistol_grip, trigger_guard


def bead(g, z, line, col=BRASS):
    g.cyl("y", 0, z, 0.26, line - 0.55, line, col, segs=16)


# ---------------------------------------------------------------- pump guns: Remington 870, Mossberg 590M
def pump_gun(name, kind):
    g = Gun(name)
    m590 = kind == "590m"
    line = 2.75
    wood = WOOD if not m590 else POLY
    g.side([(-4.4, -12.0), (2.2, -12.0), (2.2, 6.0), (1.4, 8.0), (-4.4, 8.0)], -1.55, 1.55, BLK)   # receiver
    g.sub("box", 1.2, 2, -1.0, 1.4, -8.0, -2.0)                                    # ejection port
    g.box(-1.0, 1.0, 2.2, 2.4, -12.0, 6.0, BLK)
    for k in range(17): g.sub("box", -0.12, 0.12, 2.25, 2.5, -11.5 + k * 1.0, -11.0 + k * 1.0)   # receiver top groove
    L = -60.0
    g.cyl("z", 0, 0, 1.2, -12.0, L, BLK, segs=40)                                   # barrel
    g.sub("cyl", "z", 0, 0, 0.92, L - 1, L + 4)
    g.cyl("z", 0, -2.9, 1.15, -12.0, L + 8 if not m590 else -40.0, BLK)            # magazine tube
    if not m590:
        g.cyl("z", 0, -2.9, 1.25, L + 8, L + 9.5, BLK)                             # mag cap
        g.box(-0.5, 0.5, -1.9, -1.2, L + 9.0, L + 10.0, BLK)
    else:
        g.side([(1.2, -14.0), (2.2, -14.0), (2.2, -40.0), (1.2, -40.0)], -1.6, 1.6, BLK)   # vented heat shield
        for k in range(8): g.sub("box", -2, 2, 1.5, 2.3, -16.0 - k * 3, -14.8 - k * 3)
        g.side([(-4.4, -10.2), (-6.2, -10.2), (-6.2, -3.4), (-4.4, -3.4)], -1.6, 1.6, BLK)   # mag well
        g.sub("side", [(-3.0, -9.8), (-7, -9.8), (-7, -3.8), (-3.0, -3.8)], -1.4, 1.4)
    bead(g, L + 1.2, line)
    g.box(-0.3, 0.3, 1.1, line - 0.4, L + 0.9, L + 1.5, BLK)
    trigger_guard(g, -4.4, -7.0, -2.2, 4.0, BLK, hw=0.6)
    if not m590:
        # wood stock with a pistol-grip wrist
        g.side([(1.4, 8.0), (2.2, 40.0), (-12.4, 42.0), (-12.0, 38.0), (-6.0, 18.0), (-8.2, 13.0), (-4.4, 8.0)], -2.0, 2.0, WOOD)
        g.box(-2.1, 2.1, -12.6, 2.4, 41.0, 42.8, RUBBER)
    else:
        pistol_grip(g, -4.4, -14.0, 3.6, 7.6, 0.35, POLY, 1.5)
        g.cyl("z", 0, -0.8, 1.6, 8.0, 24.0, BLK)
        g.side([(1.8, 18.0), (2.2, 37.0), (-10.0, 37.0), (-10.0, 34.0), (-3.6, 26.0), (-2.6, 18.0)], -1.9, 1.9, POLY)
        g.sub("side", [(-2.2, 27.5), (-8.2, 34.5), (-8.2, 30.0), (-2.6, 25.0)], -3, 3)
    g.part = "bolt"                                                                   # the pump (forend + action bars)
    g.cyl("z", 0, -2.6, 2.35, -16.0, -32.0, wood, segs=40)
    for k in range(8): g.paint("box", -3, 3, -6, 0.5, -17.5 - k * 1.8, -16.9 - k * 1.8, col=WOODD if not m590 else BLK)   # grip rings
    g.sub("cyl", "z", 0, -2.9, 1.2, -33, -15)
    g.box(-1.45, -1.25, -2.2, -1.4, -16.0, -6.0, STEEL); g.box(1.25, 1.45, -2.2, -1.4, -16.0, -6.0, STEEL)
    if m590:
        g.part = "mag"
        curved_mag(g, -4.4, -10.0, 6.2, 14.0, 0, 1.3, POLY, base=POLY)
    # shotgun bead: the eye sits a little above the rib, looking down it at the bead (so it clears the comb)
    g.meta = dict(line=line, rear_z=6.0, eye=12, eye_lift=1.7, sight="iron", front_z=L + 1.2, style="mag" if m590 else "shells", pump=True,
                  grip_r=[0, -8.0 if not m590 else -9.0, 6.4], grip_l=[0, -3.2, -24.0], mag_pivot=[0, -4.4, -6.8],
                  bolt_pivot=[0, 0, 0], bolt_axis=[0, 0, 1], bolt_travel=9.0, bolt_hand=[0, -3.2, -24.0], muzzle=[0, 0, L - 0.5])
    return g


# ---------------------------------------------------------------- Benelli M4 (M1014)
def benelli():
    g = Gun("benelli")
    line = 6.0
    g.side([(-4.4, -13.0), (2.4, -13.0), (2.4, 10.0), (-4.4, 10.0)], -1.6, 1.6, BLK)
    rail(g, 1.05, 2.4, -11.0, 8.0, BLK)
    g.sub("box", 1.3, 2, -1.2, 1.6, -9.0, -2.0)
    g.cyl("z", 0, 0, 1.2, -13.0, -60.0, BLK); g.sub("cyl", "z", 0, 0, 0.92, -61, -56)
    g.cyl("z", 0, -2.9, 1.2, -13.0, -50.0, BLK)
    g.cyl("z", 0, -2.9, 2.5, -14.0, -34.0, POLY, segs=40)                          # forend
    g.sub("cyl", "z", 0, -2.9, 1.3, -35, -13)
    g.side([(-0.6, -52.0), (3.2, -53.0), (3.2, -55.0), (-0.6, -56.0)], -0.8, 0.8, BLK)   # front sight with wings
    post(g, -54.0, 3.2, line, BLK)
    g.box(-1.3, 1.3, 3.1, 3.8, 4.0, 7.0, BLK)
    aperture(g, 5.6, 3.8, line, BLK, r=0.6)                                        # ghost ring
    for sx in (-1, 1): g.box(sx * 1.0 - 0.3, sx * 1.0 + 0.3, 3.8, line + 1.0, 5.0, 6.2, BLK)
    trigger_guard(g, -4.4, -7.2, -2.0, 4.2, BLK, hw=0.6)
    pistol_grip(g, -4.4, -14.6, 3.6, 7.6, 0.38, POLY, 1.5, grooves=True)
    g.cyl("z", 1.2, -1.4, 0.6, 10.0, 30.0, BLK); g.cyl("z", -1.2, -1.4, 0.6, 10.0, 30.0, BLK)   # telescoping stock rails
    g.side([(2.2, 22.0), (2.6, 36.0), (-10.4, 36.0), (-10.4, 33.0), (-3.0, 26.0), (-2.6, 22.0)], -2.0, 2.0, POLY)
    g.sub("side", [(-2.6, 27.5), (-8.6, 33.5), (-8.6, 29.6), (-2.6, 25.0)], -3, 3)
    g.part = "bolt"
    g.side([(-0.4, -6.0), (0.8, -6.0), (0.8, -3.0), (-0.4, -3.0)], 1.6, 3.4, STEEL)
    g.meta = dict(line=line, rear_z=5.6, eye=15, sight="iron", front_z=-54.0, style="shells",
                  grip_r=[0, -9.0, 5.6], grip_l=[0, -3.4, -24.0], bolt_pivot=[0, 0, 0], bolt_axis=[0, 0, 1], bolt_travel=7.0,
                  bolt_hand=[2.6, 0.2, -4.5], muzzle=[0, 0, -60.5])
    return g


# ---------------------------------------------------------------- Kel-Tec KSG (bullpup pump, twin tubes)
def ksg():
    g = Gun("ksg")
    line = 7.5
    g.side([(-7.4, -12.0), (3.0, -12.0), (3.0, 32.0), (-2.0, 33.0), (-9.6, 32.0), (-9.6, 28.0), (-7.4, 24.0)], -2.0, 2.0, POLY)   # bullpup shell
    rail(g, 1.05, 3.0, -30.0, 28.0, BLK)
    g.box(-1.3, 1.3, 3.0, 3.7, -32.0, -12.0, BLK)
    g.cyl("z", 0, 0, 1.25, -12.0, -48.0, BLK); g.sub("cyl", "z", 0, 0, 0.92, -49, -44)
    g.cyl("z", 1.2, -3.0, 1.15, -12.0, -40.0, BLK); g.cyl("z", -1.2, -3.0, 1.15, -12.0, -40.0, BLK)   # twin tubes
    pistol_grip(g, -6.0, -15.6, -6.4, -2.6, 0.30, POLY, 1.5)
    trigger_guard(g, -6.0, -8.8, -10.0, -4.4, POLY, hw=0.6)
    g.box(-1.0, 1.0, 3.7, 4.6, -30.0, -27.6, BLK); post(g, -28.8, 4.6, line, BLK)
    g.box(-1.3, 1.3, 3.7, 4.6, 10.0, 12.6, BLK); aperture(g, 11.3, 4.6, line, BLK)
    g.part = "bolt"
    g.cyl("z", 0, -3.0, 2.7, -18.0, -34.0, POLY, segs=40)
    g.sub("cyl", "z", 1.2, -3.0, 1.2, -35, -16); g.sub("cyl", "z", -1.2, -3.0, 1.2, -35, -16)
    g.side([(-5.0, -24.0), (-11.0, -24.6), (-11.0, -21.4), (-5.0, -21.0)], -1.4, 1.4, POLY)   # vertical fore grip
    g.meta = dict(line=line, rear_z=11.3, eye=15, sight="iron", front_z=-28.8, style="shells", pump=True,
                  grip_r=[0, -10.0, -3.0], grip_l=[0, -8.0, -22.8], bolt_pivot=[0, 0, 0], bolt_axis=[0, 0, 1], bolt_travel=9.0,
                  bolt_hand=[0, -8.0, -22.8], muzzle=[0, 0, -48.5])
    return g


# ---------------------------------------------------------------- AA-12 (drum)
def aa12():
    g = Gun("aa12")
    line = 9.0
    g.side([(-4.6, -26.0), (3.4, -26.0), (3.4, 30.0), (-4.6, 30.0)], -2.2, 2.2, POLY)   # one-piece body
    g.side([(-4.6, 22.0), (-12.0, 30.0), (-12.0, 34.0), (-4.6, 34.0)], -2.2, 2.2, POLY)
    g.box(-2.3, 2.3, -12.4, -11.6, 30.0, 34.0, RUBBER)
    for k in range(6): g.sub("box", -3, 3, -1.0, 1.8, -24.0 + k * 3.0, -22.6 + k * 3.0)
    g.cyl("z", 0, 0, 1.3, -26.0, -46.0, BLK); g.sub("cyl", "z", 0, 0, 0.92, -47, -42)
    g.side([(3.4, -6.0), (7.4, -5.0), (7.4, 18.0), (3.4, 20.0), (3.4, 15.0), (5.6, 14.0), (5.6, -1.0), (3.4, -2.0)], -1.2, 1.2, POLY)   # carry handle
    g.sub("box", -1.0, 1.0, 5.4, 9.0, -27.0, 15.0)                                   # sight channel through the handle
    g.box(-1.0, 1.0, 3.4, 4.4, -24.6, -22.2, BLK); post(g, -23.4, 4.4, line, BLK)
    g.box(-1.3, 1.3, 7.4, 7.8, 15.0, 17.6, BLK); aperture(g, 16.3, 7.8, line, BLK)
    trigger_guard(g, -4.6, -7.4, -2.0, 4.4, POLY, hw=0.6)
    pistol_grip(g, -4.6, -15.0, 3.6, 7.6, 0.32, POLY, 1.6)
    g.part = "bolt"
    g.side([(-0.4, -10.0), (0.8, -10.0), (0.8, -7.6), (-0.4, -7.6)], 2.2, 3.8, STEEL)
    g.part = "mag"                                                                      # 20-round drum
    g.cyl("x", -12.4, -9.0, 7.4, -2.4, 2.4, POLY, segs=48)
    g.box(-1.8, 1.8, -5.4, -4.6, -12.0, -5.6, POLY)
    g.cyl("x", -12.4, -9.0, 1.6, -2.7, 2.7, BLK)
    g.meta = dict(line=line, rear_z=16.3, eye=15, sight="iron", front_z=-23.4, style="mag",
                  grip_r=[0, -9.4, 5.6], grip_l=[0, -4.0, -20.0], mag_pivot=[0, -4.6, -8.8], bolt_pivot=[0, 0, 0], bolt_axis=[0, 0, 1],
                  bolt_travel=7.0, bolt_hand=[3.0, 0.2, -8.8], muzzle=[0, 0, -46.5])
    return g


# ---------------------------------------------------------------- Milkor M32 MGL: six-shot revolving 40 mm (wound by twisting the cylinder)
def m32():
    g = Gun("m32")
    line = 9.0
    n = 6
    cc = (0.0, -4.9, -9.0)          # cylinder axis (x, y) and mid z: the top chamber lines up with the bore
    g.cyl("z", 0, 0, 2.4, -18.0, -36.0, BLK, segs=48)                              # rifled 40 mm barrel
    g.sub("cyl", "z", 0, 0, 2.05, -37, -17)
    for k in range(6): g.box(-2.5, 2.5, -0.3, 0.3, -20 - k * 2.6, -19.2 - k * 2.6, BLK, rot=("z", k * 0.52))
    # frame: top strap over the cylinder, front plate, rear standing breech
    g.box(-1.2, 1.2, 2.2, 3.6, -18.5, 3.0, BLK)
    rail(g, 1.05, 3.6, -18.0, 2.0, BLK)
    g.cyl("z", 0, -4.9, 6.4, -17.0, -18.5, BLK, segs=64); g.sub("cyl", "z", 0, 0, 2.05, -19, -16)
    g.cyl("z", 0, -4.9, 6.4, -0.6, 1.0, BLK, segs=64)
    g.box(-1.0, 1.0, -12.4, -11.0, -18.5, 1.0, BLK)                                # bottom strap
    from guns_rifles import notch, post
    notch(g, 0.5, 4.3, 5.4, BLK, hw=1.1); post(g, -8.5, 4.3, 5.4, BLK)
    trigger_guard(g, -5.4, -8.4, -0.6, 5.0, BLK, hw=0.6)
    pistol_grip(g, -5.4, -15.6, 3.8, 7.8, 0.32, POLY, 1.6)
    g.box(-1.2, 1.2, -2.4, 3.0, 1.0, 8.0, BLK)
    g.cyl("z", 0, 0.6, 1.4, 8.0, 26.0, BLK)                                        # stock tube
    g.side([(2.0, 18.0), (2.4, 34.0), (-10.0, 34.0), (-10.0, 31.0), (-3.0, 24.0), (-2.4, 18.0)], -1.8, 1.8, POLY)
    g.side([(-11.8, -26.0), (-18.0, -25.4), (-18.0, -22.4), (-11.8, -22.0)], -1.4, 1.4, POLY)   # fore grip
    g.box(-1.2, 1.2, -12.4, -11.0, -27.0, -18.5, BLK)
    # the cylinder: six chambers evenly round its axis, a 40 mm round in each (brass case, olive projectile)
    g.part = "extra"
    cx, cy, cz = cc
    g.cyl("z", cx, cy, 6.1, -16.8, -0.8, GUNM, segs=72)
    for k in range(n):
        a = 2 * math.pi * k / n + math.pi / 2
        px, py = cx + math.cos(a) * 4.9, cy + math.sin(a) * 4.9
        g.sub("cyl", "z", px, py, 2.1, -17.5, 0.0, segs=40)                        # chamber
        fa = a + math.pi / n
        g.sub("cyl", "z", cx + math.cos(fa) * 6.4, cy + math.sin(fa) * 6.4, 0.9, -15.5, -2.0, segs=24)   # flutes
    for k in range(n):                                                              # a 40 mm round in each chamber
        a = 2 * math.pi * k / n + math.pi / 2
        px, py = cx + math.cos(a) * 4.9, cy + math.sin(a) * 4.9
        g.cyl("z", px, py, 2.0, -16.6, -6.0, OD, segs=40)                          # olive projectile seen from the front
        g.cyl("z", px, py, 1.2, -16.75, -16.5, GUNM, segs=32)                      # fuze nose
        g.cyl("z", px, py, 2.05, -6.0, -0.9, BRASS, segs=40)                       # aluminium/brass case
        g.cyl("z", px, py, 2.25, -0.9, -0.6, BRASS, segs=40)                       # rim at the back of the cylinder
        g.cyl("z", px, py, 0.45, -0.6, -0.5, DBRASS, segs=16)                      # primer
    g.cyl("z", cx, cy, 1.0, -17.4, -0.2, STEEL)
    g.meta = dict(line=5.4, rear_z=0.5, front_z=-8.5, eye=13, sight="iron", style="m32",
                  grip_r=[0, -9.6, 6.0], grip_l=[0, -15.0, -24.0], extra_pivot=[-4.0, -11.0, -9.0], cyl_center=list(cc), cyl_n=n,
                  muzzle=[0, 0, -36.5])
    return g


# ---------------------------------------------------------------- RPG-7
def rpg7():
    g = Gun("rpg7")
    line = 6.5
    g.cyl("z", 0, 0, 2.0, -48.0, 46.0, RPGG, segs=40)                              # launch tube
    g.sub("cyl", "z", 0, 0, 1.6, -50, 48)
    g.cyl("z", 0, 0, 2.8, -6.0, 18.0, WOOD, segs=40)                               # wooden heat guard
    for z in (-6.0, 18.0): g.cyl("z", 0, 0, 3.0, z - 0.6, z + 0.6, BLK)
    g.cyl("z", 0, 0, 3.2, 46.0, 58.0, RPGG, segs=48, r2=2.0)                       # blast cone
    g.sub("cyl", "z", 0, 0, 2.6, 47.0, 60.0, r2=1.6)
    pistol_grip(g, -2.0, -13.0, 1.0, 4.6, 0.25, POLY, 1.3)
    trigger_guard(g, -2.0, -4.8, -3.0, 1.2, BLK, hw=0.5)
    pistol_grip(g, -2.0, -12.0, -14.0, -10.6, 0.25, POLY, 1.3)
    g.box(-0.8, 0.8, 1.8, 3.6, -30.0, -28.4, BLK); post(g, -29.2, 3.6, line, BLK, ears=False)   # folding front leaf
    g.box(-1.0, 1.0, 1.8, 3.6, -7.0, -4.6, BLK); notch(g, -5.8, 3.6, line, BLK, hw=1.0)
    g.box(-2.6, -2.0, -0.6, 1.6, -18.0, -10.0, BLK)                                # optic bracket
    g.part = "mag"                                                                  # PG-7V round sticking out of the muzzle
    g.cyl("z", 0, 0, 1.45, -30.0, -48.0, RPGG, segs=32)                            # booster tail (inside the tube once loaded)
    g.cyl("z", 0, 0, 1.1, -27.0, -30.0, BLK, segs=24)
    g.cyl("z", 0, 0, 1.55, -48.0, -58.0, WARH)
    g.cyl("z", 0, 0, 4.25, -58.0, -70.0, WARH, segs=48)
    g.cyl("z", 0, 0, 4.25, -70.0, -80.0, WARH, segs=48, r2=0.9)
    g.cyl("z", 0, 0, 0.6, -80.0, -84.0, WARH)
    g.paint("cyl", "z", 0, 0, 4.4, -58.0, -59.0, col=BLK)
    g.meta = dict(line=line, rear_z=-5.8, eye=22, sight="iron", front_z=-29.2, style="rpg",
                  grip_r=[0, -7.0, 3.2], grip_l=[0, -7.0, -12.0], mag_pivot=[0, 0, -48.0], muzzle=[0, 0, -48.0])
    return g


# ---------------------------------------------------------------- flamethrower wand
def flame():
    g = Gun("flame")
    g.cyl("z", 0, 0, 1.5, -14.0, 22.0, BLK)                                        # wand
    g.cyl("z", 0, 0, 2.3, -14.0, -42.0, GRY, segs=40)
    g.cyl("z", 0, 0, 1.2, -42.0, -54.0, BLK); g.sub("cyl", "z", 0, 0, 0.7, -55, -50)
    g.cyl("z", 0, -2.4, 0.8, -40.0, -52.0, STEEL)                                  # igniter
    g.box(-0.6, 0.6, -3.4, -2.6, -53.0, -52.0, RED)
    pistol_grip(g, -1.5, -13.0, 4.0, 7.6, 0.30, POLY, 1.4)
    trigger_guard(g, -1.5, -4.4, -1.6, 4.2, BLK, hw=0.5)
    pistol_grip(g, -1.5, -11.0, -24.0, -20.6, 0.30, POLY, 1.4)
    g.box(-1.6, 1.6, 2.3, 3.6, -36.0, -12.0, BLK)                                  # heat shield
    for k in range(6): g.sub("box", -2, 2, 2.6, 3.8, -34.0 + k * 3.6, -32.4 + k * 3.6)
    g.cyl("x", -7.0, 20.0, 1.0, -6.0, 0.0, RUBBER)
    g.part = "mag"
    g.cyl("z", 0, -8.0, 3.0, -14.0, -3.0, OD)
    g.cyl("z", 0, -8.0, 1.0, -3.0, -1.0, STEEL)
    g.meta = dict(line=4.0, rear_z=4.0, eye=22, sight="none", style="mag",
                  grip_r=[0, -7.0, 6.4], grip_l=[0, -6.0, -21.6], mag_pivot=[0, -6.0, -8.5], muzzle=[0, 0, -54.5])
    return g


# ---------------------------------------------------------------- dead man's switch
def detonator():
    g = Gun("detonator")
    g.cyl("y", 0, 0, 1.7, -9.0, 0.0, RUBBER, segs=40)
    for k in range(5): g.cyl("y", 0, 0, 1.85, -8.0 + k * 1.6, -7.5 + k * 1.6, BLK, segs=40)
    g.cyl("y", 0, 0, 1.9, 0.0, 1.0, GUNM, segs=40)
    g.box(-1.5, 1.5, 1.0, 1.3, -1.6, 1.6, STEEL)
    g.box(-1.5, 1.5, 1.3, 4.0, 1.4, 1.7, STEEL)                                    # flip guard (up)
    for k in range(16):                                                             # coiled wire away to the vest
        a = k * 0.8
        g.cyl("z", math.cos(a) * 1.0, -9.6 - k * 0.6, 0.35, 0.4 + math.sin(a) * 1.0, 1.2 + math.sin(a) * 1.0, RUBBER if k % 5 else RED)
    g.part = "bolt"
    g.cyl("y", 0, 0, 0.95, 1.0, 1.9, RED, segs=32)                                 # the button
    g.meta = dict(line=4.0, rear_z=0, eye=34, sight="none", style="none", detonator=True,
                  grip_r=[0, -4.5, 0], grip_l=[-30, -60, 10], bolt_pivot=[0, 0, 0], bolt_axis=[0, -1, 0], bolt_travel=0.5, muzzle=[0, 0, -2])
    return g


OTHER = {"SHOTGUN": lambda: pump_gun("r870", "870"), "M590": lambda: pump_gun("m590m", "590m"), "BENELLI": benelli, "KSG": ksg, "AA12": aa12,
         "M32": m32, "RPG7": rpg7, "FLAME": flame, "KAMIKAZE": detonator}
