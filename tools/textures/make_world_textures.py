# 2K tileable world material textures for VoxWar, made from Blender procedural shader nodes and baked with Cycles.
# Every pattern is built on a 4D torus (cos/sin of u and v) or on whole-number repeats, so each texture tiles seamlessly.
# Each material bakes two maps: colour and height. Post-processing (numpy) packs them into one RGBA image:
#   RGB = colour detail as a ratio around mid-grey (0.5 = the voxel / terrain palette colour unchanged), A = height.
# Output: /home/claude/game/textures/world/<name>.png
import bpy, math, os, sys, time
import numpy as np

RES = int(os.environ.get("RES", "2048"))
OUT = "/home/claude/game/textures/world"
TMP = "/tmp/wtex"
os.makedirs(OUT, exist_ok=True); os.makedirs(TMP, exist_ok=True)
only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.samples = 1
sc.cycles.use_denoising = False
sc.render.bake.margin = 0
for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
bpy.ops.mesh.primitive_plane_add(size=2)
plane = bpy.context.active_object
TAU = 2 * math.pi


class G:
    """tiny node-graph builder: values are output sockets"""
    def __init__(self, mat):
        self.nt = mat.node_tree; self.nt.nodes.clear()
        self.out = self.nt.nodes.new("ShaderNodeOutputMaterial")
        self.emit = self.nt.nodes.new("ShaderNodeEmission")
        self.nt.links.new(self.emit.outputs[0], self.out.inputs[0])
        tc = self.nt.nodes.new("ShaderNodeTexCoord")
        sep = self.nt.nodes.new("ShaderNodeSeparateXYZ"); self.nt.links.new(tc.outputs["UV"], sep.inputs[0])
        self.u, self.v = sep.outputs[0], sep.outputs[1]

    def node(self, kind, **props):
        n = self.nt.nodes.new(kind)
        for k, v in props.items(): setattr(n, k, v)
        return n

    def link(self, a, b):
        if isinstance(a, (int, float)): b.default_value = a
        elif isinstance(a, tuple): b.default_value = a
        else: self.nt.links.new(a, b)

    def m(self, op, a, b=0.0, c=0.0):
        n = self.node("ShaderNodeMath", operation=op)
        self.link(a, n.inputs[0]); self.link(b, n.inputs[1]); self.link(c, n.inputs[2])
        return n.outputs[0]
    def add(self, a, b): return self.m("ADD", a, b)
    def sub(self, a, b): return self.m("SUBTRACT", a, b)
    def mul(self, a, b): return self.m("MULTIPLY", a, b)
    def mad(self, a, b, c): return self.m("MULTIPLY_ADD", a, b, c)
    def fract(self, a): return self.m("FRACT", a)
    def floor(self, a): return self.m("FLOOR", a)
    def mn(self, a, b): return self.m("MINIMUM", a, b)
    def mx(self, a, b): return self.m("MAXIMUM", a, b)
    def sstep(self, e0, e1, x): return self.m("SMOOTHSTEP", x, e0, e1) if False else self._ss(e0, e1, x)
    def _ss(self, e0, e1, x):
        n = self.node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        self.link(x, n.inputs["Value"]); n.inputs["From Min"].default_value = e0; n.inputs["From Max"].default_value = e1
        return n.outputs["Result"]
    def cos(self, a): return self.m("COSINE", a)
    def sin(self, a): return self.m("SINE", a)
    def abs(self, a): return self.m("ABSOLUTE", a)
    def mod(self, a, b): return self.m("FLOORED_MODULO", a, b)

    def torus(self, ru, rv, u=None, v=None, ou=0.0, ov=0.0):
        """4D point on a torus: features repeat exactly once per tile; ru / rv set how many fit across u / v"""
        u = self.u if u is None else u; v = self.v if v is None else v
        au = self.mul(self.add(u, ou), TAU); av = self.mul(self.add(v, ov), TAU)
        cx = self.node("ShaderNodeCombineXYZ")
        self.link(self.mul(self.cos(au), ru), cx.inputs[0]); self.link(self.mul(self.sin(au), ru), cx.inputs[1])
        self.link(self.mul(self.cos(av), rv), cx.inputs[2])
        return cx.outputs[0], self.mul(self.sin(av), rv)

    def noise(self, ru, rv, detail=4.0, rough=0.55, dist=0.0, u=None, v=None, seed=0.0):
        vec, w = self.torus(ru, rv, u, v)
        n = self.node("ShaderNodeTexNoise", noise_dimensions="4D")
        self.link(vec, n.inputs["Vector"]); self.link(self.add(w, seed * 17.31), n.inputs["W"])
        n.inputs["Scale"].default_value = 1.0; n.inputs["Detail"].default_value = detail
        n.inputs["Roughness"].default_value = rough; n.inputs["Distortion"].default_value = dist
        return n.outputs["Fac"]

    def voronoi(self, ru, rv, feature="F1", rand=1.0, u=None, v=None, seed=0.0, out="Distance"):
        vec, w = self.torus(ru, rv, u, v)
        n = self.node("ShaderNodeTexVoronoi", voronoi_dimensions="4D", feature=feature)
        self.link(vec, n.inputs["Vector"]); self.link(self.add(w, seed * 9.7), n.inputs["W"])
        n.inputs["Scale"].default_value = 1.0; n.inputs["Randomness"].default_value = rand
        return n.outputs[out]

    def white(self, a, b):
        cx = self.node("ShaderNodeCombineXYZ"); self.link(a, cx.inputs[0]); self.link(b, cx.inputs[1])
        n = self.node("ShaderNodeTexWhiteNoise", noise_dimensions="3D"); self.link(cx.outputs[0], n.inputs["Vector"])
        return n.outputs["Value"]

    def ramp(self, x, stops):
        n = self.node("ShaderNodeValToRGB")
        el = n.color_ramp.elements
        while len(el) > len(stops): el.remove(el[-1])
        while len(el) < len(stops): el.new(0.5)
        for e, (p, c) in zip(el, stops): e.position = p; e.color = (c[0], c[1], c[2], 1.0)
        self.link(x, n.inputs[0])
        return n.outputs[0]

    def mixc(self, f, a, b):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type="MIX")
        ins = [s for s in n.inputs if s.type == "RGBA"]
        self.link(f, n.inputs[0]); self.link(a, ins[0]); self.link(b, ins[1])
        return [s for s in n.outputs if s.type == "RGBA"][0]

    def mulc(self, a, f):
        n = self.node("ShaderNodeMix", data_type="RGBA", blend_type="MULTIPLY")
        ins = [s for s in n.inputs if s.type == "RGBA"]
        n.inputs[0].default_value = 1.0
        self.link(a, ins[0])
        if isinstance(f, (int, float)): ins[1].default_value = (f, f, f, 1.0); return [s for s in n.outputs if s.type == "RGBA"][0]
        cx = self.node("ShaderNodeCombineXYZ")
        for i in range(3): self.link(f, cx.inputs[i])
        self.nt.links.new(cx.outputs[0], ins[1])
        return [s for s in n.outputs if s.type == "RGBA"][0]

    def emit_out(self, sock):
        self.link(sock, self.emit.inputs["Color"])


