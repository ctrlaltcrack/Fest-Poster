from __future__ import annotations

import gc
import logging
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from app.engine.backdrop_service import create_local_backdrop, render_festive_backdrop
from app.engine.cutout import CutoutResult, cutout_processor, normalize_and_downscale
from app.engine.harmonizer import harmonize_portrait
from app.engine.scene_director import PosterBlueprint, direct_poster_blueprint

logger = logging.getLogger(__name__)

BUNDLED_FONTS_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"

ProfileType = Literal["personal", "professional", "business", "organization"]
PlanTier = Literal["free", "basic", "pro"]
WorkflowStyle = Literal["traditional", "modern", "royal", "premium"]
OutputFormat = Literal["post_square", "status_story", "editorial_card", "print_banner"]

# Strictly capped <= 1920px max edge for Render 512 MB free-tier memory safety
OUTPUT_DIMENSIONS: dict[str, tuple[int, int]] = {
    "post_square": (1080, 1080),     # 1:1 Social Media Post
    "status_story": (1080, 1920),    # 9:16 WhatsApp Status / Story
    "editorial_card": (1080, 1350),  # 4:5 Editorial Portrait Card
    "print_banner": (1920, 1080),    # 16:9 Wide Print / Flex Banner
}


@dataclass
class PosterSpec:
    profile_type: ProfileType = "personal"
    plan_tier: PlanTier = "pro"
    event_id: str = ""
    festival_name: str = ""
    date_period: str = ""
    region: str = ""
    visual_theme: str = ""
    greeting_message: str = ""
    significance_text: str = ""
    person_name: str = ""
    designation: str = ""
    credentials: str = ""
    business_name: str = ""
    phone: str = ""
    email: str = ""
    address: str = ""
    social_media: str = ""
    family_members: List[str] = field(default_factory=list)
    food_items: List[str] = field(default_factory=list)
    service_highlights: List[str] = field(default_factory=list)
    style: WorkflowStyle = "traditional"
    output_format: OutputFormat = "post_square"
    remove_background: bool = True
    use_remote_backdrop: bool = True
    variation_seed: Optional[int] = None


@dataclass
class PosterBuildResult:
    poster_rgb: Image.Image
    clean_stage_rgb: Image.Image  # Decorated archetype backdrop WITHOUT text/portrait/logo (for Step 8 Canva Editor!)
    cutout: Optional[CutoutResult]
    blueprint: PosterBlueprint
    editor_layers: Dict[str, Any]
    dpi: int
    hero_rgb: Optional[Image.Image] = None  # Raw uninhabited hero art for cross-format reuse


def _hex_to_rgb(hex_color: str, default: Tuple[int, int, int] = (223, 90, 14)) -> Tuple[int, int, int]:
    try:
        h = hex_color.strip().lstrip("#")
        if len(h) == 6:
            return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
    except Exception:
        pass
    return default


