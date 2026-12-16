# First-person reload / cycling animations for VoxWar, keyed in Blender and baked to JSON.
# Each style is an Action on an Empty with one custom property per channel; Blender's Bezier F-curves (auto-clamped
# handles, BACK easing for slaps and settles, QUAD for things dropping away) give the motion its weight. Every channel
# is then sampled at 121 points over the normalised animation time; timeline markers become sound events.
#
# Channels
#   gpx gpy gpz  gun offset in view space (m)        grx gry grz  gun rotation (rad: pitch, yaw, roll)
#   mpx mpy mpz  magazine offset, gun space (cm)     mrx mry mrz  magazine rotation      mvis  magazine visible (0/1)
#   bolt         bolt / slide / pump / feed cover (0..1 of travel)   blift  bolt handle lift (rad)   ext  cylinder (rad)
#   lw0..lw5     left hand target weights: rest grip, magazine, pouch (off screen), bolt, cylinder, loading port
#   lox loy loz  left hand nudge (m, view)           rw0 rw3  right hand weights: grip, bolt   rox roy roz
import bpy, json, sys, os

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "/home/claude/game/anims/vm_anims.json"
N = 120
DEFAULTS = {"lw0": 1.0, "rw0": 1.0, "mvis": 1.0}

scene = bpy.context.scene
scene.frame_start = 0
scene.frame_end = N


def new_action(name):
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o, do_unlink=True)
    for m in list(scene.timeline_markers):
        scene.timeline_markers.remove(m)
    ob = bpy.data.objects.new(name, None)
    scene.collection.objects.link(ob)
    return ob


def key(ob, ch, pts, ease=None):
    """pts: list of (t 0..1, value) or (t, value, interp) with interp in BEZIER / BACK / QUAD / CONSTANT / LINEAR"""
    ob[ch] = float(pts[0][1])
    for p in pts:
        t, v = p[0], p[1]
        ob[ch] = float(v)
        ob.keyframe_insert(data_path='["%s"]' % ch, frame=t * N)
    # interpolation of each key (applies to the segment that starts at it)
    fc = None
    ad = ob.animation_data
    act = ad.action
    for f in iter_fcurves(act):
        if f.data_path == '["%s"]' % ch:
            fc = f
    for i, p in enumerate(pts):
        kp = fc.keyframe_points[i]
        mode = p[2] if len(p) > 2 else (ease or "BEZIER")
        if mode == "BACK":
            kp.interpolation = "BACK"; kp.easing = "EASE_OUT"; kp.back = 1.4
        elif mode == "QUAD":
            kp.interpolation = "QUAD"; kp.easing = "EASE_IN"
        elif mode == "SINE":
            kp.interpolation = "SINE"; kp.easing = "EASE_IN_OUT"
        else:
            kp.interpolation = mode
        kp.handle_left_type = "AUTO_CLAMPED"; kp.handle_right_type = "AUTO_CLAMPED"
    fc.update()
    return fc


def iter_fcurves(act):
    # Blender 4.4+ layered actions keep curves in channelbags; older ones in action.fcurves
    if hasattr(act, "fcurves") and len(getattr(act, "fcurves", [])):
        for f in act.fcurves:
            yield f
        return
    for layer in getattr(act, "layers", []):
        for strip in layer.strips:
            for bag in getattr(strip, "channelbags", []):
                for f in bag.fcurves:
                    yield f


def marker(name, t):
    scene.timeline_markers.new(name, frame=int(round(t * N)))


def bake(ob):
    out = {}
    act = ob.animation_data.action
    for f in iter_fcurves(act):
        ch = f.data_path[2:-2]
        out[ch] = [round(f.evaluate(i), 5) for i in range(N + 1)]
    ev = sorted([[m.frame / N, m.name.split(".")[0]] for m in scene.timeline_markers])
    return {"n": N + 1, "ch": out, "ev": ev}


def hands(ob, side, seq):
    """seq: list of (t, mode) - the hand moves between targets; weights crossfade over each segment"""
    modes = sorted(set(m for _, m in seq) | {0})
    for m in modes:
        key(ob, "%sw%d" % (side, m), [(t, 1.0 if mm == m else 0.0) for t, mm in seq], "SINE")


STYLES = {}

