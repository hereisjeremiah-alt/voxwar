# Cut the recorded gameplay (cine_*.avi + cine_*.log) to the beat of battle_1.mp3 (108.366 s .. +10 bars @ 103.4 bpm)
# and render the 45 fps loading-screen video: beat punches, flash cuts, shake on big blasts, grade, title end card.
import cv2, numpy as np, json, subprocess, sys, os
from PIL import Image, ImageDraw, ImageFont

FPS = 45
W, H = 1920, 1080
K = W / 960.0
BPM = 103.4
BEAT = 60.0 / BPM
NBARS = 10
TOTAL = int(round(NBARS * 4 * BEAT * FPS))          # 1044 frames
OUT = sys.argv[1] if len(sys.argv) > 1 else "/tmp/loading.ogv"
FONT = "/home/claude/game/fonts/ChakraPetch-Bold.ttf"

# ---------------------------------------------------------------- footage + logs
shots = []   # (run, letter, f0, f1)
events = {}  # run -> list of (frame, kind)
caps = {}
for run in range(3):
    path = f"/tmp/cine_{run}.avi"
    if not os.path.exists(path):
        continue
    cap = cv2.VideoCapture(path)
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    caps[run] = (cap, n)
    starts = []
    ev = []
    log = f"/tmp/cine_{run}.log"
    if os.path.exists(log):
        for line in open(log):
            p = line.split()
            if len(p) >= 3 and p[1] == "SHOT":
                starts.append((int(p[0]), p[2]))
            elif len(p) >= 2:
                ev.append((int(p[0]), p[1]))
    events[run] = ev
    for i, (f0, letter) in enumerate(starts):
        f1 = starts[i + 1][0] if i + 1 < len(starts) else n
        shots.append((run, letter, f0, min(f1, n)))
print("shots:", [(s[0], s[1], s[3] - s[2]) for s in shots])


def read_range(run, f0, count):
    cap, n = caps[run]
    cap.set(cv2.CAP_PROP_POS_FRAMES, f0)
    out = []
    for _ in range(count):
        ok, fr = cap.read()
        if not ok:
            fr = out[-1] if out else np.zeros((H, W, 3), np.uint8)
        if fr.shape[1] != W:
            fr = cv2.resize(fr, (W, H), interpolation=cv2.INTER_AREA)
        out.append(fr)
    return out


# ---------------------------------------------------------------- the cut list: (shot letter preference, length in beats)
PLAN = [((0, "H"), 4), ((0, "D"), 4), ((1, "C"), 4), ((0, "F"), 4), ((0, "A"), 4), ((2, "G"), 4), ((1, "E"), 4),
        ((1, "B"), 2), ((2, "F"), 2), ((2, "A"), 4), ((0, "D"), 4)]


def take(key):
    run, letter = key
    for s in shots:
        if s[0] == run and s[1] == letter:
            return s
    return shots[0]


segs = []   # (run, f0, nframes, startframe_in_video, beats)
t_beats = 0
for key, beats in PLAN:
    vf0 = int(round(t_beats * BEAT * FPS))
    vf1 = int(round((t_beats + beats) * BEAT * FPS))
    if vf0 >= TOTAL:
        break
    vf1 = min(vf1, TOTAL)
    L = vf1 - vf0
    run, let, s0, s1 = take(key)
    s0p = s0 + 4                              # skip the first frames of a shot (camera settling)
    best, bs = s0p, -1e9
    for st in range(s0p, max(s0p + 1, s1 - L)):
        sc = 0
        for f, kind in events.get(run, []):
            rel = f - st
            w = 3.0 if kind == "BIGBOOM" else (2.0 if kind in ("gunfire", "tankfire") else 1.0)
            if 0 <= rel < L:
                sc += w * 0.2
            if 0 <= rel <= 4:
                sc += w * 2.0                 # the blast lands right on the cut
            for b in range(1, beats):         # and on the beats inside the segment
                if abs(rel - b * BEAT * FPS) <= 2:
                    sc += w * 0.8
        if sc > bs:
            bs, best = sc, st
    segs.append((run, best, L, vf0, beats, let))
    t_beats += beats
print("segments:", [(s[5], s[0], s[1], s[2]) for s in segs])

# ---------------------------------------------------------------- effects
lut = np.zeros((256, 1, 3), np.uint8)
x = np.arange(256) / 255.0
curve = np.clip(0.5 + (x - 0.5) * 1.18, 0, 1)                 # contrast
lut[:, 0, 0] = np.clip(curve * 1.06 + 0.015, 0, 1) * 255      # B: teal shadows
lut[:, 0, 1] = np.clip(curve * 1.0, 0, 1) * 255
lut[:, 0, 2] = np.clip(curve ** 0.96 * 1.04, 0, 1) * 255      # R: warm highlights
yy, xx = np.mgrid[0:H, 0:W]
vign = (1.0 - 0.35 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)).clip(0.45, 1.0).astype(np.float32)
vign3 = cv2.merge([vign, vign, vign])