def load_font(
    size: int,
    variant: Literal["display_bold", "serif_bold", "serif_italic", "script", "sans_bold", "sans_reg"] = "sans_reg",
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Loads bundled open-source TTF fonts first (works identically on Linux/Render & Windows)."""
    bundled_map = {
        "display_bold": [BUNDLED_FONTS_DIR / "Montserrat-Bold.ttf", BUNDLED_FONTS_DIR / "Poppins-Bold.ttf"],
        "serif_bold": [BUNDLED_FONTS_DIR / "PlayfairDisplay-Bold.ttf"],
        "serif_italic": [BUNDLED_FONTS_DIR / "PlayfairDisplay-Italic.ttf"],
        "script": [BUNDLED_FONTS_DIR / "GreatVibes-Regular.ttf", BUNDLED_FONTS_DIR / "PlayfairDisplay-Italic.ttf"],
        "sans_bold": [BUNDLED_FONTS_DIR / "Poppins-Bold.ttf", BUNDLED_FONTS_DIR / "Montserrat-Bold.ttf"],
        "sans_reg": [BUNDLED_FONTS_DIR / "Poppins-Regular.ttf"],
    }
    sys_fallbacks = [
        "C:/Windows/Fonts/georgiab.ttf",
        "C:/Windows/Fonts/segoeuib.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for p in bundled_map.get(variant, []):
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size=max(10, int(size)))
            except OSError:
                continue
    for sp in sys_fallbacks:
        if Path(sp).exists():
            try:
                return ImageFont.truetype(sp, size=max(10, int(size)))
            except OSError:
                continue
    return ImageFont.load_default()


def _wrap_lines(
    draw: ImageDraw.ImageDraw,
    text: str,
    max_width: int,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_lines: Optional[int] = None,
) -> List[str]:
    lines: List[str] = []
    for para in text.replace("\r\n", "\n").split("\n"):
        words = para.split()
        if not words:
            continue
        cur = ""
        for word in words:
            test = f"{cur} {word}".strip()
            if draw.textlength(test, font=font) <= max_width:
                cur = test
            else:
                if cur:
                    lines.append(cur)
                cur = word
        if cur:
            lines.append(cur)
    return lines[:max_lines] if max_lines is not None else lines


def _fit_font_size(
    draw: ImageDraw.ImageDraw,
    text: str,
    variant: Literal["display_bold", "serif_bold", "serif_italic", "script", "sans_bold", "sans_reg"],
    start_size: int,
    max_width: int,
    min_size: int = 22,
) -> tuple[ImageFont.FreeTypeFont | ImageFont.ImageFont, int]:
    sz = start_size
    while sz > min_size:
        f = load_font(sz, variant)
        if draw.textlength(text, font=f) <= max_width:
            return f, sz
        sz -= 3
    return load_font(min_size, variant), min_size


def _draw_text_layer(
    draw: ImageDraw.ImageDraw,
    layer: Dict[str, Any],
) -> int:
    """Draws a single structured text layer onto Pillow and returns its exact rendered height."""
    text = str(layer.get("text") or "").strip()
    if not text:
        return 0
    variant = layer.get("fontVariant", "sans_reg")
    size = int(layer.get("fontSize", 28))
    font = load_font(size, variant)
    max_w = int(layer.get("maxWidth", 500))
    align = layer.get("align", "left")
    color = layer.get("color", "#1E1916")
    max_lines = layer.get("maxLines")
    x = int(layer["x"])
    y = int(layer["y"])

    lines = _wrap_lines(draw, text, max_w, font, max_lines=max_lines)
    line_h = int(size * (1.22 if variant == "script" else 1.28))
    cur_y = y
    for line in lines:
        lw = draw.textlength(line, font=font)
        tx = x + int((max_w - lw) / 2) if align == "center" else (x + int(max_w - lw) if align == "right" else x)
        if layer.get("shadow"):
            draw.text((tx + 2, cur_y + 2), line, font=font, fill=(0, 0, 0, 55))
        draw.text((tx, cur_y), line, font=font, fill=color)
        cur_y += line_h
    return max(line_h, cur_y - y)


def _create_parchment_canvas(w: int, h: int, bg_hex: str, warm_hex: str) -> Image.Image:
    base = np.array(_hex_to_rgb(bg_hex, (254, 244, 220)), dtype=np.float32)[None, None, :]
    warm = np.array(_hex_to_rgb(warm_hex, (247, 223, 178)), dtype=np.float32)[None, None, :]
    yy, xx = np.mgrid[0:h, 0:w]
    nx = (xx / float(w) - 0.5) * 2.0
    ny = (yy / float(h) - 0.45) * 2.0
    radial = np.clip(np.sqrt(nx * nx + ny * ny) / 1.45, 0.0, 1.0)[:, :, None]
    arr = np.clip(base * (1.0 - radial * 0.48) + warm * (radial * 0.48), 0, 255).astype(np.uint8)
    return Image.fromarray(arr, mode="RGB").convert("RGBA")


def _soft_radial_vignette(img: Image.Image, inner_ratio: float = 0.66) -> Image.Image:
    rgba = img.convert("RGBA")
    w, h = rgba.size
    yy, xx = np.mgrid[0:h, 0:w]
    nx = (xx - w / 2.0) / (w / 2.0)
    ny = (yy - h / 2.0) / (h / 2.0)
    dist = np.sqrt(nx * nx + ny * ny)
    alpha = np.clip((1.0 - dist) / max(0.05, 1.0 - inner_ratio), 0.0, 1.0)
    alpha_u8 = (alpha ** 1.35 * 255.0).astype(np.uint8)
    r, g, b, a_orig = rgba.split()
    final_a = ((alpha_u8.astype(np.float32) * (np.asarray(a_orig, dtype=np.float32) / 255.0))).astype(np.uint8)
    out = Image.merge("RGBA", (r, g, b, Image.fromarray(final_a, mode="L")))
    rgba.close()
    return out


def _soft_edge_rect(img: Image.Image, feather_px: int = 70) -> Image.Image:
    rgba = img.convert("RGBA")
    w, h = rgba.size
    mask = np.ones((h, w), dtype=np.float32)
    f = min(feather_px, w // 3, h // 3)
    ramp = np.linspace(0.0, 1.0, f, dtype=np.float32)
    mask[:, :f] *= ramp[None, :]
    mask[h - f :, :] *= ramp[::-1, None]
    alpha_u8 = (mask * 255.0).astype(np.uint8)
    r, g, b, _ = rgba.split()
    out = Image.merge("RGBA", (r, g, b, Image.fromarray(alpha_u8, mode="L")))
    rgba.close()
    return out


def _draw_lotus_divider(draw: ImageDraw.ImageDraw, cx: int, y: int, half_len: int, color: Tuple[int, int, int]) -> None:
    col = (*color, 255)
    draw.line((cx - half_len, y, cx - 24, y), fill=col, width=2)
    draw.line((cx + 24, y, cx + half_len, y), fill=col, width=2)
    draw.polygon([(cx, y - 12), (cx - 5, y + 4), (cx, y + 7), (cx + 5, y + 4)], fill=col)
    draw.polygon([(cx - 11, y - 7), (cx - 13, y + 4), (cx - 4, y + 6)], fill=col)
    draw.polygon([(cx + 11, y - 7), (cx + 13, y + 4), (cx + 4, y + 6)], fill=col)


def _draw_vector_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, kind: int, color: Tuple[int, int, int]) -> None:
    c = (*color, 255)
    k = kind % 7
    if k == 0:
        draw.polygon([(cx, cy - 14), (cx - 5, cy + 5), (cx, cy + 9), (cx + 5, cy + 5)], outline=c, width=2)
        draw.polygon([(cx - 13, cy - 7), (cx - 11, cy + 7), (cx - 3, cy + 8)], outline=c, width=2)
        draw.polygon([(cx + 13, cy - 7), (cx + 11, cy + 7), (cx + 3, cy + 8)], outline=c, width=2)
    elif k == 1:
        draw.pieslice((cx - 14, cy - 2, cx + 14, cy + 14), start=0, end=180, outline=c, width=2)
        draw.line((cx - 14, cy + 6, cx + 14, cy + 6), fill=c, width=2)
        draw.polygon([(cx, cy - 14), (cx - 4, cy - 2), (cx, cy + 3), (cx + 4, cy - 2)], fill=c)
    elif k == 2:
        draw.ellipse((cx - 7, cy - 7, cx + 7, cy + 7), outline=c, width=2)
        for i in range(8):
            a = i * math.pi / 4.0
            draw.line((cx + math.cos(a) * 10, cy + math.sin(a) * 10, cx + math.cos(a) * 15, cy + math.sin(a) * 15), fill=c, width=2)
    elif k == 3:
        draw.polygon(
            [(cx, cy - 14), (cx + 4, cy - 4), (cx + 14, cy), (cx + 4, cy + 4), (cx, cy + 14), (cx - 4, cy + 4), (cx - 14, cy), (cx - 4, cy - 4)],
            outline=c,
            width=2,
        )
    elif k == 4:
        draw.polygon([(cx, cy - 13), (cx + 13, cy), (cx, cy + 13), (cx - 13, cy)], outline=c, width=2)
        draw.ellipse((cx - 5, cy - 5, cx + 5, cy + 5), outline=c, width=2)
    elif k == 5:
        draw.polygon([(cx, cy - 14), (cx + 9, cy - 2), (cx, cy + 13), (cx - 9, cy - 2)], outline=c, width=2)
        draw.line((cx, cy - 10, cx, cy + 10), fill=c, width=2)
    else:
        draw.ellipse((cx - 11, cy - 9, cx + 2, cy + 4), outline=c, width=2)
        draw.ellipse((cx - 2, cy - 9, cx + 11, cy + 4), outline=c, width=2)
        draw.polygon([(cx - 10, cy), (cx, cy + 12), (cx + 10, cy)], outline=c, width=2)


def _draw_top_crest_with_ribbons(canvas: Image.Image, primary: Tuple[int, int, int], secondary: Tuple[int, int, int]) -> tuple[int, int, int]:
    """Draws centered top emblem badge flanked by decorative silk ribbons (Archetype A)."""
    w, h = canvas.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    cx = w // 2
    cy = int(min(w, h) * 0.095)
    r = int(min(w, h) * 0.062)
    span = int(min(w, h) * 0.24)

    for sign in (-1, 1):
        pts = [
            (cx + sign * int(r * 0.8), cy - int(r * 0.28)),
            (cx + sign * int(span * 0.6), cy - int(r * 0.42)),
            (cx + sign * span, cy - int(r * 0.08)),
            (cx + sign * int(span * 1.12), cy + int(r * 0.42)),
            (cx + sign * int(span * 0.6), cy + int(r * 0.30)),
            (cx + sign * int(r * 0.85), cy + int(r * 0.36)),
        ]
        draw.polygon(pts, fill=(*primary, 240))
        pts_in = [
            (cx + sign * int(r * 0.9), cy - int(r * 0.06)),
            (cx + sign * int(span * 0.58), cy - int(r * 0.18)),
            (cx + sign * int(span * 0.9), cy + int(r * 0.10)),
            (cx + sign * int(span * 0.58), cy + int(r * 0.16)),
            (cx + sign * int(r * 0.9), cy + int(r * 0.16)),
        ]
        draw.polygon(pts_in, fill=(255, 214, 102, 220))

    draw.ellipse((cx - r - 6, cy - r - 6, cx + r + 6, cy + r + 6), fill=(255, 255, 255, 255))
    draw.arc((cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3), start=180, end=360, fill=(*primary, 255), width=5)
    draw.arc((cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3), start=0, end=180, fill=(*secondary, 255), width=5)

    # Default lotus crest inside medallion (if no custom logo uploaded)
    for ang_deg in (-48, -24, 0, 24, 48):
        ang = math.radians(ang_deg - 90)
        px = cx + math.cos(ang) * (r * 0.56)
        py = cy + int(r * 0.22) + math.sin(ang) * (r * 0.60)
        draw.polygon(
            [
                (cx, cy + int(r * 0.25)),
                (cx + math.cos(ang - 0.22) * (r * 0.35), cy + int(r * 0.22) + math.sin(ang - 0.22) * (r * 0.38)),
                (px, py),
                (cx + math.cos(ang + 0.22) * (r * 0.35), cy + int(r * 0.22) + math.sin(ang + 0.22) * (r * 0.38)),
            ],
            fill=(*primary, 235),
            outline=(255, 248, 230, 255),
        )
    canvas.alpha_composite(layer)
    layer.close()
    return cx, cy, r


def _draw_scalloped_banner(canvas: Image.Image, top_y: int, fill_rgb: Tuple[int, int, int]) -> None:
    w, h = canvas.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    draw.rectangle((0, top_y + 18, w, h), fill=(*fill_rgb, 255))
    arch_r = 20
    step = arch_r * 2 - 2
    for x in range(0, w + step, step):
        draw.pieslice((x - arch_r, top_y, x + arch_r, top_y + arch_r * 2), start=180, end=360, fill=(*fill_rgb, 255))
        draw.ellipse((x - 4, top_y - 5, x + 4, top_y + 3), fill=(*fill_rgb, 255))
    canvas.alpha_composite(layer)
    layer.close()


def _draw_marigold_toran_and_lamps(canvas: Image.Image) -> None:
    """Lush marigold & mango-leaf toran across top + brass hanging lamps + bottom corner floral clusters (Archetype C)."""
    w, h = canvas.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)

    orange = (238, 108, 14, 255)
    yellow = (255, 198, 22, 255)
    red_m = (212, 54, 18, 255)
    leaf_dark = (32, 110, 38, 255)
    leaf_mid = (66, 148, 48, 255)
    brass = (186, 128, 26, 255)
    brass_hi = (255, 224, 118, 255)

    # Hanging brass chain lamps at top-left & top-right corners
    for lx, chain_len in [(64, 175), (124, 132), (w - 124, 132), (w - 64, 175)]:
        draw.line((lx, 0, lx, chain_len), fill=brass, width=3)
        for cy_l in range(18, chain_len, 14):
            draw.ellipse((lx - 3, cy_l - 3, lx + 3, cy_l + 3), fill=brass_hi)
        draw.pieslice((lx - 24, chain_len - 10, lx + 24, chain_len + 22), start=0, end=180, fill=brass, outline=brass_hi, width=2)
        draw.rectangle((lx - 5, chain_len - 20, lx + 5, chain_len + 4), fill=brass)
        for fx in (lx - 22, lx + 22):
            draw.polygon([(fx, chain_len - 12), (fx - 5, chain_len + 2), (fx + 5, chain_len + 2)], fill=(255, 220, 72, 255))

    # Full-width scalloped marigold + mango leaf toran
    num_arches = 6 if w >= 1500 else 4
    arch_w = w / num_arches
    for a in range(num_arches):
        x0 = a * arch_w
        steps = 14
        for i in range(steps + 1):
            t = i / steps
            px = x0 + t * arch_w
            py = 14 + math.sin(t * math.pi) * 48
            if i % 2 == 1 and 1 <= i <= steps - 1:
                lw, lh = 15, 52
                draw.polygon(
                    [(px, py + 4), (px - lw, py + lh * 0.55), (px, py + lh), (px + lw, py + lh * 0.55)],
                    fill=leaf_dark if i % 4 == 1 else leaf_mid,
                    outline=(24, 82, 26, 200),
                )
            r = 21
            col = [orange, yellow, red_m][(a * 3 + i) % 3]
            draw.ellipse((px - r, py - r, px + r, py + r), fill=col, outline=(165, 62, 8, 180), width=1)
            draw.ellipse((px - r // 2, py - r // 2, px + r // 2, py + r // 2), fill=(255, 228, 110, 175))

    # Bottom-left & bottom-right marigold floral corner clusters
    for corner_x, sign in [(0, 1), (w, -1)]:
        for k in range(7):
            bx = corner_x + sign * (22 + k * 26)
            by = h - 18 - int((6 - k) * 9)
            draw.polygon([(bx, by), (bx + sign * 24, by - 44), (bx + sign * 38, by - 12)], fill=leaf_dark if k % 2 == 0 else leaf_mid)
            r = 22 - k
            col = [orange, yellow, red_m][k % 3]
            draw.ellipse((bx - r, by - r, bx + r, by + r), fill=col, outline=(160, 58, 10, 180), width=1)

    canvas.alpha_composite(layer)
    layer.close()


def _paste_waist_up_portrait(
    canvas: Image.Image,
    portrait_rgba: Image.Image,
    x_center: int,
    bottom_y: int,
    max_w: int,
    max_h: int,
) -> Dict[str, int]:
    """Composites uncropped waist-up portrait cutout with soft ground/drop shadow."""
    pw, ph = portrait_rgba.size
    scale = min(max_w / float(pw), max_h / float(ph))
    tw, th = max(1, int(pw * scale)), max(1, int(ph * scale))
    resized = portrait_rgba.resize((tw, th), Image.Resampling.LANCZOS)

    px = max(0, min(canvas.width - tw, x_center - tw // 2))
    py = max(0, bottom_y - th)

    alpha_ch = resized.split()[3]
    pad = 22
    sh = Image.new("RGBA", (tw + pad * 2, th + pad * 2), (0, 0, 0, 0))
    sil = Image.new("RGBA", (tw, th), (15, 10, 18, 95))
    sh.paste(sil, (pad + 5, pad + 6), mask=alpha_ch)
    sil.close()
    sh_blur = sh.filter(ImageFilter.GaussianBlur(12))
    sh.close()

    canvas.alpha_composite(sh_blur, (max(0, px - pad), max(0, py - pad)))
    canvas.alpha_composite(resized, (px, py))
    sh_blur.close()
    resized.close()
    return {"x": px, "y": py, "w": tw, "h": th}


def _paste_logo_in_box(
    canvas: Image.Image,
    logo_img: Image.Image,
    cx: int,
    cy: int,
    max_w: int,
    max_h: int,
    framed: bool = False,
) -> Dict[str, int]:
    lw, lh = logo_img.size
    scale = min(max_w / float(lw), max_h / float(lh))
    nw, nh = max(1, int(lw * scale)), max(1, int(lh * scale))
    resized = logo_img.convert("RGBA").resize((nw, nh), Image.Resampling.LANCZOS)

    if framed:
        pad = 10
        bw, bh = nw + pad * 2, nh + pad * 2
        lx, ly = max(8, cx - bw // 2), max(8, cy - bh // 2)
        badge = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
        ImageDraw.Draw(badge).rounded_rectangle(
            (0, 0, bw - 1, bh - 1),
            radius=14,
            fill=(255, 255, 255, 240),
            outline=(212, 165, 58, 230),
            width=2,
        )
        badge.alpha_composite(resized, (pad, pad))
        canvas.alpha_composite(badge, (lx, ly))
        badge.close()
        resized.close()
        return {"x": lx, "y": ly, "w": bw, "h": bh, "framed": True}

    lx, ly = max(8, cx - nw // 2), max(8, cy - nh // 2)
    canvas.alpha_composite(resized, (lx, ly))
    resized.close()
    return {"x": lx, "y": ly, "w": nw, "h": nh, "framed": False}


def _apply_free_watermark(canvas: Image.Image) -> None:
    w, h = canvas.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    font = load_font(max(15, int(min(w, h) * 0.017)), "sans_bold")
    text = "Created with FestivePoster Studio"
    tw = draw.textlength(text, font=font)
    px = w - int(tw) - 20
    py = 12
    draw.rounded_rectangle((px - 10, py - 4, w - 12, py + int(font.size * 1.4)), radius=8, fill=(0, 0, 0, 120))
    draw.text((px, py), text, font=font, fill=(255, 240, 200, 215))
    canvas.alpha_composite(layer)
    layer.close()


# =====================================================================
# ARCHETYPE A: PERSONAL / PUBLIC LEADER CAMPAIGN LAYOUT
# =====================================================================
def _compose_leader_archetype(
    w: int,
    h: int,
    hero_rgba: Image.Image,
    portrait_rgba: Optional[Image.Image],
    logo_primary: Optional[Image.Image],
    spec: PosterSpec,
    bp: PosterBlueprint,
) -> tuple[Image.Image, Image.Image, Dict[str, Any]]:
    pal = bp.palette
    primary = _hex_to_rgb(pal["primary"], (223, 90, 14))
    secondary = _hex_to_rgb(pal["secondary"], (26, 122, 66))
    footer_rgb = _hex_to_rgb(pal["footer_bg"], primary)
    is_tall = h > w * 1.25
    is_wide = w > h * 1.25

    stage = _create_parchment_canvas(w, h, pal["canvas_bg"], pal["canvas_warm"])
    crest_cx, crest_cy, crest_r = _draw_top_crest_with_ribbons(stage, primary, secondary)

    # Decorative sunburst circular frame holding the uninhabited FLUX cultural artwork
    if is_tall:
        hero_cx, hero_cy, hero_r = w // 2, int(h * 0.34), int(w * 0.27)
    elif is_wide:
        hero_cx, hero_cy, hero_r = int(w * 0.23), int(h * 0.45), int(h * 0.25)
    else:
        hero_cx, hero_cy, hero_r = int(w * 0.28), int(h * 0.44), int(min(w, h) * 0.21)

    ring_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rdraw = ImageDraw.Draw(ring_layer)
    for i in range(28):
        ang = 2.0 * math.pi * i / 28
        ro = hero_r + (22 if i % 2 == 0 else 13)
        px = hero_cx + math.cos(ang) * ro
        py = hero_cy + math.sin(ang) * ro
        pr = 12 if i % 2 == 0 else 8
        rdraw.ellipse((px - pr, py - pr, px + pr, py + pr), fill=(*primary, 225))
    rdraw.ellipse((hero_cx - hero_r - 10, hero_cy - hero_r - 10, hero_cx + hero_r + 10, hero_cy + hero_r + 10), fill=(*primary, 245))
    rdraw.ellipse((hero_cx - hero_r - 2, hero_cy - hero_r - 2, hero_cx + hero_r + 2, hero_cy + hero_r + 2), outline=(255, 236, 175, 255), width=4)
    stage.alpha_composite(ring_layer)
    ring_layer.close()

    diam = hero_r * 2
    hero_sq = hero_rgba.resize((diam, diam), Image.Resampling.LANCZOS)
    mask_hi = Image.new("L", (diam * 4, diam * 4), 0)
    ImageDraw.Draw(mask_hi).ellipse((0, 0, diam * 4, diam * 4), fill=255)
    mask = mask_hi.resize((diam, diam), Image.Resampling.LANCZOS)
    mask_hi.close()
    stage.paste(hero_sq, (hero_cx - hero_r, hero_cy - hero_r), mask=mask)
    hero_sq.close()
    mask.close()

    # Full-width high-contrast scalloped bottom banner
    banner_top = int(h * (0.86 if is_tall else 0.82))
    _draw_scalloped_banner(stage, banner_top, footer_rgb)

    # Save clean stage for Step 8 Canva Editor BEFORE painting editable layers
    clean_stage_rgb = stage.convert("RGB")
    final_canvas = stage.copy()
    stage.close()

    logo_rect: Optional[Dict[str, int]] = None
    if logo_primary is not None:
        logo_rect = _paste_logo_in_box(final_canvas, logo_primary, crest_cx, crest_cy, int(crest_r * 1.55), int(crest_r * 1.55), framed=False)

    portrait_rect: Optional[Dict[str, int]] = None
    if portrait_rgba is not None:
        if is_tall:
            p_cx, p_mw, p_mh = int(w * 0.72), int(w * 0.58), int(h * 0.34)
        elif is_wide:
            p_cx, p_mw, p_mh = int(w * 0.84), int(w * 0.34), int(h * 0.64)
        else:
            p_cx, p_mw, p_mh = int(w * 0.78), int(w * 0.46), int(h * 0.52)
        portrait_rect = _paste_waist_up_portrait(final_canvas, portrait_rgba, p_cx, h, p_mw, p_mh)

    # Build strictly non-overlapping editable text layers
    draw = ImageDraw.Draw(final_canvas)
    s = min(w, h) / 1080.0
    text_layers: List[Dict[str, Any]] = []

    if is_tall:
        title_x, title_w, title_y = int(w * 0.08), int(w * 0.84), int(h * 0.52)
        title_align = "center"
        quote_x, quote_w, quote_y = int(w * 0.08), int(w * 0.52), int(h * 0.67)
    elif is_wide:
        title_x, title_w, title_y = int(w * 0.42), int(w * 0.36), int(h * 0.21)
        title_align = "center"
        quote_x, quote_w, quote_y = int(w * 0.05), int(w * 0.36), int(h * 0.72)
    else:
        title_x, title_w, title_y = int(w * 0.53), int(w * 0.44), int(h * 0.22)
        title_align = "center"
        quote_x, quote_w, quote_y = int(w * 0.04), int(w * 0.48), int(h * 0.67)

    # Right/Center Headline stack (Prefix + Oversized Main + Expressive Script Suffix)
    cur_ty = title_y
    if bp.headline_prefix:
        pf_sz = int(30 * s)
        l_pre = {
            "id": "headline_prefix", "label": "Headline Prefix", "text": bp.headline_prefix,
            "x": title_x, "y": cur_ty, "maxWidth": title_w, "fontSize": pf_sz,
            "color": pal["dark_text"], "fontVariant": "display_bold", "align": title_align, "maxLines": 1,
        }
        cur_ty += _draw_text_layer(draw, l_pre) + 4
        text_layers.append(l_pre)

    _, fit_main_sz = _fit_font_size(draw, bp.headline_main, "display_bold", int(82 * s), title_w, min_size=34)
    l_main = {
        "id": "headline", "label": "Festival Headline", "text": bp.headline_main,
        "x": title_x, "y": cur_ty, "maxWidth": title_w, "fontSize": fit_main_sz,
        "color": pal["headline"], "fontVariant": "display_bold", "align": title_align, "maxLines": 2, "shadow": True,
    }
    cur_ty += _draw_text_layer(draw, l_main) + 2
    text_layers.append(l_main)

    if bp.headline_suffix:
        sf_sz = int(58 * s)
        l_suf = {
            "id": "headline_suffix", "label": "Headline Script", "text": bp.headline_suffix,
            "x": title_x, "y": cur_ty, "maxWidth": title_w, "fontSize": sf_sz,
            "color": pal["dark_text"], "fontVariant": "script", "align": title_align, "maxLines": 1,
        }
        cur_ty += _draw_text_layer(draw, l_suf) + 6
        text_layers.append(l_suf)

    # Date & Italic Greeting + Significance underneath Left Sunburst
    cur_qy = quote_y
    if spec.date_period.strip():
        l_dt = {
            "id": "date_badge", "label": "Event Date", "text": spec.date_period.strip(),
            "x": quote_x, "y": cur_qy, "maxWidth": quote_w, "fontSize": int(24 * s),
            "color": pal["headline"], "fontVariant": "serif_bold", "align": "center" if not is_tall else "left", "maxLines": 1,
        }
        cur_qy += _draw_text_layer(draw, l_dt) + 6
        text_layers.append(l_dt)

    quote_copy = spec.greeting_message.strip() or bp.greeting
    l_q = {
        "id": "greeting", "label": "Greeting Quote", "text": quote_copy,
        "x": quote_x, "y": cur_qy, "maxWidth": quote_w, "fontSize": int(23 * s),
        "color": pal["dark_text"], "fontVariant": "serif_italic", "align": "center" if not is_tall else "left", "maxLines": 3,
    }
    cur_qy += _draw_text_layer(draw, l_q) + 6
    text_layers.append(l_q)

    # Conditional food/feast block ONLY when provided
    clean_food = [f.strip() for f in spec.food_items if f.strip()]
    if clean_food and (cur_ty + 60 < banner_top):
        food_txt = "Prasadam & Feast: " + " • ".join(clean_food[:3])
        l_food = {
            "id": "food", "label": "Festive Feast / Food", "text": food_txt,
            "x": title_x, "y": cur_ty + 8, "maxWidth": title_w, "fontSize": int(20 * s),
            "color": pal["dark_text"], "fontVariant": "sans_bold", "align": title_align, "maxLines": 2,
        }
        _draw_text_layer(draw, l_food)
        text_layers.append(l_food)

    # High-contrast Bottom Scalloped Banner: Bold Name + Designation + Family/Contact
    foot_x = int(w * 0.045)
    foot_w = int(w * (0.52 if portrait_rect else 0.90))
    foot_y = banner_top + int((h - banner_top) * 0.22)

    if spec.person_name.strip():
        _, name_sz = _fit_font_size(draw, spec.person_name.strip(), "serif_bold", int(46 * s), foot_w, min_size=26)
        l_name = {
            "id": "sender_name", "label": "Sender Name", "text": spec.person_name.strip(),
            "x": foot_x, "y": foot_y, "maxWidth": foot_w, "fontSize": name_sz,
            "color": pal["footer_text"], "fontVariant": "serif_bold", "align": "left", "maxLines": 1,
        }
        foot_y += _draw_text_layer(draw, l_name) + 4
        text_layers.append(l_name)

    role_line = "  |  ".join([x for x in [spec.designation.strip(), spec.credentials.strip(), spec.business_name.strip()] if x])
    if role_line:
        l_role = {
            "id": "sender_role", "label": "Designation & Org", "text": role_line,
            "x": foot_x, "y": foot_y, "maxWidth": foot_w, "fontSize": int(23 * s),
            "color": pal["footer_text"], "fontVariant": "sans_reg", "align": "left", "maxLines": 1,
        }
        foot_y += _draw_text_layer(draw, l_role) + 4
        text_layers.append(l_role)

    fam_contact = "  •  ".join([
        f"With Wishes From: {', '.join(spec.family_members)}" if spec.family_members else "",
        spec.phone.strip(),
        spec.social_media.strip(),
    ])
    fam_contact = "  •  ".join([p for p in fam_contact.split("  •  ") if p.strip()])
    if fam_contact and foot_y < h - 18:
        l_fam = {
            "id": "family", "label": "Family & Contact", "text": fam_contact,
            "x": foot_x, "y": foot_y, "maxWidth": foot_w, "fontSize": int(18 * s),
            "color": "#FFE8B8", "fontVariant": "sans_reg", "align": "left", "maxLines": 1,
        }
        _draw_text_layer(draw, l_fam)
        text_layers.append(l_fam)

    editor_meta = {
        "width": w, "height": h, "archetype": "leader_campaign",
        "palette": pal, "portrait_layer": portrait_rect, "logo_layer": logo_rect,
        "secondary_logo_layer": None, "text_layers": text_layers,
        "significance": bp.significance, "greeting": quote_copy, "variation_seed": bp.variation_seed,
    }
    return final_canvas, clean_stage_rgb, editor_meta


# =====================================================================
# ARCHETYPE B: PROFESSIONAL / SPECIALIST (DOCTOR / ADVOCATE / CONSULTANT)
# =====================================================================
def _compose_professional_archetype(
    w: int,
    h: int,
    hero_rgba: Image.Image,
    portrait_rgba: Optional[Image.Image],
    logo_primary: Optional[Image.Image],
    spec: PosterSpec,
    bp: PosterBlueprint,
) -> tuple[Image.Image, Image.Image, Dict[str, Any]]:
    pal = bp.palette
    jewel = _hex_to_rgb(pal["primary"], (14, 77, 58))
    gold = _hex_to_rgb(pal["accent_gold"], (198, 151, 56))
    tint = _hex_to_rgb(pal.get("tint_bg", "#E6F1EC"), (230, 241, 236))
    footer_rgb = _hex_to_rgb(pal["footer_bg"], (11, 61, 46))
    is_wide = w > h * 1.25

    stage = _create_parchment_canvas(w, h, pal["canvas_bg"], pal["canvas_warm"])

    # Top-right uninhabited cultural centerpiece softly melted into bright editorial ivory
    hero_box = int(min(w, h) * (0.48 if is_wide else 0.50))
    hero_resized = hero_rgba.resize((hero_box, hero_box), Image.Resampling.LANCZOS)
    hero_soft = _soft_edge_rect(hero_resized, feather_px=max(48, hero_box // 7))
    hero_resized.close()
    stage.alpha_composite(hero_soft, (w - hero_box, 0))
    hero_soft.close()

    sdraw = ImageDraw.Draw(stage)
    s = min(w, h) / 1080.0

    # Top-left 3 minimalist circular line-icons representing professional pillars
    pillars_top = spec.service_highlights[:3] if len(spec.service_highlights) >= 3 else ["CARE & TRUST", "EXPERTISE", "WELL-BEING"]
    badge_y = int(h * (0.27 if not is_wide else 0.30))
    badge_r = int(28 * s)
    badge_step = int(122 * s)
    f_b = load_font(int(13 * s), "sans_bold")
    for idx in range(3):
        bx = int(w * 0.085) + idx * badge_step
        sdraw.ellipse((bx - badge_r, badge_y - badge_r, bx + badge_r, badge_y + badge_r), fill=(*tint, 255), outline=(*gold, 185), width=2)
        _draw_vector_icon(sdraw, bx, badge_y, idx, jewel)
        lbl = pillars_top[idx].upper()[:16]
        lw = sdraw.textlength(lbl, font=f_b)
        sdraw.text((bx - lw / 2, badge_y + badge_r + 8), lbl, font=f_b, fill=pal["muted_text"])

    # Bottom 3-to-4 column horizontal Service Footer Strip + dark brand bar
    shelf_top = int(h * 0.81)
    bar_top = int(h * 0.925)
    sdraw.rectangle((0, shelf_top, w, bar_top), fill=(*tint, 255))
    sdraw.line((0, shelf_top, w, shelf_top), fill=(*gold, 235), width=3)

    services = spec.service_highlights[:4] if spec.service_highlights else [
        "DEDICATED CARE", "CONSULTATION", "EXCELLENCE", "COMMUNITY HEALTH"
    ]
    col_n = max(3, min(4, len(services)))
    while len(services) < col_n:
        services.append("EXCELLENCE")
    col_w = w // col_n
    for idx in range(col_n):
        px = idx * col_w + col_w // 2
        if idx > 0:
            sdraw.line((idx * col_w, shelf_top + 18, idx * col_w, bar_top - 18), fill=(*jewel, 65), width=1)
        ir = int(24 * s)
        iy = shelf_top + int((bar_top - shelf_top) * 0.34)
        sdraw.ellipse((px - ir, iy - ir, px + ir, iy + ir), fill=(255, 255, 255, 240), outline=(*gold, 190), width=2)
        _draw_vector_icon(sdraw, px, iy, idx + 3, jewel)

    # Solid dark jewel bottom brand strip
    sdraw.rectangle((0, bar_top, w, h), fill=(*footer_rgb, 255))

    # Thin lotus divider in right typography zone
    right_cx = int(w * 0.74)
    _draw_lotus_divider(sdraw, right_cx, int(h * 0.765), int(w * 0.12), gold)

    # Save clean stage for Step 8 Canva Editor BEFORE painting portrait/pill/text layers
    clean_stage_rgb = stage.convert("RGB")
    final_canvas = stage.copy()
    stage.close()

    # Center-left waist-up hero portrait standing naturally upward from the service shelf
    portrait_rect: Optional[Dict[str, int]] = None
    if portrait_rgba is not None:
        p_cx = int(w * 0.27)
        p_bottom = int(h * 0.77)
        portrait_rect = _paste_waist_up_portrait(final_canvas, portrait_rgba, p_cx, p_bottom, int(w * 0.44), int(h * 0.46))

    # Rounded deep-jewel Identity Pill Card overlapping lower torso (Name, Title, Qualifications)
    pill_box = (int(w * 0.04), int(h * 0.665), int(w * 0.51), int(h * 0.79))
    has_identity = any([spec.person_name.strip(), spec.designation.strip(), spec.credentials.strip(), spec.business_name.strip()])
    if has_identity:
        sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((pill_box[0] + 5, pill_box[1] + 6, pill_box[2] + 5, pill_box[3] + 6), radius=20, fill=(10, 20, 18, 65))
        sh_b = sh.filter(ImageFilter.GaussianBlur(8))
        sh.close()
        final_canvas.alpha_composite(sh_b)
        sh_b.close()
        p_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(p_layer).rounded_rectangle(pill_box, radius=20, fill=(*jewel, 255), outline=(*gold, 220), width=2)
        final_canvas.alpha_composite(p_layer)
        p_layer.close()

    logo_rect: Optional[Dict[str, int]] = None
    if logo_primary is not None:
        logo_rect = _paste_logo_in_box(final_canvas, logo_primary, int(w * 0.44), int(h * 0.065), int(92 * s), int(92 * s), framed=True)

    draw = ImageDraw.Draw(final_canvas)
    text_layers: List[Dict[str, Any]] = []

    # Top-left italic quote
    top_quote = f"“{spec.greeting_message.strip() or bp.greeting}”"
    l_tq = {
        "id": "top_quote", "label": "Editorial Quote", "text": top_quote,
        "x": int(w * 0.042), "y": int(h * 0.036), "maxWidth": int(w * 0.36),
        "fontSize": int(24 * s), "color": pal["dark_text"], "fontVariant": "serif_italic", "align": "left", "maxLines": 4,
    }
    _draw_text_layer(draw, l_tq)
    text_layers.append(l_tq)

    # Right typography stack: HAPPY + Festival Title + Significance/Blessing + optional Food
    rx, rw = int(w * 0.54), int(w * 0.42)
    ry = int(h * (0.43 if not is_wide else 0.48))

    l_hp = {
        "id": "headline_prefix", "label": "Greeting Top", "text": "  ".join(list(bp.headline_prefix[:10])),
        "x": rx, "y": ry, "maxWidth": rw, "fontSize": int(22 * s),
        "color": pal["headline"], "fontVariant": "sans_bold", "align": "center", "maxLines": 1,
    }
    ry += _draw_text_layer(draw, l_hp) + 4
    text_layers.append(l_hp)

    _, f_ts = _fit_font_size(draw, bp.headline_main.title(), "serif_bold", int(64 * s), rw, min_size=30)
    l_ht = {
        "id": "headline", "label": "Festival Headline", "text": bp.headline_main.title(),
        "x": rx, "y": ry, "maxWidth": rw, "fontSize": f_ts,
        "color": pal["headline"], "fontVariant": "serif_bold", "align": "center", "maxLines": 2,
    }
    ry += _draw_text_layer(draw, l_ht) + 10
    text_layers.append(l_ht)

    blessing_text = spec.significance_text.strip() or bp.significance
    l_sig = {
        "id": "significance", "label": "Day Significance & Blessing", "text": blessing_text,
        "x": rx, "y": ry, "maxWidth": rw, "fontSize": int(19 * s),
        "color": pal["muted_text"], "fontVariant": "sans_reg", "align": "center", "maxLines": 4,
    }
    ry += _draw_text_layer(draw, l_sig) + 8
    text_layers.append(l_sig)

    clean_food = [f.strip() for f in spec.food_items if f.strip()]
    if clean_food and ry < int(h * 0.72):
        l_fd = {
            "id": "food", "label": "Festive Food / Prasadam", "text": "Feast: " + " • ".join(clean_food[:3]),
            "x": rx, "y": ry, "maxWidth": rw, "fontSize": int(17 * s),
            "color": pal["headline"], "fontVariant": "sans_bold", "align": "center", "maxLines": 2,
        }
        _draw_text_layer(draw, l_fd)
        text_layers.append(l_fd)

    # Identity Pill Text (Name, Designation, Credentials)
    if has_identity:
        px_in, pw_in = pill_box[0] + 18, (pill_box[2] - pill_box[0]) - 36
        py_in = pill_box[1] + 14
        if spec.person_name.strip():
            _, n_sz = _fit_font_size(draw, spec.person_name.strip(), "serif_bold", int(38 * s), pw_in, min_size=22)
            l_nm = {
                "id": "sender_name", "label": "Professional Name", "text": spec.person_name.strip(),
                "x": px_in, "y": py_in, "maxWidth": pw_in, "fontSize": n_sz,
                "color": "#FFFFFF", "fontVariant": "serif_bold", "align": "center", "maxLines": 1,
            }
            py_in += _draw_text_layer(draw, l_nm) + 4
            text_layers.append(l_nm)
        if spec.designation.strip():
            l_ds = {
                "id": "sender_role", "label": "Designation", "text": spec.designation.strip(),
                "x": px_in, "y": py_in, "maxWidth": pw_in, "fontSize": int(21 * s),
                "color": "#F3E6C4", "fontVariant": "serif_italic", "align": "center", "maxLines": 1,
            }
            py_in += _draw_text_layer(draw, l_ds) + 3
            text_layers.append(l_ds)
        cred_line = "  |  ".join([x for x in [spec.credentials.strip(), spec.business_name.strip()] if x]).upper()
        if cred_line:
            l_cr = {
                "id": "credentials", "label": "Credentials / Degrees", "text": cred_line,
                "x": px_in, "y": py_in, "maxWidth": pw_in, "fontSize": int(14 * s),
                "color": "#DCECE5", "fontVariant": "sans_bold", "align": "center", "maxLines": 1,
            }
            _draw_text_layer(draw, l_cr)
            text_layers.append(l_cr)

    # Bottom 3–4 Service Column Labels (Editable!)
    for idx in range(col_n):
        sx = idx * col_w + 10
        sw = col_w - 20
        sy = shelf_top + int((bar_top - shelf_top) * 0.65)
        l_sv = {
            "id": f"service_{idx + 1}", "label": f"Service Pillar {idx + 1}", "text": services[idx].upper(),
            "x": sx, "y": sy, "maxWidth": sw, "fontSize": int(14 * s),
            "color": pal["headline"], "fontVariant": "sans_bold", "align": "center", "maxLines": 2,
        }
        _draw_text_layer(draw, l_sv)
        text_layers.append(l_sv)

    # Bottom Dark Brand Strip: Contact/Family + Calligraphic Motto
    foot_left = "  |  ".join([x for x in [spec.phone.strip(), spec.email.strip(), spec.address.strip()] if x]) or "COMPASSION   |   EXPERTISE   |   TRUST"
    l_fl = {
        "id": "contact", "label": "Footer Contact / Values", "text": foot_left.upper(),
        "x": int(w * 0.04), "y": bar_top + int((h - bar_top) * 0.34), "maxWidth": int(w * 0.56),
        "fontSize": int(15 * s), "color": pal["footer_text"], "fontVariant": "sans_reg", "align": "left", "maxLines": 1,
    }
    _draw_text_layer(draw, l_fl)
    text_layers.append(l_fl)

    l_mt = {
        "id": "motto", "label": "Brand Motto", "text": bp.motto,
        "x": int(w * 0.60), "y": bar_top + int((h - bar_top) * 0.16), "maxWidth": int(w * 0.36),
        "fontSize": int(36 * s), "color": "#F7E1A0", "fontVariant": "script", "align": "right", "maxLines": 1,
    }
    _draw_text_layer(draw, l_mt)
    text_layers.append(l_mt)

    editor_meta = {
        "width": w, "height": h, "archetype": "professional_editorial",
        "palette": pal, "portrait_layer": portrait_rect, "logo_layer": logo_rect,
        "secondary_logo_layer": None,
        "identity_pill": {
            "x": pill_box[0],
            "y": pill_box[1],
            "w": pill_box[2] - pill_box[0],
            "h": pill_box[3] - pill_box[1],
            "fill": pal["primary"],
            "border": pal["accent_gold"],
        } if has_identity else None,
        "text_layers": text_layers,
        "significance": blessing_text, "greeting": bp.greeting, "variation_seed": bp.variation_seed,
    }
    return final_canvas, clean_stage_rgb, editor_meta


# =====================================================================
# ARCHETYPE C: BUSINESS / CORPORATE / DISTRIBUTOR HERITAGE LAYOUT
# =====================================================================
def _compose_business_archetype(
    w: int,
    h: int,
    hero_rgba: Image.Image,
    portrait_rgba: Optional[Image.Image],
    logo_primary: Optional[Image.Image],
    logo_secondary: Optional[Image.Image],
    spec: PosterSpec,
    bp: PosterBlueprint,
) -> tuple[Image.Image, Image.Image, Dict[str, Any]]:
    pal = bp.palette
    gold = _hex_to_rgb(pal["accent_gold"], (198, 139, 27))
    sec_rgb = _hex_to_rgb(pal["secondary"], (19, 93, 56))
    is_tall = h > w * 1.25
    is_wide = w > h * 1.25

    stage = _create_parchment_canvas(w, h, pal["canvas_bg"], pal["canvas_warm"])

    # Radiant golden solar halo behind Left/Upper Hero Cultural Artwork
    if is_tall:
        hcx, hcy, diam = w // 2, int(h * 0.27), int(w * 0.56)
    elif is_wide:
        hcx, hcy, diam = int(w * 0.26), int(h * 0.45), int(h * 0.54)
    else:
        hcx, hcy, diam = int(w * 0.27), int(h * 0.43), int(min(w, h) * 0.48)

    halo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    hdraw = ImageDraw.Draw(halo)
    for mult, a in [(0.62, 36), (0.52, 65), (0.44, 95)]:
        hr = int(diam * mult)
        hdraw.ellipse((hcx - hr, hcy - hr, hcx + hr, hcy + hr), fill=(255, 206, 86, a))
    halo_b = halo.filter(ImageFilter.GaussianBlur(18))
    halo.close()
    stage.alpha_composite(halo_b)
    halo_b.close()

    hero_soft = _soft_radial_vignette(hero_rgba.resize((diam, diam), Image.Resampling.LANCZOS), inner_ratio=0.70)
    stage.alpha_composite(hero_soft, (hcx - diam // 2, hcy - diam // 2))
    hero_soft.close()

    # Lush marigold & mango-leaf toran across full top edge + hanging brass lamps + bottom corner clusters
    _draw_marigold_toran_and_lamps(stage)

    # Bottom clean corporate brand lockup band + lotus dividers
    sdraw = ImageDraw.Draw(stage)
    s = min(w, h) / 1080.0
    foot_top = int(h * 0.78)
    foot_bot = int(h * 0.945)
    f_pad = int(w * 0.11)
    sdraw.rounded_rectangle(
        (f_pad, foot_top, w - f_pad, foot_bot),
        radius=20,
        fill=(*_hex_to_rgb(pal["footer_bg"], (255, 253, 247)), 235),
        outline=(*gold, 210),
        width=2,
    )
    _draw_lotus_divider(sdraw, w // 2, int(h * 0.968), int(w * 0.14), gold)

    if not is_tall:
        _draw_lotus_divider(sdraw, hcx, int(h * 0.74), int(w * 0.10), gold)

    # Save clean stage for Step 8 Canva Editor BEFORE painting logos/portrait/text
    clean_stage_rgb = stage.convert("RGB")
    final_canvas = stage.copy()
    stage.close()

    # Composite Primary & Secondary Brand Logos (or optional portrait) cleanly in Footer Lockup
    logo1_rect: Optional[Dict[str, int]] = None
    logo2_rect: Optional[Dict[str, int]] = None
    portrait_rect: Optional[Dict[str, int]] = None

    foot_cy = (foot_top + foot_bot) // 2
    logo_max = int((foot_bot - foot_top) * 0.68)
    if logo_primary is not None:
        logo1_rect = _paste_logo_in_box(final_canvas, logo_primary, f_pad + int((w - 2 * f_pad) * 0.12), foot_cy, logo_max * 2, logo_max, framed=False)
    if logo_secondary is not None:
        logo2_rect = _paste_logo_in_box(final_canvas, logo_secondary, w - f_pad - int((w - 2 * f_pad) * 0.12), foot_cy, logo_max * 2, logo_max, framed=False)
    if portrait_rgba is not None:
        # Optional waist-up portrait placed cleanly beside the hero without covering brand logos
        p_cx = int(w * 0.87) if not is_tall else int(w * 0.82)
        portrait_rect = _paste_waist_up_portrait(final_canvas, portrait_rgba, p_cx, foot_top + 10, int(w * 0.24), int(h * 0.34))

    draw = ImageDraw.Draw(final_canvas)
    text_layers: List[Dict[str, Any]] = []

    # Left Theme Caption below Hero Illustration
    if not is_tall:
        l_cap = {
            "id": "theme_caption", "label": "Theme Caption", "text": bp.theme_caption,
            "x": max(24, hcx - int(w * 0.22)), "y": int(h * 0.695), "maxWidth": int(w * 0.44),
            "fontSize": int(21 * s), "color": pal["dark_text"], "fontVariant": "serif_bold", "align": "center", "maxLines": 1,
        }
        _draw_text_layer(draw, l_cap)
        text_layers.append(l_cap)

    # Right Typography Stack (Blessing -> Lotus -> Expressive Calligraphy Title -> Second Wish -> Lotus)
    if is_tall:
        rx, rw, ry = int(w * 0.08), int(w * 0.84), int(h * 0.44)
    else:
        rx, rw, ry = int(w * 0.51), int(w * (0.43 if not portrait_rect else 0.34)), int(h * 0.16)
    rcx = rx + rw // 2

    top_blessing = spec.significance_text.strip() or bp.significance
    l_tb = {
        "id": "significance", "label": "Top Blessing", "text": top_blessing,
        "x": rx, "y": ry, "maxWidth": rw, "fontSize": int(23 * s),
        "color": pal["dark_text"], "fontVariant": "serif_italic", "align": "center", "maxLines": 3,
    }
    ry += _draw_text_layer(draw, l_tb) + 14
    text_layers.append(l_tb)
    _draw_lotus_divider(draw, rcx, ry, int(rw * 0.28), gold)
    ry += 20

    l_hp = {
        "id": "headline_prefix", "label": "Festival Prefix", "text": bp.headline_prefix.title(),
        "x": rx, "y": ry, "maxWidth": rw, "fontSize": int(42 * s),
        "color": pal["dark_text"], "fontVariant": "serif_bold", "align": "center", "maxLines": 1,
    }
    ry += _draw_text_layer(draw, l_hp) + 2
    text_layers.append(l_hp)

    _, sc_sz = _fit_font_size(draw, bp.headline_main.title(), "script", int(96 * s), rw, min_size=40)
    l_ht = {
        "id": "headline", "label": "Calligraphy Title", "text": bp.headline_main.title(),
        "x": rx, "y": ry, "maxWidth": rw, "fontSize": sc_sz,
        "color": pal["headline"], "fontVariant": "script", "align": "center", "maxLines": 2, "shadow": True,
    }
    ry += _draw_text_layer(draw, l_ht) + 12
    text_layers.append(l_ht)
    _draw_lotus_divider(draw, rcx, ry, int(rw * 0.34), sec_rgb)
    ry += 20

    wish2 = spec.greeting_message.strip() or bp.secondary_wish
    l_w2 = {
        "id": "greeting", "label": "Family & Prosperity Wish", "text": wish2,
        "x": rx, "y": ry, "maxWidth": rw, "fontSize": int(22 * s),
        "color": pal["dark_text"], "fontVariant": "sans_reg", "align": "center", "maxLines": 3,
    }
    ry += _draw_text_layer(draw, l_w2) + 10
    text_layers.append(l_w2)

    clean_food = [f.strip() for f in spec.food_items if f.strip()]
    if clean_food and ry < foot_top - 42:
        l_fd = {
            "id": "food", "label": "Festive Feast / Hospitality", "text": "Festive Treats: " + " • ".join(clean_food[:3]),
            "x": rx, "y": ry, "maxWidth": rw, "fontSize": int(18 * s),
            "color": pal["headline"], "fontVariant": "sans_bold", "align": "center", "maxLines": 2,
        }
        _draw_text_layer(draw, l_fd)
        text_layers.append(l_fd)

    # Bottom Brand Lockup Text (Distributor/Company Name + Tagline + Contact)
    bx_left = f_pad + (int((w - 2 * f_pad) * 0.24) if logo1_rect else 28)
    bx_right = w - f_pad - (int((w - 2 * f_pad) * 0.24) if logo2_rect else 28)
    bw = max(220, bx_right - bx_left)
    by = foot_top + int((foot_bot - foot_top) * 0.16)

    brand_title = (spec.business_name.strip() or spec.person_name.strip() or "WARM FESTIVE GREETINGS").upper()
    _, b_sz = _fit_font_size(draw, brand_title, "display_bold", int(42 * s), bw, min_size=22)
    l_bn = {
        "id": "sender_name", "label": "Business / Brand Name", "text": brand_title,
        "x": bx_left, "y": by, "maxWidth": bw, "fontSize": b_sz,
        "color": pal["headline"], "fontVariant": "display_bold", "align": "center", "maxLines": 1,
    }
    by += _draw_text_layer(draw, l_bn) + 6
    text_layers.append(l_bn)

    sub_brand = "  |  ".join([x for x in [spec.designation.strip(), spec.credentials.strip(), spec.address.strip(), spec.phone.strip()] if x])
    if sub_brand:
        l_sb = {
            "id": "sender_role", "label": "Brand Tagline & Contact", "text": sub_brand.upper(),
            "x": bx_left, "y": by, "maxWidth": bw, "fontSize": int(18 * s),
            "color": pal["footer_text"], "fontVariant": "sans_bold", "align": "center", "maxLines": 1,
        }
        _draw_text_layer(draw, l_sb)
        text_layers.append(l_sb)

    editor_meta = {
        "width": w, "height": h, "archetype": "business_heritage",
        "palette": pal, "portrait_layer": portrait_rect, "logo_layer": logo1_rect,
        "secondary_logo_layer": logo2_rect, "text_layers": text_layers,
        "significance": top_blessing, "greeting": wish2, "variation_seed": bp.variation_seed,
    }
    return final_canvas, clean_stage_rgb, editor_meta


# =====================================================================
# UNIFIED ENTRYPOINT: ROUTES BY STEP 1 PORTFOLIO ARCHETYPE
# =====================================================================
def build_festival_poster(
    spec: PosterSpec,
    subject_image: Optional[Image.Image] = None,
    logo_image: Optional[Image.Image] = None,
    secondary_logo_image: Optional[Image.Image] = None,
    existing_background: Optional[Image.Image] = None,
    existing_blueprint: Optional[PosterBlueprint] = None,
) -> PosterBuildResult:
    """
    Commercial 3-Archetype Poster Builder:
      - Personal / Organization -> Archetype A (Leader Campaign with crest, sunburst & scalloped banner)
      - Professional            -> Archetype B (Editorial Specialist with identity pill & 4-col service footer)
      - Business                -> Archetype C (Corporate Heritage with marigold toran, lamps & dual logo lockup)
    """
    base_w, base_h = OUTPUT_DIMENSIONS.get(spec.output_format, (1080, 1080))
    if spec.plan_tier == "free":
        w, h = min(base_w, int(base_w * 0.85)), min(base_h, int(base_h * 0.85))
        dpi, flux_steps = 96, 4
    elif spec.plan_tier == "basic":
        w, h = base_w, base_h
        dpi, flux_steps = 150, 5
    else:
        w, h = base_w, base_h
        dpi = 300 if spec.output_format == "print_banner" else 150
        flux_steps = 6

    has_food = bool([f for f in spec.food_items if f.strip()])
    resolved_event = spec.festival_name.strip() or "Festive Celebration"

    if existing_blueprint is not None:
        bp = existing_blueprint
    else:
        bp = direct_poster_blueprint(
            festival_name=resolved_event,
            date_period=spec.date_period,
            region=spec.region,
            visual_theme=spec.visual_theme,
            profile_type=spec.profile_type,
            plan_tier=spec.plan_tier,
            style=spec.style,
            output_format=spec.output_format,
            has_food=has_food,
            person_name=spec.person_name,
            business_name=spec.business_name,
            family_members=spec.family_members,
            custom_greeting=spec.greeting_message,
            variation_seed=spec.variation_seed,
            use_remote_director=spec.use_remote_backdrop,
        )

    # Synthesize strictly uninhabited (ZERO humans!) cultural artwork via FLUX
    if existing_background is not None:
        hero_art = existing_background.convert("RGBA")
    elif spec.use_remote_backdrop:
        try:
            hero_art = render_festive_backdrop(bp.image_prompt, steps=flux_steps)
        except Exception as exc:
            logger.warning("Using local festive artwork fallback: %s", exc)
            hero_art = create_local_backdrop(spec.style, size=(1024, 1024))
    else:
        hero_art = create_local_backdrop(spec.style, size=(1024, 1024))

    # Prepare waist-up portrait cutout (downscaled <= 1024px)
    cutout_res: Optional[CutoutResult] = None
    portrait_rgba: Optional[Image.Image] = None
    if subject_image is not None:
        safe_sub = normalize_and_downscale(subject_image)
        if spec.remove_background:
            cutout_res = cutout_processor.extract_subject(safe_sub)
            p_src = cutout_res.cropped_portrait
        else:
            p_src = safe_sub.convert("RGBA")
        safe_sub.close()
        portrait_rgba = harmonize_portrait(p_src, _hex_to_rgb(bp.palette.get("accent_gold", "#FFD166")), warmth_boost=0.25)
        if cutout_res is None:
            p_src.close()

    # Route to the exact commercial Archetype Engine
    if bp.archetype == "professional_editorial":
        final_rgba, clean_stage_rgb, editor_layers = _compose_professional_archetype(
            w, h, hero_art, portrait_rgba, logo_image, spec, bp
        )
    elif bp.archetype == "business_heritage":
        final_rgba, clean_stage_rgb, editor_layers = _compose_business_archetype(
            w, h, hero_art, portrait_rgba, logo_image, secondary_logo_image, spec, bp
        )
    else:
        final_rgba, clean_stage_rgb, editor_layers = _compose_leader_archetype(
            w, h, hero_art, portrait_rgba, logo_image, spec, bp
        )

    if spec.plan_tier == "free":
        _apply_free_watermark(final_rgba)

    final_rgb = final_rgba.convert("RGB")
    hero_rgb = hero_art.convert("RGB")
    final_rgba.close()
    hero_art.close()
    if portrait_rgba is not None:
        portrait_rgba.close()
    gc.collect()

    return PosterBuildResult(
        poster_rgb=final_rgb,
        clean_stage_rgb=clean_stage_rgb,
        cutout=cutout_res,
        blueprint=bp,
        editor_layers=editor_layers,
        dpi=dpi,
        hero_rgb=hero_rgb,
    )