# ---------------------------------------------------------------- rifle magazine change (also SMGs, LMG box mags)
def mag_style(name, top=False, bolt_first=False, rock=False, end=None, hk_lock=False):
    """magazine change. rock: AK / M14 style (front-hooked mag rocked out and in). end: None (rounds left - no charging),
    'rack' (pull the charging handle / pump), 'release' (slap the bolt catch: the locked-back carrier runs home),
    'hk' (cocking handle was locked back at the start; slapped down at the end)"""
    ob = new_action(name)
    o = 0.12 if (bolt_first or hk_lock) else 0.0
    s = 0.76 if bolt_first else (0.80 if hk_lock else 1.0)
    if end is None and not bolt_first: s = min(s, 1.0)
    T = lambda t: o + t * s
    d = 1.0 if top else -1.0
    roll = 0.25 if top else -0.5
    if end == "fal":   # rolls back the other way at the end so the left side (charging handle) faces the left hand
        key(ob, "grz", [(0, 0), (T(0.10), roll * 1.08, "BACK"), (T(0.14), roll), (T(0.24), roll * 0.92), (T(0.62), roll), (T(0.72), 0.12), (T(0.86), 0.18), (1, 0, "BACK")])
    else:
        key(ob, "grz", [(0, 0), (T(0.10), roll * 1.08, "BACK"), (T(0.14), roll), (T(0.24), roll * 0.92), (T(0.62), roll), (T(0.70), roll * 0.55), (T(0.86), roll * 0.5), (1, 0, "BACK")])
    key(ob, "grx", [(0, 0), (T(0.10), 0.15), (T(0.20), 0.2), (T(0.42), 0.12), (T(0.62), 0.16), (T(0.66), 0.1), (T(0.86), 0.08), (1, 0)])
    key(ob, "gry", [(0, 0), (T(0.10), 0.06), (T(0.70), 0.05), (T(0.78), 0.18 if end in ("rack", "fal") else 0.02), (T(0.86), 0.16 if end in ("rack", "fal") else 0.0), (1, 0)])
    key(ob, "gpx", [(0, 0), (T(0.10), -0.055), (T(0.70), -0.05), (T(0.86), -0.03), (1, 0)])
    key(ob, "gpy", [(0, 0), (T(0.10), -0.03), (T(0.16), -0.042), (T(0.22), -0.034), (T(0.60), -0.036), (T(0.64), -0.024, "BACK"), (T(0.68), -0.032), (T(0.86), -0.02), (1, 0, "BACK")])
    key(ob, "gpz", [(0, 0), (T(0.10), 0.02), (T(0.76), 0.02), (T(0.82), 0.035), (T(0.855), 0.018, "BACK"), (1, 0)])
    if rock:
        # thumb the lever, rock the mag forward out of the well, drop it; new one hooked in front first, rocked back till it clicks
        key(ob, "mrx", [(T(0.13), 0), (T(0.20), 0.38), (T(0.26), 0.45), (T(0.34), 0.9, "QUAD"), (T(0.41), 0, "CONSTANT"), (T(0.42), 0.6), (T(0.55), 0.38), (T(0.58), 0.36), (T(0.64), 0, "BACK")])
        key(ob, "mpy", [(T(0.13), 0), (T(0.20), d * 0.8), (T(0.26), d * 6), (T(0.34), d * 60, "QUAD"), (T(0.41), d * 60, "CONSTANT"), (T(0.42), d * 26), (T(0.55), d * 1.2), (T(0.64), 0)])
        key(ob, "mpz", [(T(0.13), 0), (T(0.26), -2.5), (T(0.41), 0, "CONSTANT"), (T(0.42), -6), (T(0.55), -1.8), (T(0.64), 0)])
    else:
        key(ob, "mpy", [(T(0.13), 0), (T(0.155), d * 1.2), (T(0.17), d * 0.8), (T(0.24), d * 7), (T(0.34), d * 60, "QUAD"), (T(0.41), d * 60, "CONSTANT"),
                        (T(0.42), d * 30), (T(0.56), d * 4.5), (T(0.59), d * 3.8), (T(0.64), 0, "BACK")])
        key(ob, "mpz", [(T(0.13), 0), (T(0.34), (3 if top else -1.5)), (T(0.41), 0, "CONSTANT"), (T(0.42), (8 if top else -3)), (T(0.58), (2 if top else -0.7)), (T(0.64), 0)])
        key(ob, "mrx", [(T(0.14), 0), (T(0.24), -0.22 * d), (T(0.34), -0.7 * d, "QUAD"), (T(0.41), 0, "CONSTANT"), (T(0.42), -0.5 * d), (T(0.58), -0.14 * d), (T(0.60), -0.1 * d), (T(0.64), 0)])
    key(ob, "mrz", [(T(0.24), 0), (T(0.34), 0.5, "QUAD"), (T(0.41), 0, "CONSTANT"), (T(0.42), 0.15), (T(0.58), 0.0)])
    key(ob, "mvis", [(0, 1, "CONSTANT"), (T(0.33), 0, "CONSTANT"), (T(0.42), 1, "CONSTANT")])
    lseq = [(0, 0), (T(0.11), 1), (T(0.24), 1), (T(0.36), 2), (T(0.42), 2), (T(0.64), 1), (T(0.70), 1)]
    key(ob, "loy", [(T(0.12), 0), (T(0.15), 0.006), (T(0.17), -0.004), (T(0.60), 0), (T(0.635), 0.018), (T(0.645), -0.006, "BACK"), (T(0.70), 0)])
    marker("mag_out", T(0.15)); marker("pouch", T(0.32)); marker("pouch", T(0.43)); marker("mag_in", T(0.60)); marker("mag_slap", T(0.64))
    if end == "rack":
        key(ob, "bolt", [(T(0.76), 0), (T(0.80), 0.4), (T(0.825), 1.0), (T(0.845), 1.0, "CONSTANT"), (T(0.86), 0, "BACK")])
        lseq += [(T(0.76), 3), (T(0.855), 3), (T(0.93), 0), (1, 0)]
        key(ob, "loz", [(T(0.76), 0), (T(0.82), 0.012), (T(0.86), 0)])
        marker("bolt_back", T(0.81)); marker("bolt_fwd", T(0.855))
    elif end == "fal":
        # FAL: the carrier is locked back on the empty mag; the left hand reaches over the top to the left-side charging handle,
        # pulls it a touch further back and lets go - handle and carrier run home together
        key(ob, "carrier", [(0, 1, "CONSTANT"), (T(0.835), 1, "CONSTANT"), (T(0.86), 0, "BACK")])
        key(ob, "bolt", [(T(0.76), 0), (T(0.80), 0.7), (T(0.83), 1.0), (T(0.845), 1.0, "CONSTANT"), (T(0.86), 0, "BACK")])
        lseq += [(T(0.74), 3), (T(0.855), 3), (T(0.93), 0), (1, 0)]
        key(ob, "loz", [(T(0.76), 0), (T(0.82), 0.014), (T(0.86), 0)])
        key(ob, "lox", [(T(0.74), 0), (T(0.80), -0.006), (T(0.86), 0)])
        marker("bolt_back", T(0.81)); marker("bolt_fwd", T(0.86))
    elif end == "release":
        # the carrier was locked back on the empty mag: a slap on the bolt catch and it slams home
        key(ob, "carrier", [(0, 1, "CONSTANT"), (T(0.78), 1, "CONSTANT"), (T(0.80), 0, "BACK")])
        lseq += [(T(0.74), 6), (T(0.80), 6), (T(0.90), 0), (1, 0)]
        key(ob, "lox", [(T(0.74), 0), (T(0.78), 0.012), (T(0.80), -0.004), (T(0.84), 0)])
        marker("bolt_fwd", T(0.80))
    elif end == "hk":
        key(ob, "bolt", [(0.0, 0), (0.05, 1.0), (0.08, 1.0), (0.10, 0.92), (T(0.78), 0.92, "CONSTANT"), (T(0.80), 0, "BACK")])   # pulled, locked in the notch, slapped
        lseq = [(0, 0), (0.03, 3), (0.11, 3)] + [(T(t), m) for t, m in lseq[1:]] + [(T(0.74), 3), (T(0.80), 3), (T(0.90), 0), (1, 0)]
        marker("bolt_back", 0.05); marker("bolt_fwd", T(0.80))
    else:
        lseq += [(T(0.86), 0), (1, 0)]
    if bolt_first:
        key(ob, "blift", [(0.0, 0), (0.06, -1.1), (0.89, -1.1, "CONSTANT"), (0.96, 0, "BACK")])
        key(ob, "bolt", [(0.04, 0), (0.11, 1), (0.84, 1, "CONSTANT"), (0.90, 0)])
        hands(ob, "r", [(0, 0), (0.04, 3), (0.12, 3), (0.18, 0), (0.80, 0), (0.84, 3), (0.96, 3), (1, 0)])
        lseq = [(0, 0), (T(0.11), 1), (T(0.24), 1), (T(0.36), 2), (T(0.42), 2), (T(0.64), 1), (T(0.70), 1), (0.9, 0), (1, 0)]
        marker("bolt_up", 0.05); marker("bolt_back", 0.11); marker("bolt_fwd", 0.88); marker("bolt_down", 0.95)
    hands(ob, "l", lseq)
    STYLES[name] = bake(ob)