def bake(name, build):
    t0 = time.time()
    res = {}
    for chan in ("color", "height"):
        mat = bpy.data.materials.new(name + chan); mat.use_nodes = True
        g = G(mat)
        col, h = build(g)
        if chan == "color": g.emit_out(col)
        else:
            cx = g.node("ShaderNodeCombineXYZ")
            for i in range(3): g.link(h, cx.inputs[i])
            g.nt.links.new(cx.outputs[0], g.emit.inputs["Color"])
        img = bpy.data.images.new(name + chan, RES, RES, alpha=False, float_buffer=True)
        img.colorspace_settings.name = "Non-Color"
        tn = g.nt.nodes.new("ShaderNodeTexImage"); tn.image = img
        g.nt.nodes.active = tn
        plane.data.materials.clear(); plane.data.materials.append(mat)
        bpy.ops.object.bake(type="EMIT")
        a = np.array(img.pixels[:], np.float32).reshape(RES, RES, 4)[::-1, :, :3]
        res[chan] = a
        bpy.data.images.remove(img); bpy.data.materials.remove(mat)
    np.save(os.path.join(TMP, name + ".npy"), np.dstack([res["color"], res["height"][..., :1]]))
    print("baked %-9s %.0fs" % (name, time.time() - t0), flush=True)


