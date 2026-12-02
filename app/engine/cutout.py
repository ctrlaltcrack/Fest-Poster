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
    - Transparent PNGs keep their existing alpha channel and are tightly trimmed around the subject.
    - Opaque photos receive a soft-feathered oval portrait mask without loading any heavy ML weights.
    """

    def __init__(self) -> None:
        self._ready: bool = True

    def is_ready(self) -> bool:
        return self._ready

    def initialize(self) -> None:
        self._ready = True

    def extract_subject(self, source: Image.Image, feather_radius: int = 8) -> CutoutResult:
        prepared = normalize_and_downscale(source, MAX_PORTRAIT_DIM)
        rgba = prepared.convert("RGBA")
        if prepared is not rgba:
            prepared.close()

        width, height = rgba.size
        alpha_band = rgba.getchannel("A")
        alpha_arr = np.asarray(alpha_band, dtype=np.uint8)

        # Check whether the uploaded image already carries real transparency (e.g. client-cut PNG)
        has_existing_alpha = bool(np.any(alpha_arr < 245))
        if has_existing_alpha:
            mask_img = alpha_band.copy()
            cutout_rgba = rgba
        else:
            mask_img = self._soft_portrait_mask(width, height, feather_radius=feather_radius)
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
    def _soft_portrait_mask(width: int, height: int, feather_radius: int = 8) -> Image.Image:
        mask = Image.new("L", (width, height), 0)
        draw = ImageDraw.Draw(mask)
        pad_x = max(4, int(width * 0.06))
        pad_y = max(4, int(height * 0.04))
        draw.ellipse((pad_x, pad_y, width - pad_x, height - pad_y), fill=255)
        if feather_radius > 0:
            blurred = mask.filter(ImageFilter.GaussianBlur(radius=feather_radius))
            mask.close()
            return blurred
        return mask

    @staticmethod
    def _crop_to_foreground(cutout_rgba: Image.Image, alpha_u8: np.ndarray) -> Image.Image:
        ys, xs = np.where(alpha_u8 > 20)
        if ys.size == 0 or xs.size == 0:
            return cutout_rgba.copy()
        h, w = alpha_u8.shape
        pad_x = int((xs.max() - xs.min()) * 0.04)
        pad_y = int((ys.max() - ys.min()) * 0.04)
        x1 = max(0, int(xs.min()) - pad_x)
        y1 = max(0, int(ys.min()) - pad_y)
        x2 = min(w, int(xs.max()) + pad_x)
        y2 = min(h, int(ys.max()) + pad_y)
        return cutout_rgba.crop((x1, y1, x2, y2))


cutout_processor = PortraitCutoutProcessor()