mag_style("mag"); mag_style("mag_e", end="rack")
mag_style("ar"); mag_style("ar_e", end="release")
mag_style("ak", rock=True); mag_style("ak_e", rock=True, end="rack")
mag_style("m14", rock=True); mag_style("m14_e", rock=True, end="rack")
mag_style("hk"); mag_style("hk_e", end="hk", hk_lock=True)
mag_style("fal", rock=True); mag_style("fal_e", rock=True, end="fal")
mag_style("topmag", top=True); mag_style("topmag_e", top=True, end="rack")
mag_style("boltmag", bolt_first=True)

# ---------------------------------------------------------------- pistol: thumb the release, mag drops, slide rack
ob = new_action("pistol")
key(ob, "grz", [(0, 0), (0.09, -0.4, "BACK"), (0.16, -0.32), (0.84, -0.34), (1, 0, "BACK")])
key(ob, "grx", [(0, 0), (0.09, 0.24), (0.30, 0.2), (0.62, 0.22), (0.72, 0.12), (0.84, 0.1), (1, 0)])
key(ob, "gpx", [(0, 0), (0.09, -0.035), (0.84, -0.03), (1, 0)])
key(ob, "gpy", [(0, 0), (0.09, 0.0), (0.60, 0.004), (0.635, 0.016, "BACK"), (0.67, 0.006), (1, 0)])
key(ob, "gpz", [(0, 0), (0.09, 0.04), (0.74, 0.05), (0.79, 0.07), (0.83, 0.045, "BACK"), (1, 0)])
key(ob, "mpy", [(0.07, 0), (0.11, -3), (0.25, -60, "QUAD"), (0.33, -60, "CONSTANT"), (0.34, -26), (0.56, -3.5), (0.59, -2.8), (0.64, 0, "BACK")])
key(ob, "mrx", [(0.07, 0), (0.25, 0.4, "QUAD"), (0.33, 0, "CONSTANT"), (0.34, 0.35), (0.56, 0.08), (0.64, 0)])
key(ob, "mvis", [(0, 1, "CONSTANT"), (0.25, 0, "CONSTANT"), (0.34, 1, "CONSTANT")])
key(ob, "bolt", [(0.72, 0), (0.77, 1), (0.80, 1, "CONSTANT"), (0.815, 0, "BACK")])
key(ob, "bolt_e", [(0.0, 1, "CONSTANT"), (0.76, 1), (0.80, 1, "CONSTANT"), (0.815, 0, "BACK")])   # reloading from empty: slide was locked back
hands(ob, "l", [(0, 0), (0.12, 2), (0.34, 2), (0.58, 1), (0.66, 1), (0.71, 3), (0.815, 3), (0.92, 0), (1, 0)])
key(ob, "loy", [(0.58, 0), (0.63, 0.02), (0.645, 0.0, "BACK")])
key(ob, "loz", [(0.71, 0), (0.78, 0.02), (0.815, 0)])
marker("mag_out", 0.09); marker("pouch", 0.24); marker("mag_in", 0.61); marker("mag_slap", 0.64); marker("slide", 0.775); marker("slide_fwd", 0.815)
STYLES["pistol"] = bake(ob)

