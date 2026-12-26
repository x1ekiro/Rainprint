"""Rainprint | 雨印 — deterministic, loopable particle prints."""
import argparse
import math
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from tempfile import NamedTemporaryFile

import numpy as np
from PIL import Image, ImageOps

EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tif", ".tiff"}
PALETTE = bytes(v for v in range(0, 256, 17) for _ in range(3))


@dataclass(frozen=True)
class Style:
    density: float = 1.0
    gamma: float = 1.35
    flicker: float = 0.55
    rain: float = 1.0
    angle: float = 26
    drift: float = 0.85
    seed: int = 7
    seconds: float = 3.0
    fps: int = 20


def read_tone(path, size, invert):
    with Image.open(path) as src:
        image = ImageOps.exif_transpose(src)
        image.thumbnail((size, size), Image.Resampling.LANCZOS)
        rgba = image.convert("RGBA")
    tone = np.asarray(rgba.convert("L"), dtype=np.float32) / 255
    if invert:
        tone = 1 - tone
    return tone * (np.asarray(rgba.getchannel("A"), dtype=np.float32) / 255)


@lru_cache(maxsize=1)
def stipple_map(seed):
    """Progressive dither order: prefer the least crowded spot on a torus."""
    n = 64
    d = np.minimum(np.arange(n), n - np.arange(n)) ** 2
    kernel = np.exp(-(d[:, None] + d) / 3.6)
    field = np.random.default_rng(seed).uniform(0, 0.006, (n, n))
    ranks = np.empty((n, n), np.float32)
    for i in range(n * n):
        y, x = divmod(int(field.argmin()), n)
        ranks[y, x] = (i + 0.5) / (n * n)
        field += np.roll(kernel, (y, x), axis=(0, 1))
        field[y, x] = np.inf
    return ranks


def paint(canvas, x, y, values):
    x, y = np.rint(x).astype(np.int32), np.rint(y).astype(np.int32)
    h, w = canvas.shape
    keep = (x >= 0) & (x < w) & (y >= 0) & (y < h)
    np.maximum.at(canvas, (y[keep], x[keep]), np.clip(values[keep], 0, 15).astype("u1"))