# ------------------------------------------------------------------ materials
def grass(g):
    base = g.noise(1.2, 1.2, 3, 0.5)
    clumps = g.voronoi(9, 9, out="Color")
    blades = g.noise(60, 60, 2, 0.7, dist=0.4, seed=2)
    blades2 = g.noise(18, 90, 2, 0.6, seed=3)
    col = g.ramp(base, [(0.3, (0.16, 0.30, 0.08)), (0.5, (0.22, 0.40, 0.11)), (0.7, (0.30, 0.44, 0.13))])
    col = g.mixc(g.mul(g.sstep(0.55, 0.85, blades), 0.55), col, (0.38, 0.52, 0.16, 1))      # sunlit blade tips
    col = g.mixc(g.mul(g.sstep(0.6, 0.3, blades2), 0.5), col, (0.10, 0.20, 0.05, 1))       # shadowed gaps
    dry = g.sstep(0.62, 0.78, g.noise(4, 4, 3, 0.6, seed=5))
    col = g.mixc(g.mul(dry, 0.45), col, (0.42, 0.40, 0.18, 1))                              # dry patches
    soil = g.sstep(0.72, 0.82, g.noise(7, 7, 4, 0.6, seed=7))
    col = g.mixc(g.mul(soil, 0.6), col, (0.26, 0.20, 0.12, 1))
    h = g.add(g.mul(blades, 0.6), g.mul(base, 0.4))
    return col, h

def dirt(g):
    base = g.noise(2, 2, 5, 0.6)
    col = g.ramp(base, [(0.3, (0.23, 0.17, 0.11)), (0.55, (0.33, 0.25, 0.16)), (0.75, (0.40, 0.31, 0.21))])
    peb = g.voronoi(26, 26, rand=0.9)
    pebm = g.sstep(0.28, 0.18, peb)
    pebc = g.ramp(g.voronoi(26, 26, rand=0.9, out="Color"), [(0.0, (0.30, 0.28, 0.25)), (1.0, (0.52, 0.48, 0.42))])
    col = g.mixc(pebm, col, pebc)
    fine = g.noise(80, 80, 2, 0.6, seed=4)
    col = g.mulc(col, g.add(0.85, g.mul(fine, 0.3)))
    cracks = g.sstep(0.035, 0.0, g.voronoi(5, 5, feature="DISTANCE_TO_EDGE", seed=3))
    col = g.mulc(col, g.sub(1.0, g.mul(cracks, 0.35)))
    h = g.sub(g.add(g.mul(pebm, 0.6), g.mul(base, 0.35)), g.mul(cracks, 0.3))
    return col, h

def rock(g):
    strata = g.noise(1.0, 7.0, 6, 0.6, dist=0.3)
    col = g.ramp(strata, [(0.25, (0.24, 0.23, 0.21)), (0.5, (0.36, 0.35, 0.32)), (0.75, (0.47, 0.45, 0.41))])
    blocks = g.voronoi(3, 5, feature="DISTANCE_TO_EDGE", rand=0.8)
    cr = g.sstep(0.05, 0.0, blocks)
    fine = g.noise(40, 40, 4, 0.7, seed=6)
    col = g.mulc(col, g.add(0.8, g.mul(fine, 0.4)))
    lich = g.sstep(0.7, 0.8, g.noise(10, 10, 4, 0.6, seed=9))
    col = g.mixc(g.mul(lich, 0.35), col, (0.50, 0.50, 0.38, 1))
    col = g.mulc(col, g.sub(1.0, g.mul(cr, 0.55)))
    h = g.sub(g.add(g.mul(strata, 0.5), g.mul(fine, 0.3)), g.mul(cr, 0.5))
    return col, h