# ---------------------------------------------------------------- bolt action, rounds one at a time (M24)
ob = new_action("bolt")
key(ob, "blift", [(0.0, 0), (0.07, -1.1), (0.86, -1.1, "CONSTANT"), (0.94, 0, "BACK")])
key(ob, "bolt", [(0.05, 0), (0.13, 1), (0.80, 1, "CONSTANT"), (0.87, 0)])
key(ob, "grz", [(0, 0), (0.15, 0.32, "BACK"), (0.78, 0.30), (0.9, 0, "BACK")])
key(ob, "grx", [(0, 0), (0.15, 0.09), (0.78, 0.08), (0.9, 0)])
key(ob, "gpy", [(0, 0), (0.15, -0.02), (0.78, -0.02), (0.9, 0)])
hands(ob, "r", [(0, 0), (0.05, 3), (0.14, 3), (0.2, 0), (0.76, 0), (0.80, 3), (0.94, 3), (1, 0)])
seq = [(0, 0)]
for c in range(4):
    t0 = 0.16 + c * 0.15
    seq += [(t0, 2), (t0 + 0.08, 5), (t0 + 0.11, 5)]
    marker("shell", t0 + 0.095)
seq += [(0.80, 0), (1, 0)]
hands(ob, "l", seq)
key(ob, "loy", sum([[(0.16 + c * 0.15 + 0.08, 0), (0.16 + c * 0.15 + 0.095, -0.012), (0.16 + c * 0.15 + 0.11, 0)] for c in range(4)], []))
key(ob, "mvis", [(0, 0, "CONSTANT")])
marker("bolt_up", 0.04); marker("bolt_back", 0.12); marker("pouch", 0.2); marker("bolt_fwd", 0.85); marker("bolt_down", 0.93)
STYLES["bolt"] = bake(ob)

