from __future__ import annotations

import gc
import math
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Optional

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from app.data.festivals import FestivalItem, get_festival, get_greeting_text
from app.engine.cutout import CutoutResult, cutout_processor, normalize_and_downscale
from app.engine.harmonizer import harmonize_portrait
from app.engine.style_engines import (
    render_campaign_square,
    render_editorial_portrait,
    render_heritage_banner,
)

AspectRatio = Literal["9:16", "4:5", "1:1", "16:9"]
PosterStyle = Literal[
    "campaign_square",
    "editorial_portrait",
    "heritage_banner",
    "traditional",
    "modern",
    "premium",
]
PortraitMode = Literal["cutout", "oval_frame", "medallion"]

ASPECT_DIMENSIONS: dict[str, tuple[int, int]] = {
    "9:16": (1080, 1920),
    "4:5": (1080, 1350),
    "1:1": (1080, 1080),
    "16:9": (1920, 1080),
}

ASSETS_TEMPLATES_DIR = Path(__file__).resolve().parents[2] / "assets" / "templates"


@dataclass
class PosterRequestOptions:
    festival_id: str = "bathukamma"
    language: str = "en"
    tone: str = "warm"
    style: PosterStyle = "campaign_square"
    aspect_ratio: AspectRatio = "1:1"
    portrait_mode: PortraitMode = "cutout"
    sender_name: str = ""
    sender_title: str = ""
    custom_message: str = ""
    remove_background: bool = True


@dataclass
class PosterRenderOutput:
    poster_rgb: Image.Image
    cutout: Optional[CutoutResult]
    resolved_title: str
    resolved_subtitle: str
    resolved_greeting: str


def _load_font(size: int, indic: bool = False, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates: list[str]
    if indic:
        candidates = [
            "C:/Windows/Fonts/Nirmala.ttc",
            "C:/Windows/Fonts/NirmalaB.ttf",
            "C:/Windows/Fonts/arial.ttf",
            "/usr/share/fonts/truetype/noto/NotoSansTelugu-Bold.ttf",
        ]
    else:
        candidates = [
            "C:/Windows/Fonts/georgiab.ttf" if bold else "C:/Windows/Fonts/georgia.ttf",
            "C:/Windows/Fonts/timesbd.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
        ]
    for path in candidates:
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _create_gradient_bg(width: int, height: int, top_rgb: tuple[int, int, int], bottom_rgb: tuple[int, int, int]) -> Image.Image:
    y = np.linspace(0.0, 1.0, height, dtype=np.float32)[:, None, None]
    top = np.array(top_rgb, dtype=np.float32)[None, None, :]
    bot = np.array(bottom_rgb, dtype=np.float32)[None, None, :]
    grad = np.clip(top * (1.0 - y) + bot * y, 0, 255).astype(np.uint8)
    grad = np.broadcast_to(grad, (height, width, 3)).copy()
    return Image.fromarray(grad, mode="RGB").convert("RGBA")


def _draw_bokeh_and_sparks(canvas: Image.Image, gold: tuple[int, int, int], seed: int = 42) -> None:
    w, h = canvas.size
    rng = np.random.default_rng(seed)
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Soft bokeh orbs
    for _ in range(28):
        cx = int(rng.integers(0, w))
        cy = int(rng.integers(int(h * 0.12), int(h * 0.85)))
        r = int(rng.integers(14, 54))
        alpha = int(rng.integers(18, 52))
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(gold[0], gold[1], gold[2], alpha))

    overlay = overlay.filter(ImageFilter.GaussianBlur(8))
    canvas.alpha_composite(overlay)

    # Crisp golden sparkles
    sparks = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(sparks)
    for _ in range(45):
        cx = int(rng.integers(20, w - 20))
        cy = int(rng.integers(int(h * 0.10), int(h * 0.88)))
        r = int(rng.integers(2, 5))
        sdraw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(255, 240, 175, 190))
    canvas.alpha_composite(sparks)


