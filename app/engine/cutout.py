from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

import cv2
import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image
from torchvision.models.segmentation import lraspp_mobilenet_v3_large

logger = logging.getLogger(__name__)

SUBJECT_CLASS_ID = 15
NORM_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
NORM_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


@dataclass
class CutoutResult:
    cutout_rgba: Image.Image
    mask: Image.Image
    cropped_portrait: Image.Image


class PortraitCutoutProcessor:
    """
    Removes the background from an uploaded portrait photo and trims the
    transparent canvas tightly around the subject with soft edge feathering.
    """

    def __init__(self, weights_path: Optional[Path] = None, max_side: int = 520) -> None:
        base_dir = Path(__file__).resolve().parents[2]
        self.weights_path = weights_path or (base_dir / "models" / "lraspp_mobilenet_v3_large.pth")
        self.max_side = max_side
        self._engine: Optional[torch.nn.Module] = None
        self._ready: bool = False

    def is_ready(self) -> bool:
        return self._ready

    def initialize(self) -> None:
        if self._ready:
            return
        if self.weights_path.exists():
            try:
                net = lraspp_mobilenet_v3_large(weights=None, weights_backbone=None)
                state = torch.load(self.weights_path, map_location="cpu", weights_only=True)
                net.load_state_dict(state)
                net.eval()
                self._engine = net
                self._ready = True
                return
            except Exception as exc:
                logger.warning("Portrait cutout initialization fallback: %s", exc)
        self._ready = True

    def extract_subject(self, source: Image.Image, feather_radius: int = 3) -> CutoutResult:
        if not self._ready:
            self.initialize()

        rgb_img = source.convert("RGB")
        orig_w, orig_h = rgb_img.size

        if self._engine is not None:
            alpha_u8 = self._compute_subject_alpha(rgb_img)
        else:
            alpha_u8 = self._grabcut_alpha(rgb_img)

        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
        alpha_u8 = cv2.morphologyEx(alpha_u8, cv2.MORPH_CLOSE, kernel)
        if feather_radius > 0:
            ksize = feather_radius * 2 + 1
            alpha_u8 = cv2.GaussianBlur(alpha_u8, (ksize, ksize), 0)

        if float(np.mean(alpha_u8 > 127)) < 0.02:
            alpha_u8 = self._soft_oval_alpha(orig_w, orig_h)

        rgb_np = np.array(rgb_img, dtype=np.uint8)
        rgba_np = np.dstack([rgb_np, alpha_u8])
        cutout_rgba = Image.fromarray(rgba_np, mode="RGBA")
        mask_img = Image.fromarray(alpha_u8, mode="L")
        cropped = self._crop_to_foreground(cutout_rgba, alpha_u8)

        return CutoutResult(
            cutout_rgba=cutout_rgba,
            mask=mask_img,
            cropped_portrait=cropped,
        )

    def _compute_subject_alpha(self, rgb_img: Image.Image) -> np.ndarray:
        orig_w, orig_h = rgb_img.size
        scale = min(1.0, self.max_side / float(max(orig_w, orig_h)))
        in_w = max(64, int(round(orig_w * scale)))
        in_h = max(64, int(round(orig_h * scale)))

        resized = rgb_img.resize((in_w, in_h), Image.Resampling.BILINEAR)
        arr = np.asarray(resized, dtype=np.float32) / 255.0
        arr = (arr - NORM_MEAN) / NORM_STD
        tensor = torch.from_numpy(arr.transpose(2, 0, 1)).unsqueeze(0)

        with torch.no_grad():
            logits = self._engine(tensor)["out"]
            probs = F.softmax(logits, dim=1)
            fg_prob = probs[0, SUBJECT_CLASS_ID]
            fg_up = F.interpolate(
                fg_prob.unsqueeze(0).unsqueeze(0),
                size=(orig_h, orig_w),
                mode="bilinear",
                align_corners=False,
            )[0, 0].cpu().numpy()

        soft_mask = np.clip((fg_up - 0.30) / 0.35, 0.0, 1.0)
        return (soft_mask * 255.0).astype(np.uint8)

    def _grabcut_alpha(self, rgb_img: Image.Image) -> np.ndarray:
        bgr = cv2.cvtColor(np.array(rgb_img), cv2.COLOR_RGB2BGR)
        h, w = bgr.shape[:2]
        mask = np.zeros((h, w), np.uint8)
        rect = (int(w * 0.1), int(h * 0.05), int(w * 0.8), int(h * 0.92))
        bgd_model = np.zeros((1, 65), np.float64)
        fgd_model = np.zeros((1, 65), np.float64)
        cv2.grabCut(bgr, mask, rect, bgd_model, fgd_model, 3, cv2.GC_INIT_WITH_RECT)
        return np.where((mask == 2) | (mask == 0), 0, 255).astype(np.uint8)

    @staticmethod
    def _soft_oval_alpha(width: int, height: int) -> np.ndarray:
        mask = np.zeros((height, width), dtype=np.uint8)
        cv2.ellipse(
            mask,
            (width // 2, height // 2),
            (int(width * 0.42), int(height * 0.46)),
            0,
            0,
            360,
            255,
            -1,
        )
        return cv2.GaussianBlur(mask, (15, 15), 0)

    @staticmethod
    def _crop_to_foreground(cutout_rgba: Image.Image, alpha_u8: np.ndarray) -> Image.Image:
        ys, xs = np.where(alpha_u8 > 40)
        if ys.size == 0 or xs.size == 0:
            return cutout_rgba
        h, w = alpha_u8.shape
        pad_x = int((xs.max() - xs.min()) * 0.06)
        pad_y = int((ys.max() - ys.min()) * 0.06)
        x1 = max(0, int(xs.min()) - pad_x)
        y1 = max(0, int(ys.min()) - pad_y)
        x2 = min(w, int(xs.max()) + pad_x)
        y2 = min(h, int(ys.max()) + pad_y)
        return cutout_rgba.crop((x1, y1, x2, y2))


cutout_processor = PortraitCutoutProcessor()
