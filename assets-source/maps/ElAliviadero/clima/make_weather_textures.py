# El Aliviadero · storm textures (rain, splashes, ripples, rain sheets, mist, lightning glow).
#   "C:/Program Files/Blender Foundation/Blender 5.2/5.2/python/bin/python.exe" make_weather_textures.py
# Blender's Python has numpy; the PNGs are written with zlib (no PIL needed). White RGB + straight alpha,
# so the particles / beams take their colour from the emitter. Output: ../hq/roblox/clima/AL_*.png
import os
import struct
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "hq", "roblox", "clima")
RNG = np.random.default_rng(2059)


def save(name, alpha, rgb=None):
    """alpha: HxW float 0..1; rgb: HxWx3 float 0..1 (default white)."""
    h, w = alpha.shape
    if rgb is None:
        rgb = np.ones((h, w, 3))
    px = np.dstack([rgb, alpha[..., None]])
    px = (np.clip(px, 0, 1) * 255 + 0.5).astype(np.uint8)
    raw = b"".join(b"\x00" + px[y].tobytes() for y in range(h))

    def chunk(tag, data):
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name), "wb") as f:
        f.write(png)
    print(name, w, "x", h, round(len(png) / 1024, 1), "KB", "alpha max %.2f mean %.3f" % (alpha.max(), alpha.mean()))


def smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def grid(n):
    y, x = np.mgrid[0:n, 0:n].astype(float)
    return (x + 0.5) / n, (y + 0.5) / n  # 0..1, y down


def value_noise(n, cells, seed):
    """Smooth tileable value noise, n x n, `cells` lattice cells."""
    rng = np.random.default_rng(seed)
    lattice = rng.random((cells, cells))
    u, v = grid(n)
    gx, gy = u * cells, v * cells
    x0, y0 = np.floor(gx).astype(int) % cells, np.floor(gy).astype(int) % cells
    x1, y1 = (x0 + 1) % cells, (y0 + 1) % cells
    fx, fy = gx - np.floor(gx), gy - np.floor(gy)
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    top = lattice[y0, x0] * (1 - fx) + lattice[y0, x1] * fx
    bottom = lattice[y1, x0] * (1 - fx) + lattice[y1, x1] * fx
    return top * (1 - fy) + bottom * fy


def fbm(n, base, octaves, seed):
    total, amp, norm = np.zeros((n, n)), 1.0, 0.0
    for o in range(octaves):
        total += amp * value_noise(n, base * 2 ** o, seed + o)
        norm += amp
        amp *= 0.5
    return total / norm


# 1. Rain streak: a thin drop trail, brightest near its head (bottom), soft ends.
def rain_streak():
    n = 256
    u, v = grid(n)
    width = 0.010 + 0.006 * v  # widens slightly toward the head
    core = np.exp(-((u - 0.5) ** 2) / (2 * width ** 2))
    along = smoothstep(0.0, 0.55, v) * (1 - smoothstep(0.93, 1.0, v))
    head = 0.55 + 0.45 * smoothstep(0.5, 0.92, v)
    save("AL_LluviaGota.png", np.clip(core * along * head, 0, 1))


# 2. Rain sheet: a curtain of faint streaks for the distance (beyond the particle grid).
def rain_sheet():
    n = 512
    u, v = grid(n)
    alpha = np.zeros((n, n))
    for _ in range(420):
        x = RNG.random()
        top, length = RNG.random() * 1.2 - 0.2, 0.15 + RNG.random() * 0.5
        w = 0.0012 + RNG.random() * 0.0022
        a = 0.25 + RNG.random() * 0.75
        seg = smoothstep(top, top + 0.08, v) * (1 - smoothstep(top + length - 0.08, top + length, v))
        alpha += a * seg * np.exp(-((u - x) ** 2) / (2 * w ** 2))
    alpha = np.clip(alpha, 0, 1)
    veil = fbm(n, 3, 4, 7) * 0.6 + 0.4  # gusts: uneven density
    edge = smoothstep(0.0, 0.22, u) * smoothstep(0.0, 0.22, 1 - u) * smoothstep(0.0, 0.18, v) * smoothstep(0.0, 0.18, 1 - v)
    save("AL_LluviaCortina.png", np.clip(alpha * veil * edge * 0.85 + 0.06 * veil * edge, 0, 1))


