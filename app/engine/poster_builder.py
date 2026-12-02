from __future__ import annotations

import gc
import logging
from dataclasses import dataclass, field
from typing import List, Literal, Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from app.engine.backdrop_service import (
    build_scene_description,
    create_local_backdrop,
    render_festive_backdrop,
)
from app.engine.cutout import CutoutResult, cutout_processor, normalize_and_downscale
from app.engine.harmonizer import harmonize_portrait

logger = logging.getLogger(__name__)

ProfileType = Literal["personal", "professional", "business", "organization"]
PlanTier = Literal["free", "basic", "pro"]
WorkflowStyle = Literal["traditional", "modern", "premium"]
OutputFormat = Literal["post_square", "status_story", "editorial_card", "print_banner"]

OUTPUT_DIMENSIONS: dict[str, tuple[int, int]] = {
    "post_square": (1080, 1080),
    "status_story": (1080, 1920),
    "editorial_card": (1080, 1350),
    "print_banner": (2400, 1350),
}


@dataclass
class PosterSpec:
    profile_type: ProfileType = "personal"
    plan_tier: PlanTier = "pro"
    event_id: str = ""
    festival_name: str = "Happy Sankranti"
    visual_theme: str = ""
    greeting_message: str = "May this auspicious occasion bring health, prosperity, and joy to your home."
    person_name: str = ""
    designation: str = ""
    business_name: str = ""
    phone: str = ""
    email: str = ""
    address: str = ""
    social_media: str = ""
    family_members: List[str] = field(default_factory=list)
    food_items: List[str] = field(default_factory=list)
    style: WorkflowStyle = "traditional"
    output_format: OutputFormat = "post_square"
    remove_background: bool = True
    use_remote_backdrop: bool = True
    detail_steps: int = 4


@dataclass
class PosterBuildResult:
    poster_rgb: Image.Image
    background_rgba: Image.Image
    cutout: Optional[CutoutResult]
    dpi: int