# ---------------------------------------------------------------- Mosin: stripper clip (rounds pressed down into the magazine, empty clip flicked out)
ob = new_action("mosin")
key(ob, "blift", [(0.0, 0), (0.07, -1.1), (0.86, -1.1, "CONSTANT"), (0.94, 0, "BACK")])
key(ob, "bolt", [(0.05, 0), (0.13, 1), (0.80, 1, "CONSTANT"), (0.87, 0)])
key(ob, "grz", [(0, 0), (0.15, 0.30, "BACK"), (0.78, 0.30), (0.9, 0)])
key(ob, "grx", [(0, 0), (0.15, 0.12), (0.78, 0.12), (0.9, 0)])
key(ob, "gpy", [(0, 0), (0.15, -0.015), (0.78, -0.015), (0.9, 0)])
# rounds + clip arrive together from above, drop into the guide, thumb strips the rounds down out of sight
key(ob, "mvis", [(0, 0, "CONSTANT"), (0.30, 1, "CONSTANT"), (0.64, 0, "CONSTANT")])
key(ob, "xvis", [(0, 0, "CONSTANT"), (0.30, 1, "CONSTANT"), (0.74, 0, "CONSTANT")])
key(ob, "mpy", [(0.30, 9), (0.40, 0, "BACK"), (0.46, 0), (0.50, -1.6), (0.53, -1.8), (0.57, -4.2), (0.60, -4.5), (0.63, -7.5)])
key(ob, "mpx", [(0.30, -3), (0.40, 0)])
key(ob, "xpy", [(0.30, 9), (0.40, 0, "BACK"), (0.65, 0), (0.70, 5, "QUAD"), (0.74, 14, "QUAD")])
key(ob, "xpx", [(0.30, -3), (0.40, 0), (0.65, 0), (0.74, 12, "QUAD")])
key(ob, "ext", [(0.65, 0), (0.74, -1.4, "QUAD")])
hands(ob, "r", [(0, 0), (0.05, 3), (0.14, 3), (0.2, 0), (0.76, 0), (0.80, 3), (0.94, 3), (1, 0)])
hands(ob, "l", [(0, 0), (0.16, 2), (0.28, 2), (0.34, 1), (0.62, 1), (0.66, 4), (0.70, 4), (0.80, 0), (1, 0)])
key(ob, "loy", [(0.46, 0), (0.50, -0.016), (0.53, -0.012), (0.57, -0.04), (0.60, -0.042), (0.63, -0.06), (0.66, 0)])
marker("bolt_up", 0.04); marker("bolt_back", 0.12); marker("pouch", 0.22); marker("clip", 0.40); marker("shell", 0.51); marker("shell", 0.58)
marker("clip_out", 0.68); marker("bolt_fwd", 0.85); marker("bolt_down", 0.93)
STYLES["mosin"] = bake(ob)