# title card
title = Image.new("RGBA", (W, H), (0, 0, 0, 0))
d = ImageDraw.Draw(title)
f1 = ImageFont.truetype(FONT, int(118 * K))
f2 = ImageFont.truetype(FONT, int(22 * K))
tw = d.textlength("VOXWAR", font=f1)
d.text(((W - tw) / 2 + 4 * K, (172 + 4) * K), "VOXWAR", font=f1, fill=(0, 0, 0, 200))
d.text(((W - tw) / 2, 172 * K), "VOXWAR", font=f1, fill=(255, 255, 255, 255))
sub = "RED  VS  BLUE  BATTLE  SANDBOX"
sw = d.textlength(sub, font=f2)
d.text(((W - sw) / 2, 318 * K), sub, font=f2, fill=(220, 228, 240, 230))
d.rectangle([(W - tw) / 2, 302 * K, (W - tw) / 2 + tw * 0.5, 306 * K], fill=(255, 64, 48, 255))
d.rectangle([(W - tw) / 2 + tw * 0.5, 302 * K, (W + tw) / 2, 306 * K], fill=(64, 128, 255, 255))
title = np.array(title)
t_rgb = cv2.cvtColor(title[:, :, :3], cv2.COLOR_RGB2BGR).astype(np.float32)
t_a = (title[:, :, 3:4].astype(np.float32) / 255.0)

beat_frames = [int(round(b * BEAT * FPS)) for b in range(NBARS * 4 + 1)]
cut_frames = [s[3] for s in segs]
big = []      # video frames with big blasts in view
for run, f0, L, vf0, beats, let in segs:
    for f, kind in events.get(run, []):
        if kind == "BIGBOOM" and f0 <= f < f0 + L:
            big.append(vf0 + f - f0)

ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
                       "-c:v", "libtheora", "-b:v", "20000k", "-g", "90", OUT], stdin=subprocess.PIPE)
prev = None
rng = np.random.default_rng(7)
for run, f0, L, vf0, beats, let in segs:
    frames = read_range(run, f0, L)
    for i, fr in enumerate(frames):
        vf = vf0 + i
        img = cv2.LUT(fr, lut)
        # beat punch: a quick zoom on every beat, harder on the bar's first beat
        lb = max(b for b in beat_frames if b <= vf)
        bi = beat_frames.index(lb)
        tb = (vf - lb) / FPS
        amp = (0.055 if bi % 4 == 0 else 0.025) * np.exp(-tb / 0.11)
        # slow push-in across each segment
        amp += 0.04 * (i / max(L, 1))
        # shake after big blasts
        sx = sy = 0.0
        for bf in big:
            if 0 <= vf - bf < 18:
                k = np.exp(-(vf - bf) / 6.0)
                sx += rng.uniform(-1, 1) * 9 * K * k; sy += rng.uniform(-1, 1) * 7 * K * k
                amp += 0.03 * k
        s = 1.0 + amp
        M = np.array([[s, 0, (1 - s) * W / 2 + sx], [0, s, (1 - s) * H / 2 + sy]], np.float32)
        img = cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        # chromatic split on downbeats
        if bi % 4 == 0 and tb < 0.12:
            o = int(round(6 * K * (1 - tb / 0.12)))
            if o > 0:
                b_, g_, r_ = cv2.split(img)
                r_ = np.roll(r_, o, axis=1); b_ = np.roll(b_, -o, axis=1)
                img = cv2.merge([b_, g_, r_])
        imgf = img.astype(np.float32) * vign3
        # flash on every cut (white), fading over ~5 frames
        dc = vf - vf0
        if dc < 6 and vf0 > 0:
            a = 0.65 * (1 - dc / 6.0)
            imgf = imgf * (1 - a) + 255 * a
        # fade in from black at the very start, and the title card on the last bar
        if vf < 8:
            imgf *= vf / 8.0
        last_bar = beat_frames[(NBARS - 1) * 4]
        if vf >= last_bar:
            k = min(1.0, (vf - last_bar) / 10.0)
            blur = cv2.GaussianBlur(imgf, (0, 0), 6 * K)
            imgf = imgf * (1 - k * 0.8) + blur * (k * 0.8) * 0.55
            ta = t_a * k
            jitter = 0
            if (vf - last_bar) < 14 or (vf - last_bar) % 26 < 2:
                jitter = int(rng.integers(-6, 7) * K)
            tr = np.roll(t_rgb, jitter, axis=1); tav = np.roll(ta, jitter, axis=1)
            imgf = imgf * (1 - tav) + tr * tav
            if TOTAL - vf < 9:
                imgf *= (TOTAL - vf) / 9.0
        # letterbox
        imgf[:int(34 * K)] = 0; imgf[-int(34 * K):] = 0
        out = np.clip(imgf, 0, 255).astype(np.uint8)
        ff.stdin.write(out.tobytes())
        prev = out
        if vf + 1 >= TOTAL:
            break
ff.stdin.close(); ff.wait()
print("wrote", OUT, os.path.getsize(OUT) // 1024, "KB")