def snow(g):
    rip = g.noise(1.5, 9.0, 3, 0.5, dist=0.6)
    fine = g.noise(70, 70, 2, 0.6, seed=2)
    col = g.ramp(rip, [(0.3, (0.80, 0.84, 0.90)), (0.7, (0.93, 0.95, 0.97))])
    col = g.mulc(col, g.add(0.95, g.mul(fine, 0.08)))
    spark = g.sstep(0.06, 0.02, g.voronoi(140, 140))
    col = g.mixc(g.mul(spark, 0.7), col, (1.0, 1.0, 1.0, 1))
    h = g.add(g.mul(rip, 0.8), g.mul(fine, 0.2))
    return col, h

def bark(g):
    ridges = g.noise(14, 1.5, 5, 0.6, dist=0.5)
    furrow = g.sstep(0.06, 0.0, g.voronoi(10, 2.2, feature="DISTANCE_TO_EDGE", rand=0.9))
    col = g.ramp(ridges, [(0.3, (0.16, 0.11, 0.07)), (0.55, (0.30, 0.22, 0.15)), (0.8, (0.40, 0.31, 0.22))])
    col = g.mulc(col, g.sub(1.0, g.mul(furrow, 0.6)))
    moss = g.sstep(0.68, 0.78, g.noise(3, 3, 4, 0.6, seed=4))
    col = g.mixc(g.mul(moss, 0.4), col, (0.26, 0.32, 0.14, 1))
    h = g.sub(ridges, g.mul(furrow, 0.6))
    return col, h

def leaves(g):
    cell = g.voronoi(16, 16, rand=1.0)
    cid = g.voronoi(16, 16, rand=1.0, out="Color")
    leaf = g.sstep(0.62, 0.35, cell)
    col = g.ramp(cid, [(0.0, (0.15, 0.30, 0.08)), (0.5, (0.24, 0.42, 0.12)), (1.0, (0.36, 0.52, 0.16))])
    vein = g.sstep(0.025, 0.0, g.voronoi(16, 16, feature="DISTANCE_TO_EDGE", rand=1.0))
    col = g.mulc(col, g.add(0.45, g.mul(leaf, 0.55)))
    col = g.mulc(col, g.sub(1.0, g.mul(vein, 0.4)))
    small = g.sstep(0.5, 0.3, g.voronoi(34, 34, seed=3))
    col = g.mulc(col, g.add(0.85, g.mul(small, 0.2)))
    h = g.add(g.mul(leaf, 0.8), g.mul(small, 0.2))
    return col, h

def needles(g):
    a = g.noise(90, 4, 2, 0.5, dist=0.3)
    b = g.noise(4, 90, 2, 0.5, dist=0.3, seed=2)
    c = g.noise(50, 50, 3, 0.6, seed=5)
    strands = g.mx(g.sstep(0.55, 0.75, a), g.sstep(0.55, 0.75, b))
    col = g.ramp(c, [(0.3, (0.08, 0.17, 0.09)), (0.7, (0.16, 0.30, 0.15))])
    col = g.mixc(g.mul(strands, 0.6), g.mulc(col, 0.6), (0.20, 0.36, 0.18, 1))
    h = g.add(g.mul(strands, 0.7), g.mul(c, 0.3))
    return col, h

def moss(g):
    clump = g.voronoi(20, 20, rand=1.0)
    bump = g.sstep(0.7, 0.1, clump)
    tone = g.noise(4, 4, 4, 0.6)
    col = g.ramp(tone, [(0.3, (0.18, 0.26, 0.08)), (0.6, (0.30, 0.40, 0.12)), (0.8, (0.42, 0.48, 0.16))])
    col = g.mulc(col, g.add(0.6, g.mul(bump, 0.5)))
    spore = g.sstep(0.06, 0.0, g.voronoi(70, 70, seed=4))
    col = g.mixc(g.mul(spore, 0.6), col, (0.55, 0.55, 0.22, 1))
    h = g.add(g.mul(bump, 0.7), g.mul(tone, 0.3))
    return col, h