# ---------------------------------------------------------------- shotgun: shells one by one, then a pump
ob = new_action("shells")
key(ob, "grz", [(0, 0), (0.1, 0.62, "BACK"), (0.84, 0.55), (1, 0, "BACK")])
key(ob, "grx", [(0, 0), (0.1, 0.12), (0.84, 0.1), (1, 0)])
key(ob, "gpx", [(0, 0), (0.1, -0.045), (0.84, -0.04), (1, 0)])
key(ob, "gpy", [(0, 0), (0.1, -0.02), (0.84, -0.02), (1, 0)])
seq = [(0, 0)]
nudge = [(0.1, 0)]
for c in range(4):
    t0 = 0.10 + c * 0.18
    seq += [(t0 + 0.02, 2), (t0 + 0.11, 5), (t0 + 0.15, 5)]
    nudge += [(t0 + 0.11, 0), (t0 + 0.13, 0.02), (t0 + 0.15, 0)]
    marker("pouch", t0 + 0.04); marker("shell", t0 + 0.13)
seq += [(0.84, 0), (1, 0)]
hands(ob, "l", seq)
key(ob, "loz", nudge)
key(ob, "bolt", [(0.86, 0), (0.91, 1), (0.96, 0, "BACK")])
marker("pump_back", 0.9); marker("pump_fwd", 0.955)
STYLES["shells"] = bake(ob)

# ---------------------------------------------------------------- belt-fed: cover up, box off, new box, belt on the tray, cover down
ob = new_action("belt")
key(ob, "grz", [(0, 0), (0.1, -0.22, "BACK"), (0.86, -0.2), (1, 0)])
key(ob, "gpx", [(0, 0), (0.1, -0.045), (0.86, -0.04), (1, 0)])
key(ob, "gpy", [(0, 0), (0.1, -0.03), (0.86, -0.03), (1, 0)])
key(ob, "gpz", [(0, 0), (0.1, 0.03), (0.86, 0.03), (1, 0)])
key(ob, "bolt", [(0.06, 0), (0.16, 1, "BACK"), (0.70, 1), (0.775, 0, "QUAD")])
key(ob, "mpy", [(0.22, 0), (0.25, -2), (0.32, -60, "QUAD"), (0.43, -60, "CONSTANT"), (0.44, -30), (0.58, -2), (0.60, 0, "BACK")])
key(ob, "mpx", [(0.22, 0), (0.32, -6), (0.43, 0, "CONSTANT"), (0.44, -8), (0.60, 0)])
key(ob, "mvis", [(0, 1, "CONSTANT"), (0.31, 0, "CONSTANT"), (0.44, 1, "CONSTANT")])
hands(ob, "l", [(0, 0), (0.06, 3), (0.16, 3), (0.22, 1), (0.30, 1), (0.40, 2), (0.44, 2), (0.60, 1), (0.64, 5), (0.70, 3), (0.78, 3), (0.9, 0), (1, 0)])
key(ob, "loy", [(0.64, 0), (0.67, 0.012), (0.70, 0), (0.76, -0.02), (0.78, 0)])
marker("cover_open", 0.14); marker("mag_out", 0.24); marker("pouch", 0.40); marker("mag_in", 0.59); marker("belt", 0.66); marker("cover_close", 0.775)
STYLES["belt"] = bake(ob)

# ---------------------------------------------------------------- revolver / revolving launcher
ob = new_action("revolver")
key(ob, "ext", [(0.06, 0), (0.16, 1.25, "BACK"), (0.76, 1.25), (0.85, 0, "QUAD")])
key(ob, "grx", [(0, 0), (0.16, 0.15), (0.22, 0.95, "BACK"), (0.30, 0.9), (0.36, 0.25), (0.80, 0.25), (1, 0)])
key(ob, "grz", [(0, 0), (0.16, -0.32), (0.80, -0.3), (1, 0, "BACK")])
key(ob, "gpy", [(0, 0), (0.22, 0.03), (0.30, 0.03), (0.36, 0), (1, 0)])
hands(ob, "l", [(0, 0), (0.06, 4), (0.30, 4), (0.40, 2), (0.46, 2), (0.62, 4), (0.80, 4), (0.95, 0), (1, 0)])
key(ob, "loy", [(0.22, 0), (0.25, -0.02), (0.28, 0), (0.62, 0), (0.66, 0.015), (0.70, 0)])
key(ob, "spin", [(0.78, 0), (0.84, 0.6), (0.90, 1.2566)])     # a flick of the cylinder as it closes (one chamber on)
marker("cyl_open", 0.15); marker("eject", 0.25); marker("pouch", 0.42); marker("shell", 0.64); marker("shell", 0.69); marker("cyl_close", 0.85)
STYLES["revolver"] = bake(ob)

