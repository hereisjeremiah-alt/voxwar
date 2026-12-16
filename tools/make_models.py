# Blender (bpy) script: builds voxel-based soldiers + 2000s-era weapons and exports GLB.
# Run with:  /home/claude/bpyenv/bin/python make_models.py <outdir>
import bpy, bmesh, sys, os, random, math
from mathutils import Vector

OUT = sys.argv[-1] if len(sys.argv) > 1 else "out"
os.makedirs(OUT, exist_ok=True)
random.seed(7)

# Team voxels are marked with magenta (r=1,g=0,b=1)*shade; the game's shader swaps in red/blue.
TEAM = (1.0, 0.0, 1.0)
SKIN = (0.80, 0.60, 0.45)
SKIN_D = (0.62, 0.44, 0.32)
PANTS = (0.22, 0.24, 0.17)
BOOT = (0.07, 0.06, 0.05)
BELT = (0.20, 0.16, 0.10)
VEST = (0.33, 0.33, 0.22)
POUCH = (0.27, 0.28, 0.18)
HELMET = (0.26, 0.29, 0.18)
GLOVE = (0.08, 0.08, 0.08)
EYE = (0.05, 0.05, 0.06)
BROW = (0.20, 0.13, 0.08)
TAN = (0.55, 0.48, 0.33)
METAL = (0.09, 0.09, 0.10)
METAL_L = (0.18, 0.18, 0.19)
POLY = (0.12, 0.12, 0.11)
OLIVE = (0.30, 0.32, 0.20)
SHELL = (0.55, 0.08, 0.06)
BRASS = (0.70, 0.55, 0.22)
LENS = (0.15, 0.25, 0.35)


# --- OCP-style voxel camo: low-frequency blobs of four earth tones
import math as _m
def _vn(x, y, z):
    n = _m.sin(x * 12.9898 + y * 78.233 + z * 37.719) * 43758.5453
    return n - _m.floor(n)
def _smooth_noise(x, y, z, f):
    x, y, z = x * f, y * f, z * f
    xi, yi, zi = _m.floor(x), _m.floor(y), _m.floor(z)
    xf, yf, zf = x - xi, y - yi, z - zi
    tot = 0.0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                w = (xf if dx else 1 - xf) * (yf if dy else 1 - yf) * (zf if dz else 1 - zf)
                tot += w * _vn(xi + dx, yi + dy, zi + dz)
    return tot
CAMO = [(0.60, 0.55, 0.43), (0.44, 0.44, 0.31), (0.41, 0.33, 0.24), (0.70, 0.66, 0.53)]
def camo_at(x, y, z):
    n = 0.65 * _smooth_noise(x, y, z, 9.0) + 0.35 * _smooth_noise(x + 3.1, y, z, 21.0)
    idx = 0 if n < 0.42 else (1 if n < 0.58 else (2 if n < 0.72 else 3))
    return tuple(CAMO[idx])
COYOTE = (0.55, 0.46, 0.32)
COYOTE_D = (0.45, 0.37, 0.25)
SOLE = (0.12, 0.11, 0.10)
BUCKLE = (0.16, 0.16, 0.16)
STRAP = (0.10, 0.10, 0.09)
def team(b):
    return (b, 0.0, b, 'team')

def clear():
    bpy.ops.object.select_all(action='SELECT')
    bpy.ops.object.delete()
    for m in list(bpy.data.meshes):
        bpy.data.meshes.remove(m)


