from __future__ import annotations

import gc
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

MAX_PORTRAIT_DIM = (1024, 1024)


@dataclass
class CutoutResult:
    cutout_rgba: Image.Image
    mask: Image.Image
    cropped_portrait: Image.Image


def normalize_and_downscale(source: Image.Image, max_size: tuple[int, int] = MAX_PORTRAIT_DIM) -> Image.Image:
    """Applies EXIF orientation and downscales to max_size before RGBA conversion to cap RAM usage."""
    img = ImageOps.exif_transpose(source)
    if img is source:
        img = source.copy()
    img.thumbnail(max_size, Image.Resampling.LANCZOS)
    return img


class PortraitCutoutProcessor:
    """
    Lightweight Pillow-only portrait cutout helper designed for low-memory environments (<512 MB RAM).
    - Transparent PNGs keep their full-torso alpha channel and are tightly trimmed around the subject.
    - Opaque photos receive a waist-up studio portrait feather mask (full shoulders/torso preserved,
      never a tiny circular sticker) with smooth edge blending and a soft bottom-hem fade.
    """

    def __init__(self) -> None:
        self._ready: bool = True

    def is_ready(self) -> bool:
        return self._ready

    def initialize(self) -> None:
        self._ready = True

    def extract_subject(self, source: Image.Image, feather_radius: int = 12) -> CutoutResult:
        prepared = normalize_and_downscale(source, MAX_PORTRAIT_DIM)
        rgba = prepared.convert("RGBA")
        if prepared is not rgba:
            prepared.close()

        width, height = rgba.size
        alpha_band = rgba.getchannel("A")
        alpha_arr = np.asarray(alpha_band, dtype=np.uint8)

        # Preserve full-torso transparency if uploaded PNG already has an alpha channel
        has_existing_alpha = bool(np.any(alpha_arr < 245))
        if has_existing_alpha:
            mask_img = alpha_band.copy()
            cutout_rgba = rgba
        else:
            mask_img = self._waist_up_studio_mask(width, height, feather_radius=feather_radius)
            cutout_rgba = rgba.copy()
            cutout_rgba.putalpha(mask_img)
            rgba.close()
            alpha_arr = np.asarray(mask_img, dtype=np.uint8)

        alpha_band.close()
        cropped = self._crop_to_foreground(cutout_rgba, alpha_arr)
        gc.collect()

        return CutoutResult(
            cutout_rgba=cutout_rgba,
            mask=mask_img,
            cropped_portrait=cropped,
        )

    @staticmethod
    def _waist_up_studio_mask(width: int, height: int, feather_radius: int = 12) -> Image.Image:
        """
        Creates a waist-up studio portrait mask (arched head/shoulders + full lower torso)
        with feathered sides and a gentle bottom fade so portraits blend organically into scenes.
        """
        mask = Image.new("L", (width, height), 0)
        draw = ImageDraw.Draw(mask)
        mx = max(6, int(width * 0.05))
        my_top = max(6, int(height * 0.03))
        arch_radius = max(24, int(min(width, height) * 0.24))

        # Full-torso rounded portrait silhouette (open to bottom hem)
        draw.rounded_rectangle(
            (mx, my_top, width - mx, height + arch_radius),
            radius=arch_radius,
            fill=255,
        )
        if feather_radius > 0:
            blurred = mask.filter(ImageFilter.GaussianBlur(radius=feather_radius))
            mask.close()
            mask = blurred

        # Smooth bottom-hem dissolve (bottom 10%) so waist-up portrait blends naturally
        arr = np.array(mask, dtype=np.float32)
        fade_h = max(12, int(height * 0.10))
        ramp = np.linspace(1.0, 0.0, fade_h, dtype=np.float32)[:, None]
        arr[height - fade_h :, :] *= ramp
        mask.close()
        return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="L")

    @staticmethod
    def _crop_to_foreground(cutout_rgba: Image.Image, alpha_u8: np.ndarray) -> Image.Image:
        ys, xs = np.where(alpha_u8 > 20)
        if ys.size == 0 or xs.size == 0:
            return cutout_rgba.copy()
        h, w = alpha_u8.shape
        pad_x = int((xs.max() - xs.min()) * 0.03)
        pad_y = int((ys.max() - ys.min()) * 0.03)
        x1 = max(0, int(xs.min()) - pad_x)
        y1 = max(0, int(ys.min()) - pad_y)
        x2 = min(w, int(xs.max()) + pad_x)
        y2 = min(h, int(ys.max()) + pad_y)
        return cutout_rgba.crop((x1, y1, x2, y2))


cutout_processor = PortraitCutoutProcessor()
