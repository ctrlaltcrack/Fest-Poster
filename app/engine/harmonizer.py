from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageEnhance


@dataclass(frozen=True)
class RgbAdjustment:
    red_scale: float
    green_scale: float
    blue_scale: float


def calculate_adjustment(dominant_rgb: tuple[int, int, int]) -> RgbAdjustment:
    """
    Calculates subtle 15% RGB color temperature multipliers to harmonize
    a subject's portrait lighting with the chosen festival template mood.
    Mirrors FestivePoster's Android ColorHarmonizer algorithm.
    """
    r = dominant_rgb[0] / 255.0
    g = dominant_rgb[1] / 255.0
    b = dominant_rgb[2] / 255.0

    target_r = min(1.15, max(0.85, 1.0 + (r - 0.5) * 0.15))
    target_g = min(1.15, max(0.85, 1.0 + (g - 0.5) * 0.15))
    target_b = min(1.15, max(0.85, 1.0 + (b - 0.5) * 0.15))
    return RgbAdjustment(target_r, target_g, target_b)


def harmonize_portrait(
    portrait: Image.Image,
    dominant_rgb: tuple[int, int, int],
    warmth_boost: float = 1.0,
) -> Image.Image:
    """
    Harmonizes an RGBA portrait image to blend naturally with the festive palette
    while preserving its alpha transparency channel.
    """
    rgba = portrait.convert("RGBA")
    r_ch, g_ch, b_ch, a_ch = rgba.split()
    rgb_only = Image.merge("RGB", (r_ch, g_ch, b_ch))

    # Subtle clarity & vibrancy boost
    rgb_only = ImageEnhance.Color(rgb_only).enhance(1.10)
    rgb_only = ImageEnhance.Contrast(rgb_only).enhance(1.06)
    rgb_only = ImageEnhance.Sharpness(rgb_only).enhance(1.10)

    adj = calculate_adjustment(dominant_rgb)
    arr = np.asarray(rgb_only, dtype=np.float32)
    arr[:, :, 0] *= adj.red_scale * (1.0 + 0.03 * warmth_boost)
    arr[:, :, 1] *= adj.green_scale
    arr[:, :, 2] *= adj.blue_scale * (1.0 - 0.03 * warmth_boost)

    out_rgb = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    r2, g2, b2 = out_rgb.split()
    return Image.merge("RGBA", (r2, g2, b2, a_ch))