# ---------------------------------------------------------------- M32: open, dump, six rounds in one by one, close, wind the cylinder
ob = new_action("m32")
key(ob, "ext", [(0.04, 0), (0.12, 1.0, "BACK"), (0.70, 1.0), (0.77, 0, "QUAD")])
key(ob, "grx", [(0, 0), (0.12, 0.1), (0.17, 0.75, "BACK"), (0.24, 0.7), (0.28, 0.2), (0.70, 0.2), (0.78, 0.05), (1, 0)])
key(ob, "grz", [(0, 0), (0.12, -0.35), (0.70, -0.4), (0.78, 0.15), (0.96, 0.15), (1, 0)])
key(ob, "gpx", [(0, 0), (0.12, -0.04), (0.70, -0.04), (0.78, -0.02), (1, 0)])
key(ob, "gpy", [(0, 0), (0.17, 0.03), (0.24, 0.03), (0.28, -0.01), (0.96, -0.01), (1, 0)])
seq = [(0, 0), (0.04, 4), (0.12, 4), (0.24, 2)]
spin = [(0.0, 0)]
for c in range(6):
    t0 = 0.27 + c * 0.07
    seq += [(t0, 2), (t0 + 0.045, 4), (t0 + 0.06, 4)]
    spin += [(t0 + 0.06, c * 1.0472), (t0 + 0.07, (c + 1) * 1.0472)]      # turn the next empty chamber to the top
    marker("shell", t0 + 0.05)
seq += [(0.70, 4), (0.78, 4), (0.80, 4), (0.95, 4), (1, 0)]
hands(ob, "l", seq)
# winding: one and a half turns against the spring, in ratcheting pulls
w0 = 6 * 1.0472
spin += [(0.79, w0)]
for k in range(4):
    a = 0.80 + k * 0.04
    spin += [(a + 0.03, w0 - (k + 1) * 2.356, "BACK")]
    marker("wind", a + 0.02)
spin += [(1.0, w0 - 4 * 2.356)]
key(ob, "spin", spin)
key(ob, "loy", [(0.79, 0), (0.81, -0.015), (0.83, 0), (0.85, -0.015), (0.87, 0), (0.89, -0.015), (0.91, 0), (0.93, -0.015), (0.95, 0)])
marker("cyl_open", 0.1); marker("eject", 0.18); marker("pouch", 0.26); marker("cyl_close", 0.77)
STYLES["m32"] = bake(ob)

# ---------------------------------------------------------------- RPG: launcher brought back off the shoulder, muzzle swung in and up,
# a rocket from the bag pushed into the front of the tube by hand, then back on the shoulder
ob = new_action("rpg")
key(ob, "grx", [(0, 0), (0.16, 0.38), (0.72, 0.38), (0.90, 0, "BACK")])
key(ob, "gry", [(0, 0), (0.16, 0.62), (0.72, 0.62), (0.90, 0)])
key(ob, "grz", [(0, 0), (0.16, 0.15), (0.72, 0.15), (0.90, 0)])
key(ob, "gpx", [(0, 0), (0.16, -0.05), (0.72, -0.05), (0.90, 0)])
key(ob, "gpy", [(0, 0), (0.16, -0.05), (0.72, -0.05), (0.90, 0)])
key(ob, "gpz", [(0, 0), (0.16, 0.24), (0.645, 0.24), (0.665, 0.255, "BACK"), (0.72, 0.24), (0.90, 0)])
key(ob, "mvis", [(0, 0, "CONSTANT"), (0.30, 1, "CONSTANT")])
key(ob, "mpx", [(0.30, -9), (0.47, 0)])
key(ob, "mpy", [(0.30, -32), (0.47, 0)])
key(ob, "mpz", [(0.30, -22), (0.47, -22), (0.66, 0, "BACK")])
key(ob, "mrx", [(0.30, 0.8), (0.47, 0)])
key(ob, "mry", [(0.30, -0.5), (0.47, 0)])
hands(ob, "l", [(0, 0), (0.10, 2), (0.27, 2), (0.31, 1), (0.68, 1), (0.86, 0), (1, 0)])
key(ob, "loz", [(0.47, 0), (0.62, 0.012), (0.66, 0)])
marker("pouch", 0.18); marker("rocket", 0.48); marker("rocket_in", 0.66)
STYLES["rpg"] = bake(ob)