def load_font(size: int, bold: bool = False, serif: bool = False, script: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    if script:
        candidates = ["C:/Windows/Fonts/MTCORSVA.TTF", "C:/Windows/Fonts/BRUSHSCI.TTF", "C:/Windows/Fonts/georgiai.ttf"]
    elif serif:
        candidates = (
            ["C:/Windows/Fonts/georgiab.ttf", "C:/Windows/Fonts/GARABD.TTF", "C:/Windows/Fonts/timesbd.ttf"]
            if bold
            else ["C:/Windows/Fonts/georgia.ttf", "C:/Windows/Fonts/GARA.TTF", "C:/Windows/Fonts/times.ttf"]
        )
    else:
        candidates = (
            ["C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/calibrib.ttf"]
            if bold
            else ["C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/calibri.ttf"]
        )
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def draw_wrapped_text(
    draw: ImageDraw.ImageDraw,
    text: str,
    x: int,
    y: int,
    max_width: int,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    fill: str | Tuple[int, int, int, int],
    max_lines: Optional[int] = None,
) -> int:
    words = text.split()
    lines: List[str] = []
    current = ""
    for word in words:
        test = f"{current} {word}".strip()
        if draw.textlength(test, font=font) <= max_width:
            current = test
        else:
            if current:
                lines.append(current)
            current = word
    if current:
        lines.append(current)

    if max_lines is not None:
        lines = lines[:max_lines]

    line_height = int(font.size * 1.32) if hasattr(font, "size") else 24
    for line in lines:
        draw.text((x, y), line, font=font, fill=fill)
        y += line_height
    return y


def _fit_cover_resize(img: Image.Image, target_w: int, target_h: int) -> Image.Image:
    sw, sh = img.size
    target_ratio = target_w / float(target_h)
    src_ratio = sw / float(sh)
    if src_ratio > target_ratio:
        new_w = int(sh * target_ratio)
        left = (sw - new_w) // 2
        cropped = img.crop((left, 0, left + new_w, sh))
    else:
        new_h = int(sw / target_ratio)
        top = (sh - new_h) // 2
        cropped = img.crop((0, top, sw, top + new_h))
    return cropped.resize((target_w, target_h), Image.Resampling.LANCZOS).convert("RGBA")


def _paste_portrait_cutout(
    canvas: Image.Image,
    portrait_rgba: Image.Image,
    x_center: int,
    bottom_y: int,
    max_w: int,
    max_h: int,
    glow_color: Tuple[int, int, int] = (255, 206, 95),
) -> None:
    pw, ph = portrait_rgba.size
    scale = min(max_w / float(pw), max_h / float(ph))
    tw, th = max(1, int(pw * scale)), max(1, int(ph * scale))
    resized = portrait_rgba.resize((tw, th), Image.Resampling.LANCZOS)

    arr = np.array(resized, dtype=np.uint8)
    fade_h = max(8, int(th * 0.08))
    ramp = np.linspace(1.0, 0.0, fade_h, dtype=np.float32)[:, None]
    arr[th - fade_h :, :, 3] = (arr[th - fade_h :, :, 3].astype(np.float32) * ramp).astype(np.uint8)
    resized = Image.fromarray(arr, mode="RGBA")

    alpha_ch = resized.split()[3]
    halo = Image.new("RGBA", (tw + 36, th + 36), (0, 0, 0, 0))
    fill_img = Image.new("RGBA", (tw, th), (*glow_color, 115))
    halo.paste(fill_img, (18, 18), mask=alpha_ch)
    halo = halo.filter(ImageFilter.GaussianBlur(14))

    px = max(0, min(canvas.width - tw, x_center - tw // 2))
    py = max(0, bottom_y - th)
    canvas.alpha_composite(halo, (max(0, px - 18), max(0, py - 18)))
    canvas.alpha_composite(resized, (px, py))


def _paste_logo_badge(canvas: Image.Image, logo_img: Image.Image, right_x: int, top_y: int, max_size: int) -> None:
    lw, lh = logo_img.size
    scale = min(max_size / float(lw), max_size / float(lh))
    nw, nh = max(1, int(lw * scale)), max(1, int(lh * scale))
    resized = logo_img.convert("RGBA").resize((nw, nh), Image.Resampling.LANCZOS)

    pad = 14
    bw, bh = nw + pad * 2, nh + pad * 2
    badge = Image.new("RGBA", (bw, bh), (0, 0, 0, 0))
    ImageDraw.Draw(badge).rounded_rectangle(
        (0, 0, bw - 1, bh - 1),
        radius=18,
        fill=(255, 252, 245, 232),
        outline=(255, 205, 88, 240),
        width=3,
    )
    badge.alpha_composite(resized, (pad, pad))
    canvas.alpha_composite(badge, (right_x - bw, top_y))


def _apply_free_watermark(canvas: Image.Image) -> None:
    w, h = canvas.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    font = load_font(max(18, int(min(w, h) * 0.020)), bold=True)
    text = "Created with FestivePoster Studio"
    tw = draw.textlength(text, font=font)
    px = w - int(tw) - 28
    py = h - int(font.size * 1.8)
    draw.rounded_rectangle((px - 14, py - 6, w - 16, py + font.size + 10), radius=10, fill=(0, 0, 0, 140))
    draw.text((px, py), text, font=font, fill=(255, 235, 175, 215))
    canvas.alpha_composite(layer)


def build_festival_poster(
    spec: PosterSpec,
    subject_image: Optional[Image.Image] = None,
    logo_image: Optional[Image.Image] = None,
    existing_background: Optional[Image.Image] = None,
) -> PosterBuildResult:
    """
    Composes a finished greeting poster or print-ready banner with the selected
    festive backdrop, user portrait cutout, optional logo, and typography blocks.
    """
    base_w, base_h = OUTPUT_DIMENSIONS.get(spec.output_format, (1080, 1080))
    if spec.plan_tier == "free" and spec.output_format == "print_banner":
        w, h = 1280, 720
        dpi = 96
    elif spec.plan_tier == "free":
        w, h = int(base_w * 0.85), int(base_h * 0.85)
        dpi = 96
    elif spec.plan_tier == "basic":
        w, h = (1920, 1080) if spec.output_format == "print_banner" else (base_w, base_h)
        dpi = 150
    else:
        w, h = base_w, base_h
        dpi = 300 if spec.output_format == "print_banner" else 150

    has_food = bool([f for f in spec.food_items if f.strip()])
    is_banner = spec.output_format == "print_banner"

    if existing_background is not None:
        raw_bg = existing_background.convert("RGBA")
    elif spec.use_remote_backdrop:
        scene = build_scene_description(
            festival_name=spec.festival_name,
            style=spec.style,
            visual_theme=spec.visual_theme,
            has_food=has_food,
            is_banner=is_banner,
        )
        try:
            raw_bg = render_festive_backdrop(scene, steps=spec.detail_steps)
        except Exception as exc:
            logger.warning("Using local festive backdrop: %s", exc)
            raw_bg = create_local_backdrop(spec.style, size=(1024, 1024))
    else:
        raw_bg = create_local_backdrop(spec.style, size=(1024, 1024))

    poster = _fit_cover_resize(raw_bg, w, h)

    cutout_res: Optional[CutoutResult] = None
    portrait_rgba: Optional[Image.Image] = None
    if subject_image is not None:
        safe_subject = normalize_and_downscale(subject_image)
        if spec.remove_background:
            cutout_res = cutout_processor.extract_subject(safe_subject)
            portrait_src = cutout_res.cropped_portrait
        else:
            portrait_src = safe_subject.convert("RGBA")
        safe_subject.close()

        mood = (255, 198, 92) if spec.style != "modern" else (245, 240, 225)
        portrait_rgba = harmonize_portrait(portrait_src, mood, warmth_boost=0.55)
        if cutout_res is None:
            portrait_src.close()

    is_modern = spec.style == "modern"
    is_premium = spec.style == "premium"

    if is_modern:
        card_fill = (252, 250, 244, 228)
        card_outline = (22, 118, 84, 235)
        accent_color = "#136F52"
        title_color = "#0D3B2E"
        body_color = "#253630"
        sub_color = "#6E5A38"
        glow_rgb = (255, 240, 200)
    elif is_premium:
        card_fill = (16, 12, 38, 212)
        card_outline = (255, 215, 96, 245)
        accent_color = "#FFD86B"
        title_color = "#FFFFFF"
        body_color = "#F4EEFF"
        sub_color = "#E5C992"
        glow_rgb = (255, 214, 96)
    else:
        card_fill = (22, 10, 14, 204)
        card_outline = (255, 200, 87, 230)
        accent_color = "#FFD166"
        title_color = "#FFFFFF"
        body_color = "#F8EDEB"
        sub_color = "#E0AFA0"
        glow_rgb = (255, 200, 87)

    margin = int(min(w, h) * 0.038)
    is_tall = h > w * 1.25

    if is_tall:
        card_box = (margin, margin, w - margin, int(h * 0.56))
        portrait_cx = int(w * 0.58)
        portrait_bottom = h - margin // 2
        portrait_max_w = int(w * 0.78)
        portrait_max_h = int(h * 0.44)
    elif is_modern:
        card_left = int(w * 0.43)
        card_box = (card_left, margin, w - margin, h - margin)
        portrait_cx = int(w * 0.22)
        portrait_bottom = h - int(h * 0.01)
        portrait_max_w = int(w * 0.42)
        portrait_max_h = int(h * 0.74)
    else:
        card_right = int(w * (0.58 if is_banner else 0.59))
        card_box = (margin, margin, card_right, h - margin)
        portrait_cx = int(w * (0.79 if is_banner else 0.80))
        portrait_bottom = h
        portrait_max_w = int(w * (0.40 if is_banner else 0.42))
        portrait_max_h = int(h * (0.78 if is_banner else 0.72))

    card_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    cdraw = ImageDraw.Draw(card_layer)
    cdraw.rounded_rectangle(
        card_box,
        radius=max(20, int(min(w, h) * 0.026)),
        fill=card_fill,
        outline=card_outline,
        width=max(3, int(min(w, h) * 0.003)),
    )
    if is_premium:
        inset = 10
        cdraw.rounded_rectangle(
            (card_box[0] + inset, card_box[1] + inset, card_box[2] - inset, card_box[3] - inset),
            radius=max(14, int(min(w, h) * 0.020)),
            outline=(255, 215, 96, 130),
            width=1,
        )
    poster = Image.alpha_composite(poster, card_layer)

    if logo_image is not None:
        logo_max = int(min(w, h) * 0.12)
        if is_modern:
            _paste_logo_badge(poster, logo_image, right_x=int(w * 0.38), top_y=margin, max_size=logo_max)
        else:
            _paste_logo_badge(poster, logo_image, right_x=w - margin, top_y=margin, max_size=logo_max)

    if portrait_rgba is not None:
        _paste_portrait_cutout(
            poster,
            portrait_rgba,
            x_center=portrait_cx,
            bottom_y=portrait_bottom,
            max_w=portrait_max_w,
            max_h=portrait_max_h,
            glow_color=glow_rgb,
        )

    draw = ImageDraw.Draw(poster)
    f_scale = min(w, h) / 1080.0

    font_title = load_font(int(54 * f_scale), bold=True, serif=(spec.style != "traditional"))
    font_sub = load_font(int(26 * f_scale), bold=False)
    font_heading = load_font(int(28 * f_scale), bold=True)
    font_body = load_font(int(23 * f_scale), bold=False)
    font_small = load_font(int(20 * f_scale), bold=False)

    pad_x = int(34 * f_scale)
    x_margin = card_box[0] + pad_x
    max_text_w = (card_box[2] - card_box[0]) - pad_x * 2
    cursor_y = card_box[1] + int(32 * f_scale)
    card_bottom_limit = card_box[3] - int(24 * f_scale)

    profile_badge = f"WARM WISHES ON  •  {spec.profile_type.upper()} EDITION"
    draw.text((x_margin, cursor_y), profile_badge, font=font_small, fill=accent_color)
    cursor_y += int(32 * f_scale)

    cursor_y = draw_wrapped_text(
        draw, spec.festival_name.upper(), x_margin, cursor_y, max_text_w, font_title, title_color, max_lines=2
    )
    cursor_y += int(10 * f_scale)

    if spec.greeting_message.strip():
        cursor_y = draw_wrapped_text(
            draw, spec.greeting_message.strip(), x_margin, cursor_y, max_text_w, font_sub, body_color, max_lines=3
        )
        cursor_y += int(18 * f_scale)

    clean_food = [item.strip() for item in spec.food_items if item.strip()]
    if clean_food and cursor_y < card_bottom_limit - int(110 * f_scale):
        draw.line([(x_margin, cursor_y), (x_margin + max_text_w, cursor_y)], fill=accent_color, width=2)
        cursor_y += int(14 * f_scale)
        draw.text((x_margin, cursor_y), "SPECIAL FESTIVE FEAST & PRASADAM", font=font_heading, fill=accent_color)
        cursor_y += int(36 * f_scale)
        for item in clean_food[:4]:
            if cursor_y >= card_bottom_limit - int(90 * f_scale):
                break
            cursor_y = draw_wrapped_text(
                draw,
                f"• {item}",
                x_margin + int(10 * f_scale),
                cursor_y,
                max_text_w - int(10 * f_scale),
                font_body,
                "#FFF3B0" if not is_modern else "#1A4D3E",
                max_lines=2,
            )
        cursor_y += int(14 * f_scale)

    has_identity = any([spec.person_name.strip(), spec.designation.strip(), spec.business_name.strip()])
    if has_identity and cursor_y < card_bottom_limit - int(60 * f_scale):
        draw.line([(x_margin, cursor_y), (x_margin + max_text_w, cursor_y)], fill=accent_color, width=2)
        cursor_y += int(16 * f_scale)
        if spec.person_name.strip():
            draw.text((x_margin, cursor_y), spec.person_name.strip(), font=font_heading, fill=title_color)
            cursor_y += int(35 * f_scale)
        if spec.designation.strip():
            cursor_y = draw_wrapped_text(
                draw, spec.designation.strip(), x_margin, cursor_y, max_text_w, font_body, accent_color, max_lines=2
            )
        if spec.business_name.strip():
            cursor_y = draw_wrapped_text(
                draw, spec.business_name.strip(), x_margin, cursor_y + 2, max_text_w, font_body, body_color, max_lines=1
            )
        cursor_y += int(14 * f_scale)

    clean_family = [m.strip() for m in spec.family_members if m.strip()]
    if clean_family and cursor_y < card_bottom_limit - int(55 * f_scale):
        draw.text((x_margin, cursor_y), "With Best Wishes From:", font=font_small, fill=sub_color)
        cursor_y += int(26 * f_scale)
        cursor_y = draw_wrapped_text(
            draw, ", ".join(clean_family), x_margin, cursor_y, max_text_w, font_body, title_color, max_lines=2
        )
        cursor_y += int(12 * f_scale)

    contact_lines: List[str] = []
    phone_email = "   |   ".join([p for p in [f"Tel: {spec.phone.strip()}" if spec.phone.strip() else "", spec.email.strip()] if p])
    if phone_email:
        contact_lines.append(phone_email)
    if spec.address.strip():
        contact_lines.append(spec.address.strip())
    if spec.social_media.strip():
        contact_lines.append(f"Social: {spec.social_media.strip()}")

    if contact_lines and cursor_y < card_bottom_limit - int(24 * f_scale):
        draw.line([(x_margin, cursor_y), (x_margin + max_text_w, cursor_y)], fill=accent_color, width=1)
        cursor_y += int(10 * f_scale)
        for cline in contact_lines:
            if cursor_y >= card_bottom_limit:
                break
            cursor_y = draw_wrapped_text(draw, cline, x_margin, cursor_y, max_text_w, font_small, body_color, max_lines=1)

    if spec.plan_tier == "free":
        _apply_free_watermark(poster)

    final_rgb = poster.convert("RGB")
    poster.close()
    if portrait_rgba is not None:
        portrait_rgba.close()
    gc.collect()

    return PosterBuildResult(
        poster_rgb=final_rgb,
        background_rgba=raw_bg,
        cutout=cutout_res,
        dpi=dpi,
    )