def concrete(g):
    stains = g.noise(1.5, 1.5, 5, 0.6)
    col = g.ramp(stains, [(0.3, (0.50, 0.50, 0.48)), (0.6, (0.60, 0.60, 0.58)), (0.8, (0.66, 0.66, 0.63))])
    fine = g.noise(110, 110, 2, 0.6, seed=3)
    col = g.mulc(col, g.add(0.92, g.mul(fine, 0.16)))
    pores = g.sstep(0.07, 0.03, g.voronoi(60, 60, seed=5))
    col = g.mulc(col, g.sub(1.0, g.mul(pores, 0.45)))
    # formwork panels: two across, two down, with tie holes
    su = g.abs(g.sub(g.fract(g.mul(g.u, 2.0)), 0.5)); sv = g.abs(g.sub(g.fract(g.mul(g.v, 2.0)), 0.5))
    seam = g.mx(g.sstep(0.494, 0.5, su), g.sstep(0.494, 0.5, sv))
    tu = g.abs(g.sub(g.fract(g.add(g.mul(g.u, 4.0), 0.5)), 0.5)); tv = g.abs(g.sub(g.fract(g.add(g.mul(g.v, 4.0), 0.5)), 0.5))
    tie = g.sstep(0.03, 0.02, g.m("POWER", g.add(g.mul(tu, tu), g.mul(tv, tv)), 0.5))
    streak = g.mul(g.sstep(0.55, 0.8, g.noise(30, 1.2, 3, 0.5, seed=8)), 0.25)
    col = g.mulc(col, g.sub(1.0, g.add(g.mul(seam, 0.25), g.add(g.mul(tie, 0.5), streak))))
    h = g.sub(g.add(0.6, g.mul(stains, 0.2)), g.add(g.mul(pores, 0.4), g.add(g.mul(seam, 0.3), g.mul(tie, 0.5))))
    return col, h

def stone(g):
    rows = 5.0
    row = g.floor(g.mul(g.v, rows))
    off = g.mul(g.white(row, 1.7), 0.9)
    wobble = g.mul(g.sub(g.noise(3, 3, 2, 0.5, seed=4), 0.5), 0.015)
    uu = g.add(g.add(g.u, off), wobble)
    cnt = 3.0
    bx = g.fract(g.mul(uu, cnt)); by = g.fract(g.mul(g.v, rows))
    bid = g.mod(g.floor(g.mul(uu, cnt)), cnt)
    edge = g.mn(g.mn(g.mul(bx, 1.0 / rows * cnt), g.mul(g.sub(1.0, bx), 1.0 / rows * cnt)), g.mn(by, g.sub(1.0, by)))
    mortar = g.sstep(0.06, 0.02, edge)
    tint = g.white(row, bid)
    col = g.ramp(tint, [(0.0, (0.40, 0.38, 0.35)), (0.5, (0.50, 0.48, 0.44)), (1.0, (0.58, 0.55, 0.50))])
    surf = g.noise(25, 25, 5, 0.65, seed=6)
    col = g.mulc(col, g.add(0.78, g.mul(surf, 0.4)))
    chip = g.sstep(0.68, 0.78, g.noise(12, 12, 4, 0.6, seed=9))
    col = g.mulc(col, g.sub(1.0, g.mul(chip, 0.18)))
    col = g.mixc(mortar, col, (0.33, 0.32, 0.30, 1))
    rnd = g.sstep(0.0, 0.12, edge)
    h = g.sub(g.add(g.mul(rnd, 0.7), g.mul(surf, 0.3)), g.mul(chip, 0.15))
    return col, h