class Print:
    def __init__(self, tone, style):
        self.style = s = style
        self.shape = h, w = tone.shape
        self.scale = scale = max(w, h) / 480
        rng = np.random.default_rng(s.seed)
        threshold = np.tile(stipple_map(s.seed), ((h + 63) // 64, (w + 63) // 64))[:h, :w]
        # Break up periodic textures without losing the separation between dots.
        jitter = rng.random((h, w), dtype=np.float32)
        threshold = np.where(jitter < 0.14, jitter / 0.14, threshold)
        self.y, self.x = y, x = np.where(threshold < 0.34 * s.density * tone**s.gamma)
        self.light = 12 + 3 * tone[y, x]
        self.phase = rng.random(len(y))
        self.beats = rng.integers(1, max(3, round(5 * s.seconds)), len(y))
        # Keep the upper silhouette intact. Loosen more ink near the bottom.
        depth = np.clip((y / h - 0.31) / 0.52, 0, 1)
        self.wind = rng.random(len(y)) < (depth * 0.64 * min(1, s.drift))
        self.travel = scale * s.drift * rng.uniform(8, 98, self.wind.sum())
        self.lift = rng.normal(-0.1, 0.17, self.wind.sum())
        # A separate random stream keeps the rain independent of the image.
        drops = np.random.default_rng([s.seed, 1])
        count = round(250 * s.rain * w * h / max(h, w)**2)
        self.start = drops.random((count, 1))
        self.column = drops.random((count, 1)) * w
        self.cycles = np.maximum(1, np.rint(drops.uniform(0.28, 1.12, (count, 1))
                                            * s.seconds))
        self.slope = np.tan(np.deg2rad(s.angle)) * drops.uniform(0.92, 1.08, (count, 1))
        self.tail = np.arange(11) * max(1.3, 1.9 * scale)
        length = drops.integers(3, 12, (count, 1))
        self.ink = drops.uniform(6, 16, (count, 1)) * np.maximum(
            0, 1 - np.arange(11) / length) ** 0.55

    def frame(self, time):
        """Time is in cycles, sampled over [0, 1). All rates are integral."""
        t, s = time % 1, self.style
        h, w = self.shape
        canvas = np.zeros(self.shape, "u1")
        pulse = np.sin(math.tau * (self.phase + self.beats * t))
        light = self.light * (1 - s.flicker * (0.5 + 0.5 * pulse))
        moving = self.wind
        canvas[self.y, self.x] = light
        if moving.any():
            age = (self.phase[moving] + max(1, round(s.seconds / 1.65)) * t) % 1
            fade = np.sin(np.pi * age) ** 0.65
            dx = self.travel * age**1.45
            y = self.y[moving]
            wave = np.sin(y / (22 * self.scale) + math.tau * t + dx / (19 * self.scale))
            dy = dx * self.lift + self.scale * 8 * wave * age
            canvas[y, self.x[moving]] = light[moving] * (1 - fade)
            paint(canvas, self.x[moving] + dx, y + dy, light[moving] * fade * 1.33)
        if self.start.size:
            y = ((self.start + self.cycles * t) % 1) * (h + self.tail[-1]) - self.tail
            x = (self.column + self.slope * y) % w
            paint(canvas, x, y, self.ink)
        image = Image.fromarray(canvas)
        image.putpalette(PALETTE)
        return image


def save_loop(scene, dest):
    s = scene.style
    count = max(2, round(s.seconds * s.fps))
    # GIF delays use centiseconds. Round boundaries to avoid accumulated drift.
    ticks = [round(i * s.seconds * 100 / count) for i in range(count + 1)]
    delays = [10 * (b - a) for a, b in zip(ticks, ticks[1:])]
    frames = (scene.frame(i / count) for i in range(count))
    dest.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=dest.parent, suffix=".tmp", delete=False) as f:
        temp = Path(f.name)
    try:
        next(frames).save(temp, format="GIF", save_all=True, append_images=frames,
                          duration=delays, loop=0, disposal=1, optimize=False)
        temp.replace(dest)
    finally:
        temp.unlink(missing_ok=True)


def bounded(kind, lo, hi):
    def parse(text):
        v = kind(text)
        if not lo <= v <= hi:
            raise argparse.ArgumentTypeError(f"取值范围 {lo} … {hi}")
        return v
    return parse


def main(argv=None):
    p = argparse.ArgumentParser(prog="rainprint", description="雨印 | 静态图片批量转黑白点阵雨幕 GIF",
                                formatter_class=argparse.ArgumentDefaultsHelpFormatter)
    p.add_argument("source", type=Path, help="图片文件或目录")
    p.add_argument("-o", "--out", type=Path, default=Path("rainprint-out"), help="输出目录")
    p.add_argument("-r", "--recursive", action="store_true", help="包含子目录")
    p.add_argument("--overwrite", action="store_true", help="替换已有成品")
    p.add_argument("--invert", action="store_true", help="反转明暗，适合白底图")
    p.add_argument("--size", type=bounded(int, 32, 1280), default=512, help="最长边像素上限")
    for key, lo, hi, help_text in [
        ("density", 0, 2.5, "白点密度，0 只留雨"),
        ("gamma", 0.2, 4, "越大暗部留黑越多"),
        ("flicker", 0, 1, "闪动强度"),
        ("rain", 0, 4, "雨量"),
        ("angle", -65, 65, "雨线与竖直方向夹角，正值向右"),
        ("drift", 0, 3, "下半部风散强度"),
        ("seconds", 0.5, 10, "一轮秒数"),
        ("fps", 4, 30, "每秒帧数"),
        ("seed", 0, 2**32 - 1, "随机种子"),
    ]:
        value = getattr(Style, key)
        kind = int if key in ("fps", "seed") else float
        p.add_argument("--" + key, type=bounded(kind, lo, hi), default=value, help=help_text)
    args = p.parse_args(argv)
    s = Style(**{k: getattr(args, k) for k in Style.__annotations__})
    src = args.source
    if src.is_dir():
        it = src.rglob("*") if args.recursive else src.iterdir()
        files = sorted(f for f in it if f.is_file() and f.suffix.lower() in EXTENSIONS)
        root = src
    elif src.is_file() and src.suffix.lower() in EXTENSIONS:
        files, root = [src], src.parent
    else:
        p.error("路径不存在或格式不支持")
    if not files:
        p.error("目录中没有支持的图片")
    failed = skipped = 0
    for i, path in enumerate(files, 1):
        dest = args.out / path.relative_to(root).parent / (path.name + ".gif")
        print(f"[{i}/{len(files)}] {path}", flush=True)
        if dest.is_file() and not args.overwrite:
            print(f"  跳过已有文件 {dest}")
            skipped += 1
            continue
        try:
            tone = read_tone(path, args.size, args.invert)
            save_loop(Print(tone, s), dest)
            print(f"  → {dest}")
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as error:
            print(f"  失败 {path}: {error}", file=sys.stderr)
            failed += 1
    print(f"完成 {len(files)-failed-skipped} 张，跳过 {skipped} 张，失败 {failed} 张")
    return int(failed > 0)


if __name__ == "__main__":
    sys.exit(main())
