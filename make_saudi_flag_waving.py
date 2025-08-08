import math
import os
from typing import Tuple

import numpy as np
from PIL import Image, ImageOps
import imageio

OUTPUT = "/workspace/saudi_flag_waving.gif"
INPUT = "/workspace/saudi_flag.png"

# Official digital green (RGB) from guideline: 0,84,48 (HEX 005430)
OFFICIAL_GREEN = (0, 84, 48)

# Pixel art parameters
FRAME_COUNT = 36
FPS = 18
WIDTH = 320  # working canvas width
ASPECT = 2/3  # height = 2/3 of width
HEIGHT = int(WIDTH * ASPECT)
WAVE_AMPL_PX = 6       # horizontal wave amplitude in pixels
WAVE_LENGTH = 120      # wavelength in pixels
WAVE_PHASE_SPEED = 2*math.pi / FRAME_COUNT

PIXELATE_BLOCK = 3     # pixel size for pixel-art effect


def load_flag() -> Image.Image:
    img = Image.open(INPUT).convert("RGBA")
    # Ensure correct orientation: sword handle on the right when viewed.
    # Wikimedia PNG is obverse with handle on the right; leave as is.
    return img


def recolor_green(image: Image.Image) -> Image.Image:
    # Normalize green to official RGB to avoid hue drift after resampling
    arr = np.array(image)
    rgb = arr[..., :3]
    alpha = arr[..., 3:4]
    # For non-white pixels, push hue roughly to official green while preserving brightness
    # Compute mask for greenish areas (G dominant and not white text/sword)
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    white_mask = (r > 240) & (g > 240) & (b > 240)
    greenish = (g >= r) & (g >= b) & (~white_mask)
    out = rgb.copy()
    out[greenish] = OFFICIAL_GREEN
    result = np.concatenate([out, alpha], axis=-1)
    return Image.fromarray(result, mode="RGBA")


def fit_canvas(image: Image.Image, size: Tuple[int, int]) -> Image.Image:
    # Letterbox to exact 2:3 aspect without distorting emblem geometry
    W, H = size
    img = image.copy()
    img_ratio = img.width / img.height
    target_ratio = W / H
    if img_ratio > target_ratio:
        # too wide; fit width
        new_w = W
        new_h = round(W / img_ratio)
    else:
        new_h = H
        new_w = round(H * img_ratio)
    img = img.resize((new_w, new_h), Image.LANCZOS)
    canvas = Image.new("RGBA", (W, H), (*OFFICIAL_GREEN, 255))
    x = (W - new_w) // 2
    y = (H - new_h) // 2
    canvas.paste(img, (x, y), img)
    return canvas


def apply_wave(image: Image.Image, t_phase: float) -> Image.Image:
    # Horizontal sine displacement per scanline; vertical slight bulge
    src = np.array(image)
    H, W = src.shape[0], src.shape[1]
    dst = np.zeros_like(src)

    y_coords = np.arange(H)
    # phase varies with time and vertical position to simulate progressive wave
    x_shift = (WAVE_AMPL_PX * np.sin(2*math.pi * (y_coords / WAVE_LENGTH) + t_phase)).astype(np.int32)

    for y in range(H):
        shift = int(x_shift[y])
        if shift == 0:
            dst[y, :, :] = src[y, :, :]
        elif shift > 0:
            dst[y, shift:, :] = src[y, :-shift, :]
            dst[y, :shift, :] = (*OFFICIAL_GREEN, 255)
        else:
            s = -shift
            dst[y, :-s, :] = src[y, s:, :]
            dst[y, -s:, :] = (*OFFICIAL_GREEN, 255)

    # Optional slight vertical modulation to emulate cloth: compress/expand rows
    # Keep pixelated look by skipping interpolation: nearest-neighbor on reindex
    # Create mapping of destination y to source y
    v_amp = 2
    ys = np.arange(H)
    y_map = (ys + v_amp * np.sin(2*math.pi * (ys / (WAVE_LENGTH*1.5)) + t_phase/2)).round().astype(int)
    y_map = np.clip(y_map, 0, H-1)
    dst = dst[y_map, :, :]
    return Image.fromarray(dst, mode="RGBA")


def pixelate(image: Image.Image, block: int) -> Image.Image:
    if block <= 1:
        return image
    small = image.resize((image.width // block, image.height // block), Image.NEAREST)
    return small.resize((image.width, image.height), Image.NEAREST)


def add_flagpole_margin(image: Image.Image, pole_px: int = 6) -> Image.Image:
    # Add a darker band at the hoist to suggest a pole while keeping respectful usage
    pole_color = (max(OFFICIAL_GREEN[0]-10, 0), max(OFFICIAL_GREEN[1]-20, 0), max(OFFICIAL_GREEN[2]-10, 0), 255)
    arr = np.array(image)
    arr[:, :pole_px, :] = pole_color
    return Image.fromarray(arr, mode="RGBA")


def main():
    base = recolor_green(load_flag())
    base = fit_canvas(base, (WIDTH, HEIGHT))
    base = add_flagpole_margin(base)

    frames = []
    for i in range(FRAME_COUNT):
        phase = i * WAVE_PHASE_SPEED
        waved = apply_wave(base, phase)
        pix = pixelate(waved, PIXELATE_BLOCK)
        frames.append(pix.convert("P", palette=Image.ADAPTIVE))

    # Save animated GIF with loop
    imageio.mimsave(OUTPUT, frames, duration=1.0 / FPS, loop=0)
    print(f"Saved {OUTPUT}")

if __name__ == "__main__":
    main()