# 3. Splash: 4 x 4 flipbook (side view): a translucent crown of water rises from the impact, its rim breaks
#    into jets with beads on top, droplets fly out on parabolas, then it all collapses into a spreading ring.
def splash():
    f, n = 4, 256
    sheet = np.zeros((n * f, n * f))
    u, v = grid(n)
    x, y = (u - 0.5) * 2.1, (v - 0.8) * 2.1  # base line low in the frame, y < 0 is up
    rng = np.random.default_rng(11)
    jets = 8
    phase = np.sort(rng.uniform(-1, 1, jets))
    heights = rng.uniform(0.75, 1.0, jets)
    drops = [(rng.uniform(-1, 1), rng.uniform(0.6, 1.1), rng.uniform(0.02, 0.035)) for _ in range(7)]
    for k in range(f * f):
        t = k / (f * f - 1)
        fade = (1 - t) ** 1.1
        rise = np.sin(np.pi * min(1.0, t * 1.35))
        r = 0.22 + 0.6 * t ** 0.7
        a = np.zeros((n, n))
        # base ring seen at a low angle
        ell = np.sqrt((x / r) ** 2 + (y / (r * 0.24)) ** 2)
        a += np.exp(-((ell - 1) ** 2) / (2 * 0.09 ** 2)) * 0.7 * fade
        # crown wall: translucent, thinner toward its rim
        h = 0.7 * rise
        if h > 0.02:
            prof = h * (0.75 + 0.25 * np.cos(np.clip(x / r, -1, 1) * np.pi * 3 + 1.3)) * np.sqrt(np.clip(1 - (x / r) ** 2, 0, 1))
            wall = (y <= 0) & (y >= -prof)
            frac = np.clip(-y / np.maximum(prof, 1e-3), 0, 1)
            a += np.where(wall, 0.22 + 0.35 * frac ** 3, 0) * fade
            # rim line
            a += np.exp(-((y + prof) ** 2) / (2 * 0.02 ** 2)) * (np.abs(x) < r) * 0.55 * fade
        # jets breaking off the rim, each topped by a bead
        for s, hh in zip(phase, heights):
            bx = s * r * 0.95
            top = 1.05 * rise * hh * (1 - 0.3 * abs(s))
            if top < 0.04:
                continue
            lean = s * 0.3 * t
            frac = np.clip(-y / top, 0, 1)
            cx = bx + lean * frac
            jet = (y <= 0) & (y >= -top)
            a += np.where(jet, np.exp(-((x - cx) ** 2) / (2 * (0.03 - 0.012 * frac) ** 2)), 0) * 0.75 * fade
            a += np.exp(-(((x - (bx + lean)) ** 2) + (y + top + 0.03) ** 2) / (2 * 0.04 ** 2)) * fade
        for dx, speed, size in drops:
            px = dx * (0.25 + 1.0 * t)
            py = -speed * 1.9 * t + 2.2 * t * t
            if py < 0.05:
                a += np.exp(-(((x - px) ** 2) + (y - py) ** 2) / (2 * size ** 2)) * fade
        a *= (1 - smoothstep(0.9, 1.04, np.abs(x))) * smoothstep(-1.68, -1.45, y)
        row, col = divmod(k, f)
        sheet[row * n:(row + 1) * n, col * n:(col + 1) * n] = np.clip(a, 0, 1)
    save("AL_Salpicadura.png", sheet)


# 4. Ripple: rings on wet ground (top view); the particle grows and fades.
def ripple():
    n = 256
    u, v = grid(n)
    d = np.hypot(u - 0.5, v - 0.5) * 2
    rings = np.exp(-((d - 0.82) ** 2) / (2 * 0.035 ** 2)) + 0.45 * np.exp(-((d - 0.55) ** 2) / (2 * 0.03 ** 2))
    rings *= 1 - smoothstep(0.9, 1.0, d)
    save("AL_Onda.png", np.clip(rings, 0, 1))


# 5. Mist: a soft cloud for ground fog and drifting rain haze.
def mist():
    n = 512
    u, v = grid(n)
    d = np.hypot(u - 0.5, v - 0.5) * 2
    cloud = fbm(n, 4, 5, 31)
    cloud = smoothstep(0.32, 0.78, cloud)
    falloff = 1 - smoothstep(0.35, 1.0, d)
    save("AL_Niebla.png", np.clip(cloud * falloff * 0.95, 0, 1))


# 6. Lightning glow for beams. A Beam lays the image's X across its width and Y along its length, so the
#    profile runs across X (hot core + soft halo) and stays constant down Y.
def bolt_glow():
    w, h = 128, 64
    u = (np.arange(w) + 0.5) / w
    d = np.abs(u - 0.5) * 2
    profile = np.exp(-(d ** 2) / (2 * 0.06 ** 2)) + 0.55 * np.exp(-(d ** 2) / (2 * 0.22 ** 2))
    profile = np.clip(profile, 0, 1) * (1 - smoothstep(0.85, 1.0, d))
    save("AL_RayoBrillo.png", np.tile(profile[None, :], (h, 1)))


rain_streak()
rain_sheet()
splash()
ripple()
mist()
bolt_glow()