def voxel_material():
    m = bpy.data.materials.get("Voxel")
    if m:
        return m
    m = bpy.data.materials.new("Voxel")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes.get("Principled BSDF")
    ca = nt.nodes.new("ShaderNodeVertexColor")
    ca.layer_name = "Col"
    nt.links.new(ca.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.8
    return m


class Grid:
    def __init__(self, vs):
        self.vs = vs
        self.v = {}

    def box(self, x0, x1, y0, y1, z0, z1, col, jitter=0.06):
        vs = self.vs
        for i in range(int(math.floor(x0 / vs)) - 1, int(math.ceil(x1 / vs)) + 1):
            cx = (i + 0.5) * vs
            if not (x0 <= cx <= x1):
                continue
            for j in range(int(math.floor(y0 / vs)) - 1, int(math.ceil(y1 / vs)) + 1):
                cy = (j + 0.5) * vs
                if not (y0 <= cy <= y1):
                    continue
                for k in range(int(math.floor(z0 / vs)) - 1, int(math.ceil(z1 / vs)) + 1):
                    cz = (k + 0.5) * vs
                    if not (z0 <= cz <= z1):
                        continue
                    # (r, g, b, kind): per-voxel shade jitter is done in the soldier shader from the voxel position
                    #   kind 1.0 = plain (+-6 %), 0.5 = camo (+-3.5 %), 0.75 = team shade (+-3 %), 0.25 = flat
                    if col == TEAM or (len(col) == 4 and col[3] == 'team'):
                        base = 0.92 if col == TEAM else col[0]
                        self.v[(i, j, k)] = (base, 0.0, base, 0.75)
                    elif col == 'camo':
                        self.v[(i, j, k)] = camo_at(cx, cy, cz) + (0.5,)
                    else:
                        self.v[(i, j, k)] = (col[0], col[1], col[2], 1.0 if jitter > 0 else 0.25)

    def build(self, name, pivot):
        """Mesh from voxels: exposed faces of equal colour merged into big quads (greedy). UV / UV2 carry the voxel-space
        position (x, y | z, face) so the shader can give every voxel its own shade; origin at pivot (meters)."""
        vs = self.vs
        bm = bmesh.new()
        col_layer = bm.loops.layers.color.new("Col")
        uv1 = bm.loops.layers.uv.new("UVMap")
        uv2 = bm.loops.layers.uv.new("UV2")
        V = self.v
        if not V:
            me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
            ob = bpy.data.objects.new(name, me); ob.location = pivot
            bpy.context.scene.collection.objects.link(ob); return ob
        ks = list(V.keys())
        lo = [min(k[a] for k in ks) for a in range(3)]
        hi = [max(k[a] for k in ks) for a in range(3)]
        for f in range(6):
            a = f // 2; s = 1 if f % 2 == 0 else -1
            u = (a + 1) % 3; w = (a + 2) % 3
            nn = [0, 0, 0]; nn[a] = s
            for d in range(lo[a], hi[a] + 1):
                mask = {}
                for key, c in V.items():
                    if key[a] != d: continue
                    nb = list(key); nb[a] += s
                    if tuple(nb) in V: continue
                    mask[(key[u], key[w])] = c
                if not mask: continue
                plane = d + (1 if s > 0 else 0)
                done = set()
                for (i0, j0) in sorted(mask.keys(), key=lambda t: (t[1], t[0])):
                    if (i0, j0) in done: continue
                    c = mask[(i0, j0)]
                    wd = 1
                    while (i0 + wd, j0) in mask and (i0 + wd, j0) not in done and mask[(i0 + wd, j0)] == c: wd += 1
                    ht = 1
                    while all((i0 + q, j0 + ht) in mask and (i0 + q, j0 + ht) not in done and mask[(i0 + q, j0 + ht)] == c for q in range(wd)): ht += 1
                    for jj in range(ht):
                        for q in range(wd): done.add((i0 + q, j0 + jj))
                    cu = (i0, i0 + wd, i0 + wd, i0); cw = (j0, j0, j0 + ht, j0 + ht)
                    corners = []
                    for k in range(4):
                        p = [0, 0, 0]; p[a] = plane; p[u] = cu[k]; p[w] = cw[k]
                        corners.append(p)
                    # outward winding (counter-clockwise seen from outside, Blender convention)
                    e1 = [corners[1][t] - corners[0][t] for t in range(3)]; e2 = [corners[2][t] - corners[0][t] for t in range(3)]
                    cr = [e1[1]*e2[2]-e1[2]*e2[1], e1[2]*e2[0]-e1[0]*e2[2], e1[0]*e2[1]-e1[1]*e2[0]]
                    if sum(cr[t] * nn[t] for t in range(3)) < 0: corners = [corners[0], corners[3], corners[2], corners[1]]
                    vs4 = [bm.verts.new((p[0] * vs - pivot[0], p[1] * vs - pivot[1], p[2] * vs - pivot[2])) for p in corners]
                    try:
                        fc = bm.faces.new(vs4)
                    except ValueError:
                        continue
                    for l, p in zip(fc.loops, corners):
                        l[col_layer] = (c[0], c[1], c[2], c[3])
                        l[uv1].uv = (p[0], 1.0 - p[1])          # glTF export flips V: store 1 - v so the game reads v
                        l[uv2].uv = (p[2], 1.0 - f)
        for fc in bm.faces:
            fc.smooth = False
        bm.normal_update()
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(voxel_material())
        ob = bpy.data.objects.new(name, me)
        ob.location = pivot
        bpy.context.scene.collection.objects.link(ob)
        return ob


def empty(name, loc, parent):
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    e.location = loc
    if parent:
        e.parent = parent
    return e


def parent_keep(child, parent):
    # child.location is world; convert to local of parent (parents here have no rotation/scale)
    child.parent = parent
    child.location = Vector(child.location) - Vector(parent.location if parent.type != 'EMPTY' or parent.parent is None else parent.matrix_world.translation)


# ---------------------------------------------------------------- weapons
def weapon_grid(kind):
    g = Grid(0.02)
    if kind == "shotgun":  # Remington 870-style pump shotgun
        g.box(-0.03, 0.03, 0.0, 0.20, -0.02, 0.06, METAL)
        g.box(-0.016, 0.016, 0.20, 0.72, 0.02, 0.06, METAL_L)
        g.box(-0.016, 0.016, 0.20, 0.62, -0.02, 0.02, METAL)
        g.box(-0.032, 0.032, 0.32, 0.50, -0.045, 0.03, POLY)
        g.box(-0.01, 0.01, 0.04, 0.12, -0.07, -0.02, METAL)
        g.box(-0.025, 0.025, -0.36, -0.10, -0.11, 0.05, POLY)
        g.box(-0.022, 0.022, -0.10, 0.0, -0.07, 0.04, POLY)
        g.box(-0.028, 0.028, -0.40, -0.36, -0.12, 0.06, METAL)
        g.box(-0.006, 0.006, 0.68, 0.70, 0.06, 0.08, BRASS)
        grips = {"GripR": (0, -0.04, -0.03), "GripL": (0, 0.40, -0.03), "Muzzle": (0, 0.73, 0.04)}
    elif kind == "sniper":  # M24-style bolt-action rifle
        g.box(-0.028, 0.028, -0.42, 0.26, -0.08, 0.02, OLIVE)
        g.box(-0.024, 0.024, -0.30, -0.12, 0.02, 0.05, OLIVE)          # cheek rest
        g.box(-0.03, 0.03, -0.44, -0.42, -0.10, 0.04, POLY)            # butt pad
        g.box(-0.02, 0.02, 0.0, 0.22, 0.0, 0.05, METAL)
        g.box(-0.012, 0.012, 0.22, 0.80, 0.015, 0.045, METAL_L)
        g.box(-0.025, 0.025, 0.0, 0.30, 0.08, 0.13, METAL)              # scope tube
        g.box(-0.034, 0.034, 0.24, 0.32, 0.07, 0.14, METAL)             # objective bell
        g.box(-0.030, 0.030, -0.04, 0.02, 0.075, 0.135, METAL)          # ocular
        g.box(-0.024, 0.024, 0.315, 0.325, 0.085, 0.125, LENS)
        g.box(-0.012, 0.012, 0.05, 0.07, 0.05, 0.08, METAL_L)           # rings
        g.box(-0.012, 0.012, 0.19, 0.21, 0.05, 0.08, METAL_L)
        g.box(0.02, 0.07, 0.02, 0.04, 0.02, 0.04, METAL_L)              # bolt handle
        g.box(0.06, 0.075, 0.015, 0.045, 0.015, 0.045, METAL)
        g.box(-0.02, -0.006, 0.18, 0.44, -0.07, -0.05, METAL)            # folded bipod legs
        g.box(0.006, 0.02, 0.18, 0.44, -0.07, -0.05, METAL)
        g.box(-0.01, 0.01, 0.02, 0.10, -0.11, -0.08, METAL)
        grips = {"GripR": (0, -0.06, -0.04), "GripL": (0, 0.26, -0.05), "Muzzle": (0, 0.81, 0.03)}
    elif kind == "m4":  # M4A1 carbine, flat-top with red dot
        g.box(-0.02, 0.02, -0.02, 0.20, 0.0, 0.06, METAL)
        g.box(-0.018, 0.018, -0.02, 0.12, -0.04, 0.0, METAL)
        g.box(-0.016, 0.016, 0.04, 0.10, -0.16, -0.04, POLY)            # magazine
        g.box(-0.016, 0.016, 0.06, 0.12, -0.19, -0.14, POLY)
        g.box(-0.015, 0.015, -0.03, 0.01, -0.11, -0.04, POLY)           # pistol grip
        g.box(-0.024, 0.024, 0.20, 0.38, -0.005, 0.055, METAL_L)        # rail handguard
        g.box(-0.01, 0.01, 0.38, 0.56, 0.015, 0.035, METAL)             # barrel
        g.box(-0.013, 0.013, 0.54, 0.58, 0.012, 0.038, METAL)           # flash hider
        g.box(-0.006, 0.006, 0.36, 0.38, 0.055, 0.10, METAL)            # front sight post
        g.box(-0.02, 0.02, 0.08, 0.16, 0.07, 0.11, METAL)               # red dot
        g.box(-0.01, 0.01, 0.08, 0.16, 0.06, 0.07, METAL_L)
        g.box(-0.014, 0.014, 0.155, 0.165, 0.075, 0.105, LENS)
        g.box(-0.012, 0.012, -0.22, -0.02, 0.01, 0.04, METAL)           # buffer tube
        g.box(-0.022, 0.022, -0.32, -0.16, -0.06, 0.05, POLY)           # collapsible stock
        grips = {"GripR": (0, -0.01, -0.07), "GripL": (0, 0.30, -0.02), "Muzzle": (0, 0.58, 0.025)}
    elif kind == "m60":  # M60 general purpose machine gun
        g.box(-0.035, 0.035, -0.06, 0.26, -0.02, 0.07, METAL)
        g.box(-0.03, 0.03, 0.0, 0.20, 0.07, 0.09, METAL_L)              # feed cover
        g.box(-0.016, 0.016, 0.26, 0.80, 0.015, 0.05, METAL_L)          # barrel
        g.box(-0.012, 0.012, 0.30, 0.62, -0.02, 0.012, METAL)           # gas cylinder
        g.box(-0.02, 0.02, 0.78, 0.84, 0.01, 0.055, METAL)              # flash hider
        g.box(-0.006, 0.006, 0.76, 0.78, 0.05, 0.09, METAL)
        g.box(-0.01, 0.01, 0.34, 0.42, 0.06, 0.11, METAL)               # barrel carry handle
        g.box(-0.035, 0.035, 0.26, 0.40, -0.03, 0.04, POLY)             # handguard
        g.box(-0.016, 0.016, -0.02, 0.03, -0.12, -0.02, POLY)           # pistol grip
        g.box(-0.025, 0.025, -0.42, -0.06, -0.09, 0.05, POLY)           # fixed stock
        g.box(-0.028, 0.028, -0.44, -0.42, -0.10, 0.06, METAL)
        g.box(-0.024, -0.010, 0.55, 0.75, -0.035, -0.02, METAL)          # folded bipod
        g.box(0.010, 0.024, 0.55, 0.75, -0.035, -0.02, METAL)
        g.box(-0.13, -0.035, 0.02, 0.18, -0.12, 0.03, OLIVE)            # ammo box
        g.box(-0.035, -0.015, 0.06, 0.12, 0.02, 0.07, BRASS)            # belt
        grips = {"GripR": (0, 0.0, -0.07), "GripL": (0, 0.30, -0.03), "Muzzle": (0, 0.84, 0.032)}
    elif kind == "m14":  # M14 EBR designated marksman rifle
        g.box(-0.03, 0.03, -0.02, 0.36, -0.03, 0.05, TAN)                # EBR chassis
        g.box(-0.02, 0.02, -0.02, 0.36, 0.05, 0.065, METAL)             # top rail
        g.box(-0.012, 0.012, 0.36, 0.66, 0.0, 0.03, METAL)              # barrel
        g.box(-0.016, 0.016, 0.64, 0.68, -0.003, 0.033, METAL_L)        # muzzle brake
        g.box(-0.022, 0.022, 0.0, 0.26, 0.09, 0.13, METAL)              # scope
        g.box(-0.028, 0.028, 0.22, 0.29, 0.085, 0.14, METAL)
        g.box(-0.026, 0.026, -0.04, 0.01, 0.087, 0.133, METAL)
        g.box(-0.02, 0.02, 0.285, 0.295, 0.095, 0.13, LENS)
        g.box(-0.01, 0.01, 0.05, 0.07, 0.065, 0.09, METAL_L)
        g.box(-0.01, 0.01, 0.19, 0.21, 0.065, 0.09, METAL_L)
        g.box(-0.017, 0.017, 0.10, 0.17, -0.14, -0.03, METAL)           # 20 rd box magazine
        g.box(-0.015, 0.015, -0.03, 0.01, -0.11, -0.03, POLY)           # pistol grip
        g.box(-0.012, 0.012, -0.22, -0.02, 0.0, 0.035, METAL)           # buffer tube
        g.box(-0.024, 0.024, -0.34, -0.18, -0.07, 0.05, TAN)            # stock
        g.box(-0.016, 0.016, -0.30, -0.20, 0.05, 0.08, TAN)             # cheek riser
        g.box(-0.02, -0.006, 0.20, 0.36, -0.05, -0.03, METAL)            # folded bipod
        g.box(0.006, 0.02, 0.20, 0.36, -0.05, -0.03, METAL)
        grips = {"GripR": (0, -0.01, -0.07), "GripL": (0, 0.26, -0.04), "Muzzle": (0, 0.68, 0.015)}
    elif kind == "barrett":  # Barrett M82A1 .50 BMG anti-materiel rifle
        PARK = (0.22, 0.23, 0.22)
        g.box(-0.035, 0.035, -0.20, 0.30, -0.02, 0.09, PARK)             # receiver
        g.box(-0.03, 0.03, 0.20, 0.40, 0.02, 0.09, PARK)                 # barrel shroud
        g.box(-0.02, 0.02, 0.30, 0.88, 0.02, 0.065, METAL)               # barrel
        g.box(-0.045, 0.045, 0.86, 0.96, 0.0, 0.085, METAL_L)            # arrowhead muzzle brake
        g.box(-0.03, 0.03, 0.96, 0.98, 0.015, 0.07, METAL_L)
        g.box(-0.012, 0.012, 0.08, 0.20, 0.09, 0.14, METAL)              # carry handle
        g.box(-0.028, 0.028, -0.12, 0.18, 0.15, 0.20, METAL)             # big scope
        g.box(-0.04, 0.04, 0.14, 0.24, 0.14, 0.21, METAL)
        g.box(-0.034, 0.034, -0.16, -0.10, 0.145, 0.205, METAL)
        g.box(-0.03, 0.03, 0.235, 0.245, 0.15, 0.20, LENS)
        g.box(-0.025, 0.025, 0.02, 0.12, -0.13, -0.02, METAL)            # 10 rd magazine
        g.box(-0.016, 0.016, -0.06, -0.02, -0.12, -0.02, POLY)           # pistol grip
        g.box(-0.03, 0.03, -0.50, -0.20, -0.07, 0.07, PARK)              # stock
        g.box(-0.034, 0.034, -0.54, -0.50, -0.08, 0.08, POLY)            # recoil pad
        g.box(-0.008, 0.008, -0.45, -0.42, -0.12, -0.07, METAL)          # monopod
        g.box(-0.03, -0.012, 0.28, 0.60, -0.04, -0.02, METAL)             # folded bipod
        g.box(0.012, 0.03, 0.28, 0.60, -0.04, -0.02, METAL)
        grips = {"GripR": (0, -0.05, -0.07), "GripL": (0, 0.10, -0.06), "Muzzle": (0, 0.97, 0.042)}
    elif kind == "m1911":  # Colt M1911A1 .45
        BLUE = (0.15, 0.15, 0.17); WOOD = (0.45, 0.27, 0.14)
        g.box(-0.014, 0.014, -0.02, 0.20, 0.0, 0.035, BLUE)              # slide
        g.box(-0.012, 0.012, 0.0, 0.17, -0.012, 0.0, BLUE)               # frame
        g.box(-0.015, 0.015, -0.04, 0.02, -0.12, -0.01, BLUE)            # grip frame
        g.box(-0.019, 0.019, -0.035, 0.015, -0.11, -0.03, WOOD)          # wood grips
        g.box(-0.006, 0.006, 0.02, 0.06, -0.04, -0.02, BLUE)             # trigger guard
        g.box(-0.006, 0.006, -0.035, -0.02, 0.02, 0.045, BLUE)           # hammer
        g.box(-0.004, 0.004, 0.18, 0.19, 0.035, 0.045, BLUE)             # front sight
        grips = {"GripR": (0, -0.01, -0.06), "GripL": (0, 0.0, -0.10), "Muzzle": (0, 0.21, 0.02)}
    elif kind == "m9":  # Beretta M9 9mm
        BLK = (0.07, 0.07, 0.08); STEEL = (0.45, 0.46, 0.48)
        g.box(-0.015, 0.015, -0.02, 0.21, 0.0, 0.036, BLK)               # slide
        g.box(-0.008, 0.008, 0.06, 0.17, 0.03, 0.04, STEEL)              # exposed barrel (open-top slide)
        g.box(-0.013, 0.013, 0.0, 0.18, -0.012, 0.0, BLK)
        g.box(-0.017, 0.017, -0.045, 0.02, -0.13, -0.01, BLK)            # grip
        g.box(-0.006, 0.006, 0.02, 0.08, -0.05, -0.02, BLK)              # trigger guard
        g.box(-0.004, 0.004, 0.19, 0.20, 0.036, 0.046, BLK)
        grips = {"GripR": (0, -0.012, -0.065), "GripL": (0, 0.0, -0.105), "Muzzle": (0, 0.215, 0.02)}
    elif kind == "flame":  # M2-style flamethrower wand
        GREY = (0.35, 0.36, 0.34); RED = (0.6, 0.1, 0.08)
        g.box(-0.018, 0.018, -0.10, 0.62, 0.0, 0.035, GREY)              # fuel tube
        g.box(-0.025, 0.025, 0.60, 0.68, -0.005, 0.04, METAL)            # nozzle
        g.box(0.018, 0.04, 0.52, 0.60, 0.0, 0.03, METAL)                 # igniter
        g.box(-0.012, 0.012, -0.02, 0.03, -0.10, 0.0, POLY)              # rear grip
        g.box(-0.012, 0.012, 0.30, 0.34, -0.09, 0.0, POLY)               # front grip
        g.box(-0.01, 0.01, 0.06, 0.12, 0.035, 0.06, RED)                 # valve
        g.box(-0.016, 0.016, -0.16, -0.10, -0.03, 0.02, POLY)            # hose
        g.box(-0.016, 0.016, -0.22, -0.14, -0.08, -0.02, POLY)
        grips = {"GripR": (0, 0.0, -0.06), "GripL": (0, 0.32, -0.06), "Muzzle": (0, 0.68, 0.018)}
    elif kind == "benelli":  # Benelli M4 Super 90 semi-auto shotgun
        BLK = (0.08, 0.08, 0.09)
        g.box(-0.028, 0.028, -0.02, 0.22, -0.02, 0.06, BLK)              # receiver
        g.box(-0.015, 0.015, 0.22, 0.66, 0.025, 0.058, METAL_L)          # barrel
        g.box(-0.016, 0.016, 0.22, 0.58, -0.012, 0.022, BLK)             # magazine tube
        g.box(-0.03, 0.03, 0.26, 0.44, -0.035, 0.03, POLY)               # forend
        g.box(-0.006, 0.006, 0.0, 0.03, 0.06, 0.09, BLK)                 # ghost ring
        g.box(-0.006, 0.006, 0.62, 0.64, 0.058, 0.08, BLK)
        g.box(-0.016, 0.016, -0.02, 0.03, -0.12, -0.02, POLY)            # pistol grip
        g.box(-0.012, 0.012, -0.26, -0.02, 0.0, 0.03, BLK)               # collapsible stock tube
        g.box(-0.024, 0.024, -0.34, -0.24, -0.08, 0.05, POLY)
        for xx in range(4):
            g.box(0.028, 0.042, 0.04 + xx * 0.035, 0.065 + xx * 0.035, -0.01, 0.03, SHELL)   # side saddle
        grips = {"GripR": (0, -0.01, -0.07), "GripL": (0, 0.34, -0.03), "Muzzle": (0, 0.67, 0.04)}
    elif kind == "saiga":  # Saiga-12 box-fed shotgun (AK pattern)
        BLK = (0.07, 0.07, 0.08)
        g.box(-0.028, 0.028, -0.04, 0.26, -0.02, 0.06, BLK)
        g.box(-0.024, 0.024, 0.0, 0.24, 0.06, 0.075, METAL)              # dust cover
        g.box(-0.016, 0.016, 0.26, 0.62, 0.015, 0.05, METAL_L)           # barrel
        g.box(-0.03, 0.03, 0.26, 0.44, -0.03, 0.06, POLY)                # handguard
        g.box(-0.022, 0.022, 0.60, 0.66, 0.01, 0.055, METAL)             # choke
        g.box(-0.026, 0.026, 0.06, 0.16, -0.20, -0.02, BLK)              # 10 rd box mag
        g.box(-0.026, 0.026, 0.10, 0.18, -0.24, -0.18, BLK)
        g.box(-0.016, 0.016, -0.02, 0.03, -0.12, -0.02, POLY)
        g.box(-0.022, 0.022, -0.34, -0.04, -0.07, 0.05, POLY)            # stock
        grips = {"GripR": (0, -0.01, -0.07), "GripL": (0, 0.34, -0.02), "Muzzle": (0, 0.66, 0.032)}
    elif kind in ("ak74", "akm"):  # AK-74M (black polymer, plum mag) / AKM (wood furniture, steel mag)
        WOOD = (0.48, 0.26, 0.12); PLUM = (0.30, 0.16, 0.14); BLK = (0.08, 0.08, 0.08)
        F = BLK if kind == "ak74" else WOOD
        MAG = PLUM if kind == "ak74" else (0.20, 0.20, 0.21)
        g.box(-0.024, 0.024, -0.04, 0.24, -0.03, 0.05, METAL)           # receiver
        g.box(-0.022, 0.022, -0.02, 0.22, 0.05, 0.065, METAL_L)          # dust cover
        g.box(-0.012, 0.012, 0.24, 0.60, 0.0, 0.025, METAL)              # barrel
        g.box(-0.012, 0.012, 0.24, 0.48, 0.03, 0.05, METAL)              # gas tube
        g.box(-0.028, 0.028, 0.24, 0.40, -0.03, 0.03, F)                 # lower handguard
        g.box(-0.024, 0.024, 0.24, 0.38, 0.03, 0.055, F)                 # upper handguard
        g.box(-0.006, 0.006, 0.48, 0.50, 0.025, 0.07, METAL)             # front sight
        g.box(-0.016, 0.016, 0.58, 0.66 if kind == "ak74" else 0.62, -0.003, 0.028, METAL_L)   # muzzle brake / compensator
        for i in range(6):                                               # curved magazine
            y0 = 0.08 + i * 0.012; z0 = -0.05 - i * 0.022
            g.box(-0.017, 0.017, y0, y0 + 0.06, z0 - 0.024, z0, MAG)
        g.box(-0.015, 0.015, -0.03, 0.01, -0.11, -0.03, F if kind == "akm" else POLY)
        if kind == "ak74":
            g.box(-0.01, 0.01, -0.30, -0.04, 0.0, 0.02, BLK)             # side-folding skeleton stock
            g.box(-0.01, 0.01, -0.30, -0.04, -0.07, -0.05, BLK)
            g.box(-0.022, 0.022, -0.34, -0.29, -0.08, 0.03, POLY)
        else:
            g.box(-0.024, 0.024, -0.36, -0.04, -0.07, 0.04, WOOD)        # fixed wooden stock
            g.box(-0.026, 0.026, -0.38, -0.36, -0.09, 0.05, METAL)
        grips = {"GripR": (0, -0.01, -0.07), "GripL": (0, 0.32, -0.02), "Muzzle": (0, 0.66 if kind == "ak74" else 0.62, 0.013)}
    elif kind == "g36c":  # H&K G36C
        DG = (0.16, 0.17, 0.17)
        g.box(-0.025, 0.025, -0.04, 0.26, -0.03, 0.06, DG)
        g.box(-0.02, 0.02, 0.0, 0.22, 0.06, 0.12, DG)                    # carry handle / optic housing
        g.box(-0.012, 0.012, 0.21, 0.225, 0.08, 0.11, LENS)
        g.box(-0.028, 0.028, 0.26, 0.38, -0.03, 0.05, DG)                # handguard
        g.box(-0.01, 0.01, 0.38, 0.48, 0.0, 0.025, METAL)
        g.box(-0.014, 0.014, 0.46, 0.50, -0.003, 0.028, METAL_L)
        g.box(-0.016, 0.016, 0.06, 0.14, -0.17, -0.03, (0.30, 0.32, 0.34))   # translucent mag
        g.box(-0.015, 0.015, -0.03, 0.01, -0.11, -0.03, DG)
        g.box(-0.012, 0.012, -0.30, -0.04, -0.05, 0.04, DG)              # folding stock
        grips = {"GripR": (0, -0.01, -0.07), "GripL": (0, 0.30, -0.03), "Muzzle": (0, 0.50, 0.012)}
    elif kind == "scar":  # FN SCAR-L in flat dark earth
        FDE = (0.55, 0.47, 0.33); BLK = (0.08, 0.08, 0.08)
        g.box(-0.024, 0.024, -0.04, 0.38, 0.0, 0.065, FDE)               # upper receiver
        g.box(-0.02, 0.02, -0.04, 0.38, 0.065, 0.08, BLK)                # top rail
        g.box(-0.02, 0.02, -0.02, 0.14, -0.04, 0.0, FDE)
        g.box(-0.011, 0.011, 0.38, 0.56, 0.02, 0.045, METAL)
        g.box(-0.015, 0.015, 0.54, 0.58, 0.017, 0.048, METAL_L)
        g.box(-0.016, 0.016, 0.04, 0.10, -0.16, -0.04, FDE)              # mag
        g.box(-0.016, 0.016, 0.06, 0.12, -0.19, -0.14, FDE)
        g.box(-0.015, 0.015, -0.03, 0.01, -0.11, -0.04, BLK)
        g.box(-0.022, 0.022, 0.06, 0.14, 0.08, 0.12, BLK)                # red dot
        g.box(-0.014, 0.014, 0.135, 0.145, 0.085, 0.115, LENS)
        g.box(-0.024, 0.024, -0.32, -0.04, -0.06, 0.06, FDE)             # folding stock
        g.box(-0.016, 0.016, -0.28, -0.14, 0.06, 0.08, FDE)
        grips = {"GripR": (0, -0.01, -0.07), "GripL": (0, 0.30, 0.0), "Muzzle": (0, 0.58, 0.032)}
    elif kind == "p90":  # FN P90 bullpup PDW
        BLK = (0.10, 0.10, 0.10)
        g.box(-0.03, 0.03, -0.24, 0.22, -0.06, 0.06, BLK)                # body
        g.box(-0.026, 0.026, -0.20, 0.18, 0.06, 0.09, (0.26, 0.28, 0.26))   # translucent top magazine
        g.box(-0.02, 0.02, 0.0, 0.10, 0.09, 0.13, BLK)                   # ring sight
        g.box(-0.012, 0.012, 0.095, 0.105, 0.095, 0.125, LENS)
        g.box(-0.01, 0.01, 0.22, 0.30, -0.005, 0.02, METAL)              # barrel
        g.box(-0.02, 0.02, 0.06, 0.14, -0.14, -0.06, BLK)                # thumbhole grip
        g.box(-0.02, 0.02, -0.02, 0.04, -0.12, -0.06, BLK)
        grips = {"GripR": (0, 0.0, -0.09), "GripL": (0, 0.12, -0.09), "Muzzle": (0, 0.30, 0.008)}
    elif kind == "mp5":  # H&K MP5A3
        BLK = (0.08, 0.08, 0.09)
        g.box(-0.022, 0.022, -0.04, 0.22, -0.01, 0.05, BLK)              # receiver
        g.box(-0.008, 0.008, -0.02, 0.0, 0.05, 0.08, BLK)                # drum rear sight
        g.box(-0.012, 0.012, 0.20, 0.23, 0.05, 0.085, BLK)               # hooded front sight
        g.box(-0.028, 0.028, 0.22, 0.34, -0.03, 0.04, POLY)              # handguard
        g.box(-0.01, 0.01, 0.34, 0.40, 0.0, 0.025, METAL)
        for i in range(5):                                               # curved 9 mm mag
            y0 = 0.04 + i * 0.008; z0 = -0.03 - i * 0.022
            g.box(-0.013, 0.013, y0, y0 + 0.04, z0 - 0.024, z0, BLK)
        g.box(-0.015, 0.015, -0.03, 0.01, -0.11, -0.02, POLY)
        g.box(-0.01, 0.01, -0.28, -0.04, 0.02, 0.04, BLK)                # retractable stock
        g.box(-0.01, 0.01, -0.28, -0.04, -0.05, -0.03, BLK)
        g.box(-0.022, 0.022, -0.30, -0.27, -0.06, 0.05, BLK)
        grips = {"GripR": (0, -0.01, -0.06), "GripL": (0, 0.28, -0.02), "Muzzle": (0, 0.40, 0.013)}
    elif kind == "ump45":  # H&K UMP45
        BLK = (0.09, 0.09, 0.10)
        g.box(-0.026, 0.026, -0.04, 0.30, -0.03, 0.06, BLK)
        g.box(-0.018, 0.018, -0.02, 0.26, 0.06, 0.075, METAL)            # rail
        g.box(-0.01, 0.01, 0.30, 0.38, 0.0, 0.025, METAL)
        g.box(-0.02, 0.02, 0.10, 0.18, -0.20, -0.03, BLK)                # straight .45 mag
        g.box(-0.016, 0.016, -0.03, 0.02, -0.12, -0.03, BLK)
        g.box(-0.012, 0.012, -0.30, -0.04, -0.06, 0.05, BLK)             # folding stock
        g.box(-0.02, 0.02, 0.04, 0.12, 0.075, 0.11, BLK)                 # sight
        g.box(-0.013, 0.013, 0.115, 0.125, 0.08, 0.105, LENS)
        grips = {"GripR": (0, -0.01, -0.07), "GripL": (0, 0.22, -0.04), "Muzzle": (0, 0.38, 0.013)}
    elif kind == "rpg7":  # RPG-7 with PG-7V HEAT rocket loaded
        WOOD = (0.46, 0.27, 0.13); TUBE = (0.20, 0.22, 0.18); WARH = (0.30, 0.34, 0.22)
        g.box(-0.035, 0.035, -0.50, 0.42, -0.035, 0.035, TUBE)           # launch tube
        g.box(-0.045, 0.045, -0.12, 0.16, -0.045, 0.045, WOOD)           # wooden heat guard
        g.box(-0.05, 0.05, -0.60, -0.48, -0.05, 0.05, TUBE)              # venturi flare
        g.box(-0.012, 0.012, 0.0, 0.05, -0.15, -0.035, POLY)             # pistol grips
        g.box(-0.012, 0.012, -0.14, -0.09, -0.13, -0.035, POLY)
        g.box(0.035, 0.07, -0.04, 0.08, 0.02, 0.07, METAL)               # PGO-7 optic
        g.box(-0.024, 0.024, 0.42, 0.52, -0.024, 0.024, WARH)            # rocket motor
        g.box(-0.06, 0.06, 0.52, 0.66, -0.06, 0.06, WARH)                # HEAT warhead
        g.box(-0.04, 0.04, 0.66, 0.72, -0.04, 0.04, WARH)
        g.box(-0.012, 0.012, 0.72, 0.80, -0.012, 0.012, METAL_L)         # nose probe
        grips = {"GripR": (0, 0.02, -0.11), "GripL": (0, -0.12, -0.10), "Muzzle": (0, 0.80, 0.0)}
    elif kind == "m32":  # Milkor M32 MGL 40 mm revolver launcher
        BLK = (0.10, 0.10, 0.10)
        g.box(-0.02, 0.02, -0.02, 0.10, -0.02, 0.05, BLK)                # frame
        g.box(-0.06, 0.06, 0.08, 0.24, -0.07, 0.06, BLK)                 # 6-round cylinder
        for a in range(6):
            ang = a * math.pi / 3
            cx, cz = math.cos(ang) * 0.04, math.sin(ang) * 0.04 - 0.005
            g.box(cx - 0.012, cx + 0.012, 0.235, 0.245, cz - 0.012, cz + 0.012, BRASS)
        g.box(-0.028, 0.028, 0.24, 0.52, -0.03, 0.03, METAL)             # 40 mm barrel
        g.box(-0.032, 0.032, 0.30, 0.44, -0.035, 0.035, POLY)
        g.box(-0.024, 0.024, 0.10, 0.30, 0.06, 0.09, METAL)              # rail + ladder sight
        g.box(0.03, 0.05, 0.14, 0.18, 0.09, 0.15, METAL_L)
        g.box(-0.016, 0.016, -0.02, 0.03, -0.12, -0.02, POLY)
        g.box(-0.012, 0.012, -0.30, -0.02, 0.0, 0.03, BLK)
        g.box(-0.024, 0.024, -0.34, -0.26, -0.07, 0.05, POLY)
        grips = {"GripR": (0, -0.01, -0.07), "GripL": (0, 0.36, -0.05), "Muzzle": (0, 0.52, 0.0)}
    elif kind == "detonator":  # dead man's switch, wired back to the vest
        RED = (0.7, 0.08, 0.06)
        g.box(-0.02, 0.02, -0.03, 0.05, -0.06, 0.02, (0.15, 0.15, 0.14))
        g.box(-0.012, 0.012, 0.0, 0.03, 0.02, 0.035, RED)
        g.box(-0.006, 0.006, -0.12, -0.03, -0.04, -0.03, RED)
        g.box(-0.006, 0.006, -0.20, -0.12, -0.10, -0.04, (0.8, 0.7, 0.1))
        grips = {"GripR": (0, 0.0, -0.02), "GripL": (0, 0.0, -0.06), "Muzzle": (0, 0.05, 0.0)}
    elif kind == "bat":  # wooden baseball bat
        WOOD = (0.72, 0.52, 0.30); WOOD_D = (0.58, 0.40, 0.22); TAPE = (0.10, 0.10, 0.10)
        g.box(-0.016, 0.016, -0.30, -0.02, -0.016, 0.016, TAPE)          # taped handle
        g.box(-0.024, 0.024, -0.33, -0.30, -0.024, 0.024, WOOD_D)        # knob
        for i in range(14):
            y0 = -0.02 + i * 0.045
            r = 0.018 + min(i, 9) * 0.0045
            g.box(-r, r, y0, y0 + 0.045, -r, r, WOOD if i % 3 else WOOD_D)
        g.box(-0.05, 0.05, 0.61, 0.64, -0.05, 0.05, WOOD_D)
        grips = {"GripR": (0, -0.08, 0.0), "GripL": (0, -0.24, 0.0), "Muzzle": (0, 0.64, 0.0)}
    elif kind == "mosin":  # Mosin-Nagant M91/30 bolt-action rifle, wood stock, iron sights
        WOOD = (0.44, 0.24, 0.11); WOOD_D = (0.34, 0.18, 0.08)
        g.box(-0.026, 0.026, -0.46, 0.50, -0.07, 0.02, WOOD)             # long full stock
        g.box(-0.028, 0.028, -0.48, -0.44, -0.11, 0.02, WOOD_D)          # butt plate
        g.box(-0.03, 0.03, -0.46, -0.20, -0.10, -0.07, WOOD)             # wrist / butt drop
        g.box(-0.018, 0.018, 0.0, 0.20, 0.02, 0.05, METAL)               # receiver
        g.box(-0.016, 0.016, 0.20, 0.50, 0.02, 0.04, WOOD_D)             # upper handguard
        g.box(-0.010, 0.010, 0.50, 0.86, 0.015, 0.035, METAL)            # barrel
        g.box(-0.006, 0.006, 0.84, 0.86, 0.035, 0.06, METAL)             # hooded front post
        g.box(-0.012, 0.012, 0.22, 0.26, 0.04, 0.06, METAL)              # rear sight ramp
        g.box(0.018, 0.06, 0.02, 0.04, 0.025, 0.04, METAL_L)             # straight bolt handle
        g.box(0.055, 0.07, 0.015, 0.045, 0.015, 0.045, METAL_L)
        g.box(-0.012, 0.012, 0.06, 0.16, -0.10, -0.07, METAL)            # magazine box
        g.box(-0.012, 0.012, 0.45, 0.47, -0.07, 0.04, METAL_L)           # barrel bands
        g.box(-0.012, 0.012, 0.32, 0.34, -0.07, 0.04, METAL_L)
        grips = {"GripR": (0, -0.06, -0.05), "GripL": (0, 0.30, -0.05), "Muzzle": (0, 0.87, 0.025)}
    elif kind == "awm":  # Accuracy International AWM .338 bolt-action sniper (olive drab chassis)
        OD = (0.30, 0.33, 0.22)
        g.box(-0.03, 0.03, -0.44, 0.24, -0.08, 0.03, OD)                 # chassis stock
        g.box(-0.012, 0.012, -0.36, -0.16, -0.10, -0.08, OD)             # thumbhole lower
        g.box(-0.026, 0.026, -0.30, -0.10, 0.03, 0.06, OD)               # cheek piece
        g.box(-0.032, 0.032, -0.46, -0.44, -0.12, 0.05, POLY)            # recoil pad
        g.box(-0.02, 0.02, -0.02, 0.22, 0.03, 0.06, METAL)               # action
        g.box(-0.014, 0.014, 0.24, 0.86, 0.02, 0.05, METAL)              # fluted barrel
        g.box(-0.022, 0.022, 0.84, 0.92, 0.015, 0.055, METAL_L)          # muzzle brake
        g.box(-0.028, 0.028, -0.02, 0.34, 0.09, 0.145, METAL)            # long scope
        g.box(-0.038, 0.038, 0.26, 0.36, 0.08, 0.155, METAL)
        g.box(-0.032, 0.032, -0.06, 0.0, 0.085, 0.15, METAL)
        g.box(-0.026, 0.026, 0.355, 0.365, 0.095, 0.14, LENS)
        g.box(-0.012, 0.012, 0.04, 0.06, 0.06, 0.09, METAL_L); g.box(-0.012, 0.012, 0.20, 0.22, 0.06, 0.09, METAL_L)
        g.box(0.02, 0.075, 0.02, 0.04, 0.03, 0.045, METAL_L)              # bolt handle + knob
        g.box(0.065, 0.085, 0.01, 0.05, 0.02, 0.055, METAL)
        g.box(-0.016, 0.016, 0.06, 0.14, -0.12, -0.08, METAL)            # 5-round box mag
        g.box(-0.008, 0.008, 0.20, 0.44, -0.09, -0.07, METAL); g.box(0.012, 0.024, 0.20, 0.44, -0.09, -0.07, METAL)   # bipod
        grips = {"GripR": (0, -0.08, -0.06), "GripL": (0, 0.24, -0.06), "Muzzle": (0, 0.92, 0.035)}
    elif kind == "sw500":  # Smith & Wesson Model 500, 8 3/8" barrel, stainless
        SS = (0.62, 0.63, 0.65); RUB = (0.08, 0.08, 0.08)
        g.box(-0.016, 0.016, -0.03, 0.08, -0.01, 0.045, SS)              # frame
        g.box(-0.024, 0.024, 0.0, 0.07, -0.005, 0.045, SS)               # 5-shot cylinder
        g.box(-0.013, 0.013, 0.08, 0.30, 0.0, 0.035, SS)                 # long barrel with full underlug
        g.box(-0.010, 0.010, 0.08, 0.30, -0.012, 0.0, SS)
        g.box(-0.008, 0.008, 0.10, 0.28, 0.035, 0.045, SS)               # vent rib
        g.box(-0.014, 0.014, 0.27, 0.30, 0.04, 0.055, (0.8, 0.3, 0.1))   # orange front sight
        g.box(-0.018, 0.018, -0.06, 0.0, -0.13, -0.01, RUB)              # rubber grip
        g.box(-0.006, 0.006, -0.05, -0.03, 0.03, 0.06, SS)               # hammer
        g.box(-0.006, 0.006, 0.0, 0.05, -0.05, -0.01, SS)                # trigger guard
        grips = {"GripR": (0, -0.03, -0.07), "GripL": (0, -0.01, -0.11), "Muzzle": (0, 0.31, 0.018)}
    elif kind == "glock":  # Glock 17
        BLK = (0.07, 0.07, 0.075)
        g.box(-0.013, 0.013, -0.02, 0.18, 0.0, 0.034, BLK)
        g.box(-0.012, 0.012, 0.0, 0.16, -0.012, 0.0, POLY)
        g.box(-0.016, 0.016, -0.04, 0.02, -0.12, -0.01, POLY)
        g.box(-0.006, 0.006, 0.02, 0.07, -0.045, -0.015, POLY)
        g.box(-0.004, 0.004, 0.165, 0.175, 0.034, 0.044, (0.9, 0.9, 0.9))
        grips = {"GripR": (0, -0.012, -0.06), "GripL": (0, 0.0, -0.10), "Muzzle": (0, 0.185, 0.02)}
    elif kind == "deagle":  # IMI Desert Eagle .50 AE, black
        BLK = (0.10, 0.10, 0.11)
        g.box(-0.018, 0.018, -0.03, 0.24, 0.0, 0.045, BLK)               # massive slide
        g.box(-0.012, 0.012, 0.0, 0.23, 0.045, 0.055, BLK)               # top rail
        g.box(-0.015, 0.015, 0.0, 0.20, -0.016, 0.0, BLK)
        g.box(-0.018, 0.018, -0.05, 0.02, -0.13, -0.01, POLY)
        g.box(-0.006, 0.006, 0.02, 0.08, -0.05, -0.016, BLK)
        g.box(-0.008, 0.008, -0.045, -0.03, 0.03, 0.06, BLK)
        grips = {"GripR": (0, -0.015, -0.065), "GripL": (0, 0.0, -0.105), "Muzzle": (0, 0.245, 0.024)}
    elif kind == "ksg":  # Kel-Tec KSG bullpup pump, twin tube magazines
        BLK = (0.08, 0.08, 0.08)
        g.box(-0.03, 0.03, -0.24, 0.20, -0.04, 0.06, BLK)                # bullpup body
        g.box(-0.032, -0.004, -0.10, 0.34, -0.035, -0.005, POLY)         # twin tubes
        g.box(0.004, 0.032, -0.10, 0.34, -0.035, -0.005, POLY)
        g.box(-0.012, 0.012, 0.20, 0.44, 0.02, 0.05, METAL)              # barrel
        g.box(-0.02, 0.02, 0.24, 0.36, -0.08, -0.035, POLY)              # pump grip (vertical)
        g.box(-0.012, 0.012, -0.24, 0.30, 0.06, 0.075, METAL_L)          # long top rail
        g.box(-0.016, 0.016, 0.0, 0.06, -0.12, -0.04, POLY)              # pistol grip
        g.box(-0.032, 0.032, -0.26, -0.24, -0.06, 0.07, POLY)
        grips = {"GripR": (0, 0.02, -0.08), "GripL": (0, 0.30, -0.08), "Muzzle": (0, 0.45, 0.035)}
    elif kind == "aa12":  # Auto Assault-12 full-auto shotgun with drum
        BLK = (0.10, 0.10, 0.10)
        g.box(-0.032, 0.032, -0.06, 0.30, -0.02, 0.07, BLK)              # boxy receiver
        g.box(-0.016, 0.016, 0.30, 0.52, 0.01, 0.045, METAL)             # barrel
        g.box(-0.024, 0.024, 0.30, 0.44, 0.045, 0.07, BLK)               # barrel shroud / gas tube
        g.box(-0.012, 0.012, -0.06, 0.30, 0.07, 0.09, BLK)               # carry rail
        g.box(-0.05, 0.05, 0.02, 0.14, -0.16, -0.02, BLK)                # 20-round drum
        g.box(-0.016, 0.016, -0.04, 0.0, -0.12, -0.02, POLY)
        g.box(-0.026, 0.026, -0.34, -0.06, -0.06, 0.06, POLY)            # stock
        grips = {"GripR": (0, -0.02, -0.07), "GripL": (0, 0.32, 0.0), "Muzzle": (0, 0.53, 0.028)}
    elif kind == "m590":  # Mossberg 590M magazine-fed pump, tan furniture
        TANF = (0.58, 0.50, 0.36)
        g.box(-0.026, 0.026, -0.02, 0.20, -0.02, 0.06, METAL)            # receiver
        g.box(-0.014, 0.014, 0.20, 0.62, 0.025, 0.055, METAL)            # barrel with heat shield
        g.box(-0.018, 0.018, 0.22, 0.50, 0.055, 0.065, METAL_L)
        g.box(-0.03, 0.03, 0.24, 0.40, -0.03, 0.03, TANF)                # pump
        g.box(-0.024, 0.024, 0.04, 0.14, -0.18, -0.02, POLY)             # double-stack box mag
        g.box(-0.016, 0.016, -0.03, 0.01, -0.12, -0.02, TANF)
        g.box(-0.024, 0.024, -0.36, -0.03, -0.07, 0.05, TANF)            # stock
        g.box(-0.006, 0.006, 0.60, 0.62, 0.055, 0.075, (0.8, 0.6, 0.1))  # bead / tritium sight
        grips = {"GripR": (0, -0.01, -0.07), "GripL": (0, 0.32, -0.03), "Muzzle": (0, 0.63, 0.04)}
    elif kind == "m110":  # Knight's M110 SASS 7.62 marksman, tan with long scope + suppressor
        TANF = (0.56, 0.49, 0.36)
        g.box(-0.022, 0.022, -0.02, 0.26, -0.02, 0.07, TANF)             # upper / lower
        g.box(-0.028, 0.028, 0.26, 0.48, -0.03, 0.065, TANF)             # free-float rail
        g.box(-0.012, 0.012, 0.48, 0.58, 0.005, 0.035, METAL)
        g.box(-0.022, 0.022, 0.58, 0.76, -0.003, 0.043, METAL)           # suppressor
        g.box(-0.016, 0.016, 0.06, 0.14, -0.18, -0.03, TANF)             # 20-rd mag
        g.box(-0.015, 0.015, -0.03, 0.01, -0.12, -0.03, POLY)
        g.box(-0.024, 0.024, -0.34, -0.04, -0.07, 0.06, TANF)            # adjustable stock
        g.box(-0.02, 0.02, -0.24, -0.10, 0.06, 0.09, TANF)
        g.box(-0.024, 0.024, 0.0, 0.30, 0.10, 0.15, METAL)               # scope
        g.box(-0.032, 0.032, 0.24, 0.32, 0.095, 0.16, METAL)
        g.box(-0.026, 0.026, 0.315, 0.325, 0.105, 0.15, LENS)
        g.box(-0.012, 0.012, 0.05, 0.07, 0.07, 0.10, METAL_L); g.box(-0.012, 0.012, 0.20, 0.22, 0.07, 0.10, METAL_L)
        grips = {"GripR": (0, -0.01, -0.07), "GripL": (0, 0.34, -0.03), "Muzzle": (0, 0.77, 0.02)}
    elif kind == "fal":  # FN FAL 50.00: black synthetic furniture, tall receiver, long flash hider, iron sights
        WOOD = (0.17, 0.17, 0.18); BLK = (0.08, 0.08, 0.085)
        g.box(-0.022, 0.022, -0.06, 0.24, -0.035, 0.055, BLK)            # receiver
        g.box(-0.018, 0.018, 0.0, 0.20, 0.055, 0.07, METAL)              # top cover
        g.box(-0.012, 0.012, -0.05, -0.02, 0.055, 0.085, BLK)            # rear aperture
        g.box(-0.03, -0.022, 0.18, 0.22, 0.0, 0.02, METAL_L)             # charging handle (left)
        g.box(-0.028, 0.028, 0.24, 0.48, -0.03, 0.045, WOOD)             # handguard
        g.box(-0.010, 0.010, 0.48, 0.80, 0.0, 0.025, METAL)              # barrel
        g.box(-0.012, 0.012, 0.50, 0.53, 0.025, 0.06, METAL)             # gas block
        g.box(-0.008, 0.008, 0.70, 0.73, 0.025, 0.085, BLK)              # front sight tower
        g.box(-0.015, 0.015, 0.78, 0.88, -0.003, 0.028, METAL_L)         # flash hider
        g.box(-0.017, 0.017, 0.12, 0.21, -0.15, -0.03, BLK)              # 20-rd mag
        g.box(-0.015, 0.015, -0.03, 0.01, -0.12, -0.03, WOOD)            # pistol grip
        g.box(-0.024, 0.024, -0.42, -0.06, -0.06, 0.05, WOOD)            # fixed stock
        g.box(-0.024, 0.024, -0.42, -0.30, -0.12, 0.05, WOOD)            # butt
        g.box(-0.026, 0.026, -0.44, -0.42, -0.12, 0.05, METAL)           # butt plate
        grips = {"GripR": (0, -0.01, -0.07), "GripL": (0, 0.34, -0.03), "Muzzle": (0, 0.89, 0.013)}
    elif kind == "svd":  # Dragunov SVD with skeleton wood stock and PSO-1 scope offset left
        WOOD = (0.48, 0.25, 0.11); BLK = (0.09, 0.09, 0.09)
        g.box(-0.022, 0.022, -0.04, 0.26, -0.03, 0.05, METAL)            # receiver
        g.box(-0.02, 0.02, -0.02, 0.24, 0.05, 0.065, METAL_L)            # dust cover
        g.box(-0.026, 0.026, 0.26, 0.46, -0.025, 0.045, WOOD)            # handguard
        g.box(-0.010, 0.010, 0.46, 0.86, 0.0, 0.025, METAL)              # long barrel
        g.box(-0.016, 0.016, 0.84, 0.90, -0.003, 0.028, METAL_L)         # slotted flash hider
        g.box(-0.016, 0.016, 0.06, 0.14, -0.16, -0.03, BLK)              # 10-rd mag
        g.box(-0.024, 0.024, -0.42, -0.04, 0.0, 0.05, WOOD)              # skeleton stock: top bar
        g.box(-0.024, 0.024, -0.42, -0.30, -0.12, 0.05, WOOD)            # butt
        g.box(-0.018, 0.018, -0.12, -0.04, -0.12, 0.0, WOOD)             # grip post
        g.box(-0.018, 0.018, -0.30, -0.12, -0.12, -0.09, WOOD)           # bottom bar
        g.box(-0.024, 0.0, -0.06, 0.22, 0.08, 0.13, BLK)                 # PSO-1 scope (offset left)
        g.box(-0.03, 0.004, 0.16, 0.24, 0.075, 0.135, BLK)
        g.box(-0.022, -0.002, 0.235, 0.245, 0.085, 0.125, LENS)
        g.box(-0.024, 0.0, 0.0, 0.12, 0.065, 0.08, BLK)                  # side mount
        grips = {"GripR": (0, -0.08, -0.06), "GripL": (0, 0.34, -0.02), "Muzzle": (0, 0.91, 0.013)}
    else:  # M249 SAW-style machine gun
        g.box(-0.04, 0.04, -0.05, 0.30, -0.02, 0.08, METAL)
        g.box(-0.03, 0.03, 0.15, 0.28, 0.08, 0.12, METAL_L)             # carry handle
        g.box(-0.014, 0.014, 0.30, 0.76, 0.02, 0.05, METAL_L)
        g.box(-0.022, 0.022, 0.30, 0.50, 0.05, 0.065, METAL)            # heat shield
        g.box(-0.012, 0.012, 0.30, 0.56, -0.015, 0.015, METAL)          # gas tube
        g.box(-0.035, 0.035, 0.30, 0.44, -0.04, 0.02, POLY)             # handguard
        g.box(-0.13, -0.04, 0.04, 0.20, -0.14, 0.02, OLIVE)             # ammo box (left)
        g.box(-0.13, -0.04, 0.04, 0.20, 0.02, 0.03, POUCH)
        g.box(-0.04, -0.02, 0.10, 0.14, 0.02, 0.06, BRASS)              # linked belt
        g.box(-0.024, 0.024, -0.38, -0.05, 0.02, 0.05, METAL)           # skeletal stock
        g.box(-0.024, 0.024, -0.38, -0.05, -0.07, -0.04, METAL)
        g.box(-0.028, 0.028, -0.40, -0.36, -0.09, 0.06, POLY)
        g.box(-0.018, 0.018, 0.0, 0.05, -0.11, -0.02, POLY)             # pistol grip
        g.box(-0.024, -0.010, 0.56, 0.74, -0.03, -0.01, METAL)           # folded bipod
        g.box(0.010, 0.024, 0.56, 0.74, -0.03, -0.01, METAL)
        grips = {"GripR": (0, 0.02, -0.07), "GripL": (0, 0.34, -0.04), "Muzzle": (0, 0.77, 0.035)}
    return g, grips


def build_weapon(kind, loc, parent):
    g, grips = weapon_grid(kind)
    ob = g.build("Weapon", (0, 0, 0))
    ob.location = loc
    if parent:
        ob.parent = parent
    for n, p in grips.items():
        empty(n, p, ob)
    return ob


# ---------------------------------------------------------------- soldiers
# file key -> (weapon, head style, back style, weapon position)
# guns are shouldered: butt in the shoulder pocket (y ~ 0.12), grip ahead of it by the stock length
def shoulder(stock):
    return (0.15, 0.12 + stock, 1.36)
PISTOL_POS = (0.0, 0.52, 1.42)          # two-handed, arms out at shoulder height
FLAME_POS = (0.12, 0.34, 1.14)          # wand held at the hip
LOADOUTS = {
    "shotgun": ("shotgun", "helmet", "pack", shoulder(0.40)),
    "sniper":  ("sniper", "boonie", "dragbag", shoulder(0.44)),
    "mg":      ("mg", "goggles", "ammo", shoulder(0.40)),
    "m4":      ("m4", "nvg", "pack", shoulder(0.32)),
    "m60":     ("m60", "helmet", "ammo", shoulder(0.44)),
    "m14":     ("m14", "nvg", "pack", shoulder(0.34)),
    "barrett": ("barrett", "boonie", "dragbag", shoulder(0.54)),
    "m1911":   ("m1911", "helmet", "pack", PISTOL_POS),
    "m9":      ("m9", "nvg", "pack", PISTOL_POS),
    "flame":   ("flame", "gasmask", "tanks", FLAME_POS),
    "rpg7":    ("rpg7", "helmet", "rockets", (0.15, 0.52, 1.47)),
    "benelli": ("benelli", "goggles", "pack", shoulder(0.34)),
    "saiga":   ("saiga", "helmet", "pack", shoulder(0.34)),
    "ak74":    ("ak74", "helmet", "pack", shoulder(0.30)),
    "akm":     ("akm", "goggles", "pack", shoulder(0.38)),
    "g36c":    ("g36c", "nvg", "pack", shoulder(0.30)),
    "scar":    ("scar", "nvg", "pack", shoulder(0.32)),
    "kamikaze": ("detonator", "balaclava", "none", PISTOL_POS, "vest"),
    "m32":     ("m32", "helmet", "ammo", shoulder(0.32)),
    "grenadier": ("m9", "helmet", "pack", PISTOL_POS, "grenadier"),
    "p90":     ("p90", "nvg", "pack", shoulder(0.22)),
    "mp5":     ("mp5", "gasmask", "pack", shoulder(0.28)),
    "ump45":   ("ump45", "helmet", "pack", shoulder(0.30)),
    "slugger": ("bat", "bare", "none", (0.30, 0.30, 1.10), "brute"),
    "mosin":   ("mosin", "boonie", "pack", shoulder(0.46)),
    "awm":     ("awm", "boonie", "dragbag", shoulder(0.44)),
    "sw500":   ("sw500", "helmet", "pack", PISTOL_POS),
    "glock":   ("glock", "nvg", "pack", PISTOL_POS),
    "deagle":  ("deagle", "goggles", "pack", PISTOL_POS),
    "ksg":     ("ksg", "nvg", "pack", shoulder(0.24)),
    "aa12":    ("aa12", "helmet", "pack", shoulder(0.34)),
    "m590":    ("m590", "goggles", "pack", shoulder(0.36)),
    "m110":    ("m110", "helmet", "pack", shoulder(0.34)),
    "svd":     ("svd", "boonie", "pack", shoulder(0.42)),
    "fal":     ("fal", "helmet", "pack", shoulder(0.42)),
}

def soldier(key):
    lo = LOADOUTS[key]
    weapon, head_style, back, wpos = lo[:4]
    body = lo[4] if len(lo) > 4 else "standard"
    clear()
    root = empty("Soldier", (0, 0, 0), None)
    vs = 0.04

    def part(name, pivot, fill):
        g = Grid(vs)
        fill(g)
        ob = g.build(name, pivot)
        ob.parent = root
        return ob

    # one soldier for every loadout (the M4A1 rifleman): only the weapon, its pouches and the team tape change
    RG = (0.33, 0.35, 0.27); RG_D = (0.27, 0.29, 0.22); RG_L = (0.38, 0.40, 0.31)

    def leg(sign):
        def f(g):
            x0, x1 = (0.02, 0.23) if sign > 0 else (-0.23, -0.02)
            g.box(x0, x1, -0.13, 0.13, 0.17, 0.88, 'camo')                 # OCP trousers
            g.box(x0 - 0.005, x1 + 0.005, -0.135, 0.135, 0.62, 0.72, team(1.0))   # team tape round the thigh
            g.box(x0, x1, -0.14, 0.15, 0.03, 0.17, COYOTE)                 # coyote combat boots
            g.box(x0, x1, -0.14, 0.18, 0.0, 0.04, SOLE)
            g.box(x0 + 0.02, x1 - 0.02, 0.13, 0.17, 0.42, 0.54, COYOTE_D)  # knee pads
            g.box(x0 + 0.02, x1 - 0.02, 0.16, 0.17, 0.46, 0.50, STRAP)
            g.box(x0, x1, 0.13, 0.15, 0.24, 0.36, 'camo')                  # bloused shin
            if sign > 0 and weapon in ("m1911", "m9", "glock", "deagle", "sw500"):
                g.box(x1, x1 + 0.045, -0.07, 0.07, 0.60, 0.80, COYOTE_D)   # drop-leg holster
            if sign < 0:
                g.box(x0 - 0.045, x0, -0.07, 0.07, 0.58, 0.72, COYOTE_D)   # thigh mag pouch
        return f

    def torso(g):
        g.box(-0.22, 0.22, -0.13, 0.13, 0.88, 1.44, 'camo')                # combat shirt, deeper chest
        g.box(-0.20, 0.20, -0.12, 0.12, 1.44, 1.48, 'camo')                # rounded shoulders
        g.box(-0.235, 0.235, -0.145, 0.145, 0.88, 0.95, COYOTE)            # rigger's belt
        g.box(-0.03, 0.03, 0.145, 0.16, 0.895, 0.935, BUCKLE)
        g.box(0.235, 0.27, -0.06, 0.07, 0.86, 0.98, COYOTE_D)              # dump pouch (right hip)
        g.box(-0.27, -0.235, -0.04, 0.06, 0.88, 0.98, COYOTE_D)            # canteen / utility (left hip)
        # plate carrier: thick front and back plates, cummerbund round the sides, padded shoulder straps
        g.box(-0.20, 0.20, 0.13, 0.205, 1.00, 1.40, RG)                    # front plate bag
        g.box(-0.20, 0.20, -0.205, -0.13, 1.00, 1.38, RG)                  # back plate bag
        g.box(-0.235, 0.235, -0.16, 0.16, 1.00, 1.20, RG_D)                # cummerbund
        for sx in (-1, 1):
            g.box(sx * 0.155 - 0.04, sx * 0.155 + 0.04, -0.17, 0.17, 1.40, 1.50, RG_L)   # shoulder straps
            g.box(sx * 0.235 - (0.03 if sx > 0 else 0), sx * 0.235 + (0.0 if sx > 0 else 0.03), -0.08, 0.06, 1.04, 1.18, COYOTE_D)  # side pouches
        g.box(-0.19, 0.19, 0.205, 0.215, 1.36, 1.40, RG_D)                 # top edge binding
        g.box(-0.19, 0.19, 0.205, 0.215, 1.00, 1.03, RG_D)
        for x in (-0.18, -0.06, 0.06):                                     # triple mag pouch with flaps
            g.box(x + 0.005, x + 0.115, 0.205, 0.265, 1.04, 1.19, COYOTE)
            g.box(x + 0.015, x + 0.105, 0.26, 0.27, 1.16, 1.20, COYOTE_D)
            g.box(x + 0.05, x + 0.07, 0.265, 0.275, 1.10, 1.14, STRAP)
        g.box(-0.12, 0.12, 0.205, 0.25, 1.22, 1.35, COYOTE_D)              # admin pouch
        g.box(-0.05, 0.05, 0.245, 0.255, 1.26, 1.32, team(1.0))            # team patch on the admin pouch
        g.box(0.12, 0.19, 0.205, 0.24, 1.24, 1.37, COYOTE)                 # radio pouch + antenna
        g.box(0.15, 0.165, -0.20, -0.18, 1.38, 1.62, STRAP)
        g.box(-0.15, 0.15, -0.30, -0.205, 1.03, 1.36, COYOTE)              # assault pack
        g.box(-0.12, 0.12, -0.32, -0.30, 1.08, 1.30, COYOTE_D)
        g.box(-0.15, 0.15, -0.30, -0.205, 1.36, 1.40, COYOTE_D)
        if body == "vest":                                                 # the bomber's "weapon": explosive vest over the kit
            C4 = (0.80, 0.76, 0.62); TAPE2 = (0.20, 0.20, 0.18)
            for x in (-0.19, -0.07, 0.05):
                for zz in (1.03, 1.19):
                    g.box(x, x + 0.11, 0.265, 0.32, zz, zz + 0.14, C4)
                    g.box(x, x + 0.11, 0.315, 0.325, zz + 0.05, zz + 0.08, TAPE2)
            g.box(-0.16, 0.16, 0.32, 0.335, 1.16, 1.20, (0.75, 0.10, 0.08))
            g.box(-0.02, 0.02, 0.32, 0.335, 1.02, 1.36, (0.85, 0.72, 0.10))
            g.box(0.10, 0.15, 0.32, 0.35, 1.30, 1.37, (0.12, 0.12, 0.12))
        if body == "grenadier":
            for x in (-0.19, -0.11, -0.03, 0.05, 0.13):
                g.box(x, x + 0.06, 0.205, 0.26, 1.22, 1.30, (0.24, 0.28, 0.18))   # frags on the carrier
                g.box(x + 0.02, x + 0.04, 0.205, 0.26, 1.30, 1.33, (0.40, 0.40, 0.38))
        if back == "rockets":
            for x in (-0.14, 0.02):
                g.box(x, x + 0.12, -0.36, -0.30, 1.28, 1.58, (0.30, 0.34, 0.22))   # spare RPG rockets on the pack
        if weapon in ("shotgun", "benelli", "ksg", "m590", "saiga", "aa12"):
            for x in range(5):
                xx = -0.20 + x * 0.04
                g.box(xx, xx + 0.03, 0.235, 0.265, 1.20, 1.24, (0.55, 0.12, 0.08))   # shell caddy

    def arm(sign):
        def f(g):
            x0, x1 = (0.265, 0.415) if sign > 0 else (-0.415, -0.265)
            g.box(x0, x1, -0.10, 0.10, 0.97, 1.48, 'camo')                 # sleeve
            g.box(x0 - 0.005, x1 + 0.005, -0.105, 0.105, 1.26, 1.40, team(1.0))   # team armband
            g.box(x0, x1, -0.10, 0.10, 0.86, 0.97, (0.20, 0.20, 0.16))     # gloves
            g.box(x0, x1, -0.105, 0.105, 0.97, 1.01, COYOTE_D)             # cuff
            g.box(x0, x1, 0.10, 0.11, 1.10, 1.18, COYOTE_D)                # elbow pad
            g.box(x0 + (0.0 if sign > 0 else 0.0), x1, -0.11, 0.11, 1.42, 1.48, RG_L)   # carrier shoulder pad
        return f

    def head(g):
        g.box(-0.15, 0.15, -0.15, 0.15, 1.50, 1.80, SKIN)
        g.box(-0.08, 0.08, -0.08, 0.08, 1.46, 1.50, SKIN_D)
        g.box(-0.075, -0.045, 0.11, 0.155, 1.645, 1.675, EYE)
        g.box(0.045, 0.075, 0.11, 0.155, 1.645, 1.675, EYE)
        g.box(-0.11, -0.03, 0.11, 0.155, 1.69, 1.725, BROW)
        g.box(0.03, 0.11, 0.11, 0.155, 1.69, 1.725, BROW)
        g.box(-0.06, 0.06, 0.11, 0.155, 1.53, 1.57, SKIN_D)
        # ACH helmet with cover, NVG mount, ear pro and chin strap (same for everyone)
        g.box(-0.18, 0.18, -0.18, 0.18, 1.72, 1.88, COYOTE)
        g.box(-0.15, 0.15, -0.15, 0.15, 1.88, 1.91, COYOTE)
        g.box(-0.19, 0.19, -0.19, 0.19, 1.71, 1.75, COYOTE_D)
        g.box(-0.18, 0.18, -0.19, -0.15, 1.60, 1.74, COYOTE)
        g.box(0.15, 0.19, -0.05, 0.05, 1.58, 1.70, (0.20, 0.22, 0.18))     # ear protection
        g.box(-0.19, -0.15, -0.05, 0.05, 1.58, 1.70, (0.20, 0.22, 0.18))
        g.box(0.15, 0.17, -0.02, 0.02, 1.50, 1.58, STRAP)
        g.box(-0.17, -0.15, -0.02, 0.02, 1.50, 1.58, STRAP)
        g.box(-0.03, 0.03, 0.17, 0.21, 1.80, 1.86, STRAP)
        g.box(-0.05, 0.05, 0.19, 0.25, 1.83, 1.89, (0.12, 0.13, 0.12))
        g.box(-0.18, 0.18, -0.22, -0.18, 1.78, 1.84, (0.12, 0.12, 0.12))   # counterweight pouch

    # legs in two pieces: thigh (hip pivot) and shin (knee pivot, child of the thigh) so the knees can bend
    class Clip:
        def __init__(self, g, lo, hi): self.g, self.lo, self.hi = g, lo, hi
        def box(self, x0, x1, y0, y1, z0, z1, col, **kw):
            z0, z1 = max(z0, self.lo), min(z1, self.hi)
            if z1 > z0: self.g.box(x0, x1, y0, y1, z0, z1, col, **kw)
    KNEE = 0.48
    for nm, sn, sx, sg in (("LeftLeg", "LeftShin", -0.12, -1), ("RightLeg", "RightShin", 0.12, 1)):
        thigh = part(nm, (sx, 0, 0.88), lambda g, s=sg: leg(s)(Clip(g, KNEE, 9.0)))
        shin = part(sn, (sx, 0, KNEE), lambda g, s=sg: leg(s)(Clip(g, -1.0, KNEE)))
        shin.parent = thigh
        shin.location = (0, 0, KNEE - 0.88)
    part("Torso", (0, 0, 0.88), torso)
    part("LeftArm", (-0.34, 0, 1.44), arm(-1))
    part("RightArm", (0.34, 0, 1.44), arm(1))
    part("Head", (0, 0, 1.48), head)
    build_weapon(weapon, wpos, root)

    bpy.ops.object.select_all(action='SELECT')
    path = os.path.join(OUT, f"soldier_{key}.glb")
    bpy.ops.export_scene.gltf(filepath=path, export_format='GLB', use_selection=True,
                              export_vertex_color='ACTIVE', export_yup=True, export_apply=True)
    print("wrote", path)


ONLY = os.environ.get("ONLY", "")
for k in LOADOUTS:
    if ONLY and k not in ONLY.split(","):
        continue
    soldier(k)