def _draw_marigold_toran(canvas: Image.Image) -> None:
    """Draws an auspicious Indian marigold flower & mango leaf garland along the top border."""
    w, h = canvas.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    marigold_orange = (242, 126, 16, 255)
    marigold_yellow = (255, 198, 28, 255)
    leaf_green = (38, 124, 46, 255)
    leaf_light = (64, 158, 60, 255)

    # Draw 3 scalloped arcs across width
    num_arches = 3
    arch_w = w / num_arches
    top_y = int(h * 0.015)
    sag = int(h * 0.055)

    for a in range(num_arches):
        x0 = a * arch_w
        steps = 16
        for i in range(steps + 1):
            t = i / steps
            px = x0 + t * arch_w
            py = top_y + math.sin(t * math.pi) * sag

            # Hanging mango leaf behind every second marigold
            if i % 2 == 1 and 1 < i < steps - 1:
                leaf_h = int(w * 0.042)
                leaf_w = int(w * 0.014)
                draw.polygon(
                    [(px, py + 4), (px - leaf_w, py + leaf_h * 0.55), (px, py + leaf_h), (px + leaf_w, py + leaf_h * 0.55)],
                    fill=leaf_green if i % 4 == 1 else leaf_light,
                )

            r = int(w * 0.018)
            color = marigold_orange if i % 2 == 0 else marigold_yellow
            draw.ellipse((px - r, py - r, px + r, py + r), fill=color, outline=(180, 75, 8, 200), width=1)
            # Inner petal highlight
            ir = max(3, r // 2)
            draw.ellipse((px - ir, py - ir, px + ir, py + ir), fill=(255, 224, 96, 180))

    # Hanging side tassels
    for side_x in (int(w * 0.045), int(w * 0.955)):
        for k in range(6):
            ty = top_y + k * int(w * 0.032)
            r = int(w * 0.014)
            color = marigold_orange if k % 2 == 0 else marigold_yellow
            draw.ellipse((side_x - r, ty - r, side_x + r, ty + r), fill=color)

    canvas.alpha_composite(overlay)


def _draw_decorative_diyas(canvas: Image.Image) -> None:
    """Draws warm glowing traditional clay diyas flanking the lower scene."""
    w, h = canvas.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    diya_y = int(h * 0.80)
    for dx in (int(w * 0.14), int(w * 0.86)):
        # Warm halo glow
        halo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        hdraw = ImageDraw.Draw(halo)
        hr = int(w * 0.085)
        hdraw.ellipse((dx - hr, diya_y - hr - 18, dx + hr, diya_y + hr - 18), fill=(255, 195, 70, 95))
        halo = halo.filter(ImageFilter.GaussianBlur(22))
        canvas.alpha_composite(halo)

        # Clay bowl
        bw = int(w * 0.068)
        bh = int(w * 0.032)
        draw.pieslice((dx - bw, diya_y - bh, dx + bw, diya_y + bh), start=0, end=180, fill=(176, 82, 34, 255), outline=(255, 205, 96, 255), width=2)
        draw.ellipse((dx - bw, diya_y - int(bh * 0.35), dx + bw, diya_y + int(bh * 0.35)), fill=(225, 130, 42, 255))

        # Flame
        fh = int(w * 0.052)
        fw = int(w * 0.017)
        draw.polygon(
            [(dx, diya_y - fh), (dx - fw, diya_y - 10), (dx, diya_y), (dx + fw, diya_y - 10)],
            fill=(255, 215, 70, 255),
        )
        draw.polygon(
            [(dx, diya_y - int(fh * 0.65)), (dx - fw // 2, diya_y - 8), (dx, diya_y - 2), (dx + fw // 2, diya_y - 8)],
            fill=(255, 252, 220, 255),
        )

    canvas.alpha_composite(overlay)


def _draw_royal_border(canvas: Image.Image, gold: tuple[int, int, int]) -> None:
    w, h = canvas.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    m = int(w * 0.028)
    draw.rounded_rectangle((m, m, w - m, h - m), radius=24, outline=(gold[0], gold[1], gold[2], 185), width=3)
    draw.rounded_rectangle((m + 9, m + 9, w - m - 9, h - m - 9), radius=18, outline=(gold[0], gold[1], gold[2], 95), width=1)
    canvas.alpha_composite(overlay)


def _draw_mandala_halo(canvas: Image.Image, cx: int, cy: int, radius: int, gold: tuple[int, int, int]) -> None:
    """Draws a subtle ornamental mandala sunburst behind the subject."""
    w, h = canvas.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)

    # Soft radial aura
    for step in range(4, 0, -1):
        r = int(radius * (0.65 + step * 0.14))
        alpha = int(14 * (5 - step))
        draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(gold[0], gold[1], gold[2], alpha))

    # Concentric mandala rings & petals
    draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius), outline=(gold[0], gold[1], gold[2], 95), width=2)
    inner_r = int(radius * 0.86)
    draw.ellipse((cx - inner_r, cy - inner_r, cx + inner_r, cy + inner_r), outline=(gold[0], gold[1], gold[2], 70), width=1)

    num_petals = 24
    for i in range(num_petals):
        angle = 2.0 * math.pi * i / num_petals
        px = cx + int(math.cos(angle) * radius * 0.93)
        py = cy + int(math.sin(angle) * radius * 0.93)
        pr = max(5, radius // 22)
        draw.ellipse((px - pr, py - pr, px + pr, py + pr), outline=(gold[0], gold[1], gold[2], 115), width=2)

    canvas.alpha_composite(layer)


def _draw_text_centered(
    draw: ImageDraw.ImageDraw,
    text: str,
    cx: int,
    y: int,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: tuple[int, int, int, int],
    shadow: tuple[int, int, int, int] = (20, 8, 28, 210),
) -> int:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw = bbox[2] - bbox[0]
    th = bbox[3] - bbox[1]
    tx = cx - tw // 2
    draw.text((tx + 3, y + 3), text, font=font, fill=shadow)
    draw.text((tx, y), text, font=font, fill=fill)
    return th


def _compose_oval_frame_portrait(
    canvas: Image.Image,
    portrait_rgba: Image.Image,
    cx: int,
    cy: int,
    rx: int,
    ry: int,
    gold: tuple[int, int, int],
) -> None:
    target_w, target_h = rx * 2, ry * 2

    # Crop portrait to oval aspect ratio centered horizontally & slightly upper-focused for faces
    pw, ph = portrait_rgba.size
    target_ratio = target_w / float(target_h)
    src_ratio = pw / float(ph)
    if src_ratio > target_ratio:
        new_w = int(ph * target_ratio)
        left = (pw - new_w) // 2
        crop_box = (left, 0, left + new_w, ph)
    else:
        new_h = int(pw / target_ratio)
        top = max(0, int((ph - new_h) * 0.2))
        crop_box = (0, top, pw, min(ph, top + new_h))

    fitted = portrait_rgba.crop(crop_box).resize((target_w, target_h), Image.Resampling.LANCZOS)

    # Soft backing inside frame so transparent cutout regions show royal velvet backdrop
    backing = Image.new("RGBA", (target_w, target_h), (28, 16, 54, 255))
    backing.alpha_composite(fitted)

    # Anti-aliased oval mask
    scale = 4
    mask_hi = Image.new("L", (target_w * scale, target_h * scale), 0)
    ImageDraw.Draw(mask_hi).ellipse((0, 0, target_w * scale, target_h * scale), fill=255)
    mask = mask_hi.resize((target_w, target_h), Image.Resampling.LANCZOS)

    # Ornate golden double ring + pearls
    frame_pad = 34
    fw, fh = target_w + frame_pad * 2, target_h + frame_pad * 2
    frame = Image.new("RGBA", (fw, fh), (0, 0, 0, 0))
    fdraw = ImageDraw.Draw(frame)

    # Outer glow
    glow = Image.new("RGBA", (fw + 40, fh + 40), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((20, 20, fw + 20, fh + 20), fill=(gold[0], gold[1], gold[2], 105))
    glow = glow.filter(ImageFilter.GaussianBlur(16))
    canvas.alpha_composite(glow, (cx - rx - frame_pad - 20, cy - ry - frame_pad - 20))

    # Metallic concentric rings
    fdraw.ellipse((4, 4, fw - 4, fh - 4), fill=(158, 110, 26, 255), outline=(255, 232, 130, 255), width=4)
    fdraw.ellipse((14, 14, fw - 14, fh - 14), outline=(255, 215, 95, 255), width=5)
    fdraw.ellipse((frame_pad - 4, frame_pad - 4, fw - frame_pad + 4, fh - frame_pad + 4), outline=(120, 78, 16, 255), width=4)

    # Golden pearls around oval perimeter
    num_pearls = 44
    prx = rx + frame_pad // 2
    pry = ry + frame_pad // 2
    fcx, fcy = fw // 2, fh // 2
    for i in range(num_pearls):
        ang = 2.0 * math.pi * i / num_pearls
        px = fcx + prx * math.cos(ang)
        py = fcy + pry * math.sin(ang)
        fdraw.ellipse((px - 5, py - 5, px + 5, py + 5), fill=(255, 238, 150, 255), outline=(145, 95, 20, 255), width=1)

    canvas.alpha_composite(frame, (cx - rx - frame_pad, cy - ry - frame_pad))
    canvas.paste(backing, (cx - rx, cy - ry), mask=mask)


def _compose_cutout_portrait(
    canvas: Image.Image,
    cutout_rgba: Image.Image,
    cx: int,
    bottom_y: int,
    max_w: int,
    max_h: int,
    gold: tuple[int, int, int],
) -> None:
    """Places the transparent person cutout seamlessly into the festive scene."""
    cw, ch = cutout_rgba.size
    scale = min(max_w / float(cw), max_h / float(ch))
    new_w = max(1, int(cw * scale))
    new_h = max(1, int(ch * scale))
    resized = cutout_rgba.resize((new_w, new_h), Image.Resampling.LANCZOS)

    # Soft bottom fade on the last 12% of the portrait so torso blends cleanly above the ribbon
    arr = np.array(resized, dtype=np.uint8)
    fade_rows = max(12, int(new_h * 0.14))
    ramp = np.linspace(1.0, 0.0, fade_rows, dtype=np.float32)[:, None]
    arr[new_h - fade_rows :, :, 3] = (arr[new_h - fade_rows :, :, 3].astype(np.float32) * ramp).astype(np.uint8)
    faded = Image.fromarray(arr, mode="RGBA")

    # Warm festive rim backlight behind the cutout silhouette
    alpha_channel = faded.split()[3]
    rim = Image.new("RGBA", (new_w + 40, new_h + 40), (0, 0, 0, 0))
    gold_fill = Image.new("RGBA", (new_w, new_h), (gold[0], gold[1], gold[2], 145))
    rim.paste(gold_fill, (20, 20), mask=alpha_channel)
    rim = rim.filter(ImageFilter.GaussianBlur(14))

    paste_x = cx - new_w // 2
    paste_y = bottom_y - new_h
    canvas.alpha_composite(rim, (paste_x - 20, paste_y - 20))
    canvas.alpha_composite(faded, (paste_x, paste_y))


def _draw_footer_ribbon(
    canvas: Image.Image,
    greeting: str,
    sender_name: str,
    festival: FestivalItem,
) -> None:
    w, h = canvas.size
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    ribbon_top = int(h * 0.84)
    ribbon_bottom = int(h * 0.962)
    margin_x = int(w * 0.06)
    rb = festival.palette.ribbon_bg
    gold = festival.palette.accent_gold

    # Ribbon banner with double gold border
    draw.rounded_rectangle(
        (margin_x, ribbon_top, w - margin_x, ribbon_bottom),
        radius=20,
        fill=(rb[0], rb[1], rb[2], 238),
        outline=(gold[0], gold[1], gold[2], 255),
        width=4,
    )
    draw.rounded_rectangle(
        (margin_x + 8, ribbon_top + 8, w - margin_x - 8, ribbon_bottom - 8),
        radius=14,
        outline=(gold[0], gold[1], gold[2], 145),
        width=2,
    )

    is_indic = any(ord(ch) > 127 for ch in greeting)
    msg_font_size = int(w * (0.031 if is_indic else 0.032))
    msg_font = _load_font(msg_font_size, indic=is_indic, bold=True)

    wrapped = textwrap.wrap(greeting, width=38 if not is_indic else 30)[:2]
    total_text_h = len(wrapped) * int(msg_font_size * 1.35)
    sender_h = int(w * 0.034) if sender_name.strip() else 0
    box_h = ribbon_bottom - ribbon_top
    cur_y = ribbon_top + max(14, (box_h - total_text_h - sender_h) // 2)

    for line in wrapped:
        _draw_text_centered(draw, line, w // 2, cur_y, msg_font, fill=(255, 240, 190, 255))
        cur_y += int(msg_font_size * 1.32)

    if sender_name.strip():
        sender_font = _load_font(int(w * 0.028), indic=any(ord(c) > 127 for c in sender_name), bold=True)
        _draw_text_centered(
            draw,
            f"— Warm Wishes from {sender_name.strip()} —",
            w // 2,
            cur_y + 4,
            sender_font,
            fill=(gold[0], gold[1], gold[2], 255),
        )

    canvas.alpha_composite(overlay)


def render_poster(
    subject_image: Optional[Image.Image],
    options: PosterRequestOptions,
) -> PosterRenderOutput:
    """
    Composes a finished greeting poster with optional portrait background removal,
    warm color harmonization, and festive typography.
    """
    festival = get_festival(options.festival_id)
    width, height = ASPECT_DIMENSIONS.get(options.aspect_ratio, (1080, 1920))
    gold = festival.palette.accent_gold

    resolved_title = festival.name
    if options.language == "te":
        resolved_subtitle = festival.native_title_te
    elif options.language == "hi":
        resolved_subtitle = festival.native_title_hi
    else:
        resolved_subtitle = festival.native_title_te

    resolved_greeting = (
        options.custom_message.strip()
        if options.custom_message.strip()
        else get_greeting_text(festival.id, options.language, options.tone)
    )

    cutout_res: Optional[CutoutResult] = None
    processed_portrait: Optional[Image.Image] = None
    safe_subject: Optional[Image.Image] = None
    if subject_image is not None:
        safe_subject = normalize_and_downscale(subject_image)
        if options.remove_background:
            cutout_res = cutout_processor.extract_subject(safe_subject)
            portrait_src = cutout_res.cropped_portrait if options.portrait_mode == "cutout" else safe_subject.convert("RGBA")
        else:
            portrait_src = safe_subject.convert("RGBA")

        processed_portrait = harmonize_portrait(
            portrait_src,
            dominant_rgb=festival.palette.dominant_mood,
            warmth_boost=1.0,
        )

    cutout_for_styles = cutout_res.cropped_portrait if cutout_res is not None else (
        safe_subject.convert("RGBA") if safe_subject is not None else None
    )
    if options.style == "campaign_square":
        img_rgb = render_campaign_square(
            festival=festival,
            cutout_rgba=cutout_for_styles,
            sender_name=options.sender_name or "Akshara Reddy",
            sender_title=options.sender_title or f"{festival.region} Community Wishes",
            custom_quote=options.custom_message,
        )
        return PosterRenderOutput(
            poster_rgb=img_rgb,
            cutout=cutout_res,
            resolved_title=resolved_title,
            resolved_subtitle=resolved_subtitle,
            resolved_greeting=options.custom_message.strip() or festival.campaign_quote or resolved_greeting,
        )

    if options.style == "editorial_portrait":
        img_rgb = render_editorial_portrait(
            festival=festival,
            cutout_rgba=cutout_for_styles,
            sender_name=options.sender_name or "Akshara Reddy",
            sender_title=options.sender_title or "Creative Designer",
            custom_quote=options.custom_message,
        )
        return PosterRenderOutput(
            poster_rgb=img_rgb,
            cutout=cutout_res,
            resolved_title=resolved_title,
            resolved_subtitle=resolved_subtitle,
            resolved_greeting=options.custom_message.strip() or festival.editorial_quote or resolved_greeting,
        )

    if options.style == "heritage_banner":
        img_rgb = render_heritage_banner(
            festival=festival,
            subject_rgba=subject_image.convert("RGBA") if subject_image is not None else None,
            enterprise_name=options.sender_name or "AKSHARA CREATIVE STUDIO",
            enterprise_tagline=options.sender_title or f"{festival.region.upper()} HERITAGE & GREETINGS",
            custom_wish=options.custom_message,
        )
        return PosterRenderOutput(
            poster_rgb=img_rgb,
            cutout=cutout_res,
            resolved_title=resolved_title,
            resolved_subtitle=resolved_subtitle,
            resolved_greeting=options.custom_message.strip() or festival.heritage_top_wish or resolved_greeting,
        )

    use_premium_backdrop = (
        options.style == "premium"
        and options.aspect_ratio == "9:16"
        and festival.backdrop_file is not None
        and (ASSETS_TEMPLATES_DIR / festival.backdrop_file).exists()
    )

    if use_premium_backdrop:
        backdrop_path = ASSETS_TEMPLATES_DIR / festival.backdrop_file  # type: ignore[operator]
        canvas = Image.open(backdrop_path).convert("RGBA").resize((width, height), Image.Resampling.LANCZOS)

        if processed_portrait is not None:
            if festival.backdrop_file == "festive_oval_frame.jpg":
                cx = int(width * 0.50)
                cy = int(height * 0.535)
                rx = int(width * 0.252)
                ry = int(height * 0.185)
                if options.portrait_mode == "cutout" and cutout_res is not None:
                    cutout_h = harmonize_portrait(cutout_res.cropped_portrait, festival.palette.dominant_mood)
                    _compose_cutout_portrait(canvas, cutout_h, cx, cy + ry - 8, int(rx * 1.95), int(ry * 1.92), gold)
                else:
                    _compose_oval_frame_portrait(canvas, processed_portrait, cx, cy, rx, ry, gold)
            else:
                if options.portrait_mode == "cutout" and cutout_res is not None:
                    cutout_h = harmonize_portrait(cutout_res.cropped_portrait, festival.palette.dominant_mood)
                    _compose_cutout_portrait(
                        canvas,
                        cutout_h,
                        cx=int(width * 0.77),
                        bottom_y=int(height * 0.875),
                        max_w=int(width * 0.44),
                        max_h=int(height * 0.36),
                        gold=gold,
                    )
                else:
                    med_r = int(width * 0.145)
                    _compose_oval_frame_portrait(
                        canvas,
                        processed_portrait,
                        cx=int(width * 0.80),
                        cy=int(height * 0.785),
                        rx=med_r,
                        ry=med_r,
                        gold=gold,
                    )

        if options.sender_name.strip():
            badge_overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
            bdraw = ImageDraw.Draw(badge_overlay)
            sfont = _load_font(int(width * 0.030), indic=any(ord(c) > 127 for c in options.sender_name), bold=True)
            label = f"Warm Wishes from {options.sender_name.strip()}"
            bbox = bdraw.textbbox((0, 0), label, font=sfont)
            tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
            bx1 = (width - tw) // 2 - 26
            by1 = int(height * 0.942) - th // 2 - 10
            bx2 = (width + tw) // 2 + 26
            by2 = int(height * 0.942) + th // 2 + 10
            bdraw.rounded_rectangle((bx1, by1, bx2, by2), radius=18, fill=(130, 18, 32, 235), outline=(gold[0], gold[1], gold[2], 255), width=2)
            _draw_text_centered(bdraw, label, width // 2, by1 + 8, sfont, fill=(255, 240, 185, 255))
            canvas.alpha_composite(badge_overlay)

        return PosterRenderOutput(
            poster_rgb=canvas.convert("RGB"),
            cutout=cutout_res,
            resolved_title=resolved_title,
            resolved_subtitle=resolved_subtitle,
            resolved_greeting=resolved_greeting,
        )

    canvas = _create_gradient_bg(width, height, festival.palette.bg_top, festival.palette.bg_bottom)
    _draw_bokeh_and_sparks(canvas, gold, seed=abs(hash(festival.id)) % 10000)

    if options.style in ("traditional", "premium"):
        _draw_royal_border(canvas, gold)
        _draw_marigold_toran(canvas)
        _draw_decorative_diyas(canvas)

    text_overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    tdraw = ImageDraw.Draw(text_overlay)

    title_y = int(height * (0.115 if options.style != "modern" else 0.08))
    title_font = _load_font(int(width * 0.078), indic=False, bold=True)
    title_h = _draw_text_centered(tdraw, resolved_title, width // 2, title_y, title_font, fill=(gold[0], gold[1], gold[2], 255))

    sub_font = _load_font(int(width * 0.044), indic=True, bold=True)
    _draw_text_centered(
        tdraw,
        resolved_subtitle,
        width // 2,
        title_y + title_h + int(height * 0.018),
        sub_font,
        fill=(255, 238, 195, 255),
    )
    canvas.alpha_composite(text_overlay)

    center_y = int(height * 0.54)
    halo_radius = int(min(width, height) * 0.32)

    if processed_portrait is not None and options.portrait_mode == "cutout":
        cw, ch = processed_portrait.size
        max_w = int(width * 0.88)
        max_h = int(height * 0.56)
        scale = min(max_w / float(cw), max_h / float(ch))
        est_h = int(ch * scale)
        bottom_y = min(int(height * 0.835), int(height * 0.57 + est_h * 0.52))
        halo_cy = bottom_y - int(est_h * 0.55)
        _draw_mandala_halo(canvas, width // 2, halo_cy, halo_radius, gold)
        _compose_cutout_portrait(
            canvas,
            processed_portrait,
            cx=width // 2,
            bottom_y=bottom_y,
            max_w=max_w,
            max_h=max_h,
            gold=gold,
        )
    else:
        _draw_mandala_halo(canvas, width // 2, center_y, halo_radius, gold)
        if processed_portrait is not None:
            if options.portrait_mode == "medallion":
                r = int(min(width, height) * 0.24)
                _compose_oval_frame_portrait(canvas, processed_portrait, width // 2, center_y, r, r, gold)
            else:
                rx = int(width * 0.29)
                ry = int(height * (0.21 if options.aspect_ratio == "9:16" else 0.25))
                _compose_oval_frame_portrait(canvas, processed_portrait, width // 2, center_y, rx, ry, gold)

    _draw_footer_ribbon(canvas, resolved_greeting, options.sender_name, festival)

    final_rgb = canvas.convert("RGB")
    canvas.close()
    if safe_subject is not None:
        safe_subject.close()
    if processed_portrait is not None:
        processed_portrait.close()
    gc.collect()

    return PosterRenderOutput(
        poster_rgb=final_rgb,
        cutout=cutout_res,
        resolved_title=resolved_title,
        resolved_subtitle=resolved_subtitle,
        resolved_greeting=resolved_greeting,
    )
