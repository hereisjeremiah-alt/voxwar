# Packs the Blender bakes into the game's texture format: RGB = colour as a ratio around 0.5 (shader multiplies by 2),
# A = height (0..1, stretched). Also writes a preview sheet (/tmp/wtex_sheet.png) of the real colours.
import numpy as np, cv2, os, sys
TMP = "/tmp/wtex"; OUT = "/tmp/wtex_out"; os.makedirs(OUT, exist_ok=True)
ATLAS = "/home/claude/game/textures/world_materials.png"
names = ["grass", "dirt", "rock", "snow", "bark", "leaves", "needles", "moss", "concrete", "stone", "wood", "fabric", "metal"]
tiles = []; layers = []
for n in names:
    a = np.load(os.path.join(TMP, n + ".npy"))
    col, h = np.clip(a[..., :3], 0, 1), a[..., 3]
    mean = col.reshape(-1, 3).mean(0)
    ratio = np.clip(0.5 * col / np.maximum(mean, 1e-3), 0, 1)
    lo, hi = np.percentile(h, 0.5), np.percentile(h, 99.5)
    hn = np.clip((h - lo) / max(hi - lo, 1e-4), 0, 1)
    # height folded into the colour detail's brightness (the shader bumps from luminance), so the texture is RGB only
    lum = ratio.mean(2, keepdims=True)
    ratio = np.clip(ratio + (hn[..., None] - 0.5) * 0.18 - (lum - 0.5) * 0.0, 0, 1)
    rgba = ratio
    img8 = (rgba[..., [2, 1, 0]] * 255 + 0.5).astype(np.uint8); layers.append(img8)
    cv2.imwrite(os.path.join(OUT, n + ".png"), img8)
    t = cv2.resize((col[..., ::-1] * 255).astype(np.uint8), (256, 256), interpolation=cv2.INTER_AREA)
    t = np.hstack([t, t]); t = np.vstack([t, t])                        # 2x2 to show the tiling
    cv2.putText(t, n, (6, 20), 0, 0.6, (0, 0, 255), 2); tiles.append(t)
rows = [np.hstack(tiles[i:i + 5] + [np.zeros_like(tiles[0])] * (5 - len(tiles[i:i + 5]))) for i in range(0, len(tiles), 5)]
cv2.imwrite("/tmp/wtex_sheet.png", np.vstack(rows))
# 4 x 4 grid of layers (Godot imports it as a 16-layer texture array; the last 3 are spare, neutral grey)
R = layers[0].shape[0]
neutral = np.full_like(layers[0], 128)
grid = layers + [neutral] * (16 - len(layers))
atlas = np.vstack([np.hstack(grid[r * 4:(r + 1) * 4]) for r in range(4)])
cv2.imwrite(ATLAS, atlas, [cv2.IMWRITE_PNG_COMPRESSION, 1])
print("packed", len(names), "atlas", atlas.shape)