# ---------------------------------------------------------------- P90: mag slid back off its rails, lifted away; new one set on behind, slid forward till it clicks
def p90_style(name, rack):
    ob = new_action(name)
    key(ob, "grz", [(0, 0), (0.10, 0.32, "BACK"), (0.70, 0.30), (0.86, 0, "BACK")])
    key(ob, "grx", [(0, 0), (0.10, -0.18), (0.70, -0.16), (0.86, 0)])
    key(ob, "gpx", [(0, 0), (0.10, -0.04), (0.70, -0.04), (0.86, 0)])
    key(ob, "gpy", [(0, 0), (0.10, 0.02), (0.70, 0.02), (0.86, 0)])
    key(ob, "gpz", [(0, 0), (0.10, 0.03), (0.70, 0.03), (0.86, 0)])
    # out: unlatch, slide back 7 cm along the top, tip the nose up off the rails, away
    key(ob, "mpz", [(0.12, 0), (0.15, 0.6), (0.22, 7.0), (0.30, 9.0), (0.38, 9.0, "CONSTANT"), (0.39, 9.0), (0.50, 8.0), (0.56, 7.0), (0.64, 0, "BACK")])
    key(ob, "mpy", [(0.20, 0), (0.24, 0.8), (0.30, 10.0, "QUAD"), (0.38, 30.0, "QUAD"), (0.39, 18.0, "CONSTANT"), (0.50, 1.2), (0.54, 0.0)])
    key(ob, "mrx", [(0.20, 0), (0.25, 0.25), (0.32, 0.5), (0.38, 0.5, "CONSTANT"), (0.39, 0.45), (0.50, 0.12), (0.54, 0.0)])
    key(ob, "mvis", [(0, 1, "CONSTANT"), (0.36, 0, "CONSTANT"), (0.40, 1, "CONSTANT")])
    seq = [(0, 0), (0.10, 1), (0.30, 1), (0.36, 2), (0.40, 2), (0.47, 1), (0.66, 1)]
    marker("mag_out", 0.15); marker("pouch", 0.34); marker("mag_in", 0.55); marker("mag_slap", 0.64)
    if rack:
        key(ob, "bolt", [(0.72, 0), (0.76, 0.4), (0.79, 1.0), (0.81, 1.0, "CONSTANT"), (0.82, 0, "BACK")])
        seq += [(0.71, 3), (0.82, 3), (0.90, 0), (1, 0)]
        marker("bolt_back", 0.78); marker("bolt_fwd", 0.82)
    else:
        seq += [(0.78, 0), (1, 0)]
    hands(ob, "l", seq)
    key(ob, "loz", [(0.56, 0), (0.60, -0.02), (0.64, 0.004, "BACK"), (0.68, 0)])
    STYLES[name] = bake(ob)

p90_style("p90", False); p90_style("p90_e", True)

# ---------------------------------------------------------------- between shots: bolt action, pump
ob = new_action("cycle_bolt")
key(ob, "blift", [(0.12, 0), (0.22, -1.1), (0.50, -1.1), (0.58, 0, "BACK")])
key(ob, "bolt", [(0.20, 0), (0.32, 1), (0.38, 1), (0.50, 0)])
key(ob, "grz", [(0.1, 0), (0.25, 0.13), (0.55, 0.12), (0.7, 0)])
hands(ob, "r", [(0, 0), (0.12, 3), (0.58, 3), (0.70, 0), (1, 0)])
key(ob, "roz", [(0.2, 0), (0.32, 0.01), (0.38, 0.012), (0.5, 0)])
marker("bolt_up", 0.2); marker("bolt_back", 0.31); marker("bolt_fwd", 0.48); marker("bolt_down", 0.57)
STYLES["cycle_bolt"] = bake(ob)

ob = new_action("cycle_pump")
key(ob, "bolt", [(0.10, 0), (0.28, 1, "QUAD"), (0.32, 1), (0.48, 0, "BACK")])
key(ob, "gpz", [(0.1, 0), (0.28, 0.008), (0.48, 0)])
marker("pump_back", 0.26); marker("pump_fwd", 0.46)
STYLES["cycle_pump"] = bake(ob)

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w") as f:
    json.dump({"defaults": DEFAULTS, "styles": STYLES}, f, separators=(",", ":"))
print("baked", len(STYLES), "animations ->", OUT, os.path.getsize(OUT), "bytes")