def wood(g):
    rows = 4.0
    row = g.floor(g.mul(g.v, rows))
    pv = g.fract(g.mul(g.v, rows))
    off = g.white(row, 3.3)
    tint = g.white(row, 7.1)
    warp = g.noise(2, 6, 3, 0.5, seed=3)
    grain = g.sin(g.mul(g.add(g.mul(g.v, 64.0), g.mul(warp, 3.0)), TAU))
    grain = g.add(g.mul(grain, 0.5), 0.5)
    fib = g.noise(3, 120, 2, 0.6, seed=5)
    col = g.ramp(tint, [(0.0, (0.48, 0.34, 0.20)), (0.5, (0.58, 0.42, 0.26)), (1.0, (0.66, 0.50, 0.32))])
    col = g.mulc(col, g.add(0.78, g.add(g.mul(grain, 0.16), g.mul(fib, 0.14))))
    knot = g.sstep(0.07, 0.02, g.voronoi(3, 6, seed=8))
    col = g.mulc(col, g.sub(1.0, g.mul(knot, 0.45)))
    gapv = g.sstep(0.03, 0.0, g.mn(pv, g.sub(1.0, pv)))
    ju = g.fract(g.add(g.u, off))
    gapu = g.sstep(0.006, 0.0, g.mn(ju, g.sub(1.0, ju)))
    gap = g.mx(gapv, gapu)
    col = g.mulc(col, g.sub(1.0, g.mul(gap, 0.6)))
    h = g.sub(g.add(0.6, g.add(g.mul(grain, 0.15), g.mul(fib, 0.1))), g.add(g.mul(gap, 0.6), g.mul(knot, 0.2)))
    return col, h

def fabric(g):
    n = 96.0
    wu = g.add(g.mul(g.sin(g.mul(g.u, TAU * n)), 0.5), 0.5)
    wv = g.add(g.mul(g.sin(g.mul(g.v, TAU * n)), 0.5), 0.5)
    check = g.sin(g.mul(g.add(g.u, g.v), TAU * n * 0.5))
    weave = g.add(g.mul(g.mx(wu, wv), 0.7), g.mul(g.add(g.mul(check, 0.5), 0.5), 0.3))
    dirtn = g.noise(2, 2, 5, 0.6, seed=4)
    col = g.ramp(dirtn, [(0.3, (0.50, 0.44, 0.30)), (0.7, (0.62, 0.55, 0.39))])
    col = g.mulc(col, g.add(0.78, g.mul(weave, 0.3)))
    seam = g.sstep(0.012, 0.0, g.abs(g.sub(g.fract(g.mul(g.v, 2.0)), 0.5)))
    col = g.mulc(col, g.sub(1.0, g.mul(seam, 0.3)))
    h = g.add(g.mul(weave, 0.7), g.mul(dirtn, 0.3))
    return col, h

def metal(g):
    spangle = g.voronoi(14, 14, rand=1.0, out="Color")
    col = g.ramp(spangle, [(0.0, (0.40, 0.41, 0.42)), (0.5, (0.50, 0.51, 0.52)), (1.0, (0.58, 0.59, 0.60))])
    edges = g.sstep(0.02, 0.0, g.voronoi(14, 14, feature="DISTANCE_TO_EDGE", rand=1.0))
    col = g.mulc(col, g.sub(1.0, g.mul(edges, 0.15)))
    scratch = g.sstep(0.7, 0.85, g.noise(160, 3, 2, 0.5, seed=4))
    col = g.mulc(col, g.add(1.0, g.mul(scratch, 0.15)))
    rust = g.sstep(0.74, 0.84, g.noise(5, 5, 6, 0.65, seed=7))
    col = g.mixc(g.mul(rust, 0.7), col, (0.42, 0.26, 0.14, 1))
    h = g.add(0.5, g.sub(g.mul(rust, 0.3), g.mul(edges, 0.1)))
    return col, h


MATS = [("grass", grass), ("dirt", dirt), ("rock", rock), ("snow", snow), ("bark", bark), ("leaves", leaves), ("needles", needles),
        ("moss", moss), ("concrete", concrete), ("stone", stone), ("wood", wood), ("fabric", fabric), ("metal", metal)]
for name, fn in MATS:
    if only and name not in only: continue
    bake(name, fn)
