from __future__ import annotations

import math
import textwrap
from pathlib import Path
from typing import Optional, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from app.data.festivals import FestivalItem
from app.engine.harmonizer import harmonize_portrait

ASSETS_HEROES_DIR = Path(__file__).resolve().parents[2] / "assets" / "heroes"

RGB = Tuple[int, int, int]
RGBA = Tuple[int, int, int, int]


def _font(family: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    font_map = {
        "display_bold": ["C:/Windows/Fonts/GOTHICB.TTF", "C:/Windows/Fonts/segoeuib.ttf", "C:/Windows/Fonts/arialbd.ttf"],
        "display_heavy": ["C:/Windows/Fonts/seguibl.ttf", "C:/Windows/Fonts/ariblk.ttf", "C:/Windows/Fonts/georgiab.ttf"],
        "serif_bold": ["C:/Windows/Fonts/GARABD.TTF", "C:/Windows/Fonts/georgiab.ttf", "C:/Windows/Fonts/timesbd.ttf"],
        "serif_reg": ["C:/Windows/Fonts/GARA.TTF", "C:/Windows/Fonts/georgia.ttf", "C:/Windows/Fonts/times.ttf"],
        "serif_italic": ["C:/Windows/Fonts/GARAIT.TTF", "C:/Windows/Fonts/georgiai.ttf", "C:/Windows/Fonts/timesi.ttf"],
        "script": ["C:/Windows/Fonts/MTCORSVA.TTF", "C:/Windows/Fonts/Gabriola.ttf", "C:/Windows/Fonts/LCALLIG.TTF", "C:/Windows/Fonts/georgiai.ttf"],
        "brush_script": ["C:/Windows/Fonts/BRUSHSCI.TTF", "C:/Windows/Fonts/SCRIPTBL.TTF", "C:/Windows/Fonts/MTCORSVA.TTF"],
        "sans_reg": ["C:/Windows/Fonts/GOTHIC.TTF", "C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"],
        "sans_semi": ["C:/Windows/Fonts/seguisb.ttf", "C:/Windows/Fonts/GOTHICB.TTF", "C:/Windows/Fonts/arialbd.ttf"],
        "indic": ["C:/Windows/Fonts/Nirmala.ttc", "C:/Windows/Fonts/arial.ttf"],
    }
    for path in font_map.get(family, ["C:/Windows/Fonts/arial.ttf"]):
        if Path(path).exists():
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _load_hero_art(festival: FestivalItem) -> Optional[Image.Image]:
    if festival.hero_file:
        p = ASSETS_HEROES_DIR / festival.hero_file
        if p.exists():
            return Image.open(p).convert("RGBA")
    return None


def _soft_radial_vignette(img: Image.Image, inner_ratio: float = 0.68) -> Image.Image:
    """Applies a smooth elliptical alpha fade so studio hero artwork blends seamlessly into parchment/ivory."""
    rgba = img.convert("RGBA")
    w, h = rgba.size
    yy, xx = np.mgrid[0:h, 0:w]
    nx = (xx - w / 2.0) / (w / 2.0)
    ny = (yy - h / 2.0) / (h / 2.0)
    dist = np.sqrt(nx * nx + ny * ny)
    alpha = np.clip((1.0 - dist) / max(0.05, 1.0 - inner_ratio), 0.0, 1.0)
    alpha = (alpha ** 1.35 * 255.0).astype(np.uint8)
    orig_a = np.array(rgba.split()[3], dtype=np.float32) / 255.0
    final_a = (alpha.astype(np.float32) * orig_a).astype(np.uint8)
    r, g, b, _ = rgba.split()
    return Image.merge("RGBA", (r, g, b, Image.fromarray(final_a, mode="L")))


def _soft_edge_rect(img: Image.Image, feather_px: int = 55) -> Image.Image:
    """Feathers the left & bottom edges of editorial hero art into the ivory canvas."""
    rgba = img.convert("RGBA")
    w, h = rgba.size
    mask = np.ones((h, w), dtype=np.float32)
    f = min(feather_px, w // 3, h // 3)
    ramp = np.linspace(0.0, 1.0, f, dtype=np.float32)
    mask[:, :f] *= ramp[None, :]
    mask[h - f :, :] *= ramp[::-1, None]
    mask[: f // 2, :] *= np.linspace(0.4, 1.0, f // 2, dtype=np.float32)[:, None]
    alpha_u8 = (mask * 255.0).astype(np.uint8)
    r, g, b, _ = rgba.split()
    return Image.merge("RGBA", (r, g, b, Image.fromarray(alpha_u8, mode="L")))


def _create_textured_parchment(width: int, height: int, base_rgb: RGB, warm_rgb: RGB) -> Image.Image:
    yy, xx = np.mgrid[0:height, 0:width]
    nx = (xx / float(width) - 0.5) * 2.0
    ny = (yy / float(height) - 0.45) * 2.0
    radial = np.clip(np.sqrt(nx * nx + ny * ny) / 1.45, 0.0, 1.0)[:, :, None]

    base = np.array(base_rgb, dtype=np.float32)[None, None, :]
    warm = np.array(warm_rgb, dtype=np.float32)[None, None, :]
    bg = base * (1.0 - radial * 0.45) + warm * (radial * 0.45)

    # Subtle paper grain
    rng = np.random.default_rng(108)
    grain = rng.normal(0.0, 2.2, (height, width, 1)).astype(np.float32)
    bg = np.clip(bg + grain, 0, 255).astype(np.uint8)
    return Image.fromarray(bg, mode="RGB").convert("RGBA")


def _draw_lotus_divider(draw: ImageDraw.ImageDraw, cx: int, y: int, half_len: int, color: RGB) -> None:
    col = (*color, 255)
    # Left and right thin gold lines
    draw.line((cx - half_len, y, cx - 26, y), fill=col, width=2)
    draw.line((cx + 26, y, cx + half_len, y), fill=col, width=2)
    # Stylized 5-petal golden lotus ornament at center
    draw.polygon([(cx, y - 14), (cx - 6, y + 4), (cx, y + 8), (cx + 6, y + 4)], fill=col)
    draw.polygon([(cx - 12, y - 8), (cx - 14, y + 5), (cx - 5, y + 7)], fill=col)
    draw.polygon([(cx + 12, y - 8), (cx + 14, y + 5), (cx + 5, y + 7)], fill=col)
    draw.ellipse((cx - 20, y - 2, cx - 15, y + 3), fill=col)
    draw.ellipse((cx + 15, y - 2, cx + 20, y + 3), fill=col)


def _draw_top_crest_with_ribbons(canvas: Image.Image, primary: RGB, secondary: RGB) -> None:
    """Draws an auspicious circular crest with symmetric flowing ribbons (inspired by Ref #1)."""
    w, h = canvas.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)
    cx, cy = w // 2, 118

    # Flowing curved ribbons left & right
    for sign in (-1, 1):
        pts = [
            (cx + sign * 58, cy - 18),
            (cx + sign * 155, cy - 30),
            (cx + sign * 245, cy - 6),
            (cx + sign * 285, cy + 32),
            (cx + sign * 238, cy + 28),
            (cx + sign * 150, cy + 22),
            (cx + sign * 62, cy + 26),
        ]
        draw.polygon(pts, fill=(*primary, 240))
        pts_inner = [
            (cx + sign * 68, cy - 4),
            (cx + sign * 155, cy - 14),
            (cx + sign * 230, cy + 6),
            (cx + sign * 152, cy + 12),
            (cx + sign * 68, cy + 12),
        ]
        draw.polygon(pts_inner, fill=(255, 210, 96, 215))

    # Central crisp white medallion with dual festival arc ring
    r = 74
    draw.ellipse((cx - r - 6, cy - r - 6, cx + r + 6, cy + r + 6), fill=(255, 255, 255, 255))
    draw.arc((cx - r - 4, cy - r - 4, cx + r + 4, cy + r + 4), start=180, end=360, fill=(*primary, 255), width=6)
    draw.arc((cx - r - 4, cy - r - 4, cx + r + 4, cy + r + 4), start=0, end=180, fill=(*secondary, 255), width=6)

    # Stylized lotus/diya emblem inside medallion
    for ang_deg in (-52, -26, 0, 26, 52):
        ang = math.radians(ang_deg - 90)
        px = cx + math.cos(ang) * 40
        py = cy + 16 + math.sin(ang) * 44
        draw.polygon(
            [
                (cx, cy + 20),
                (cx + math.cos(ang - 0.22) * 26, cy + 16 + math.sin(ang - 0.22) * 28),
                (px, py),
                (cx + math.cos(ang + 0.22) * 26, cy + 16 + math.sin(ang + 0.22) * 28),
            ],
            fill=(*primary, 235),
            outline=(255, 245, 220, 255),
        )
    draw.ellipse((cx - 12, cy + 10, cx + 12, cy + 28), fill=(255, 206, 72, 255))
    canvas.alpha_composite(layer)


def _draw_dense_marigold_toran_and_lamps(canvas: Image.Image) -> None:
    """Draws a rich marigold + mango-leaf top garland and hanging brass chain lamps (inspired by Ref #3)."""
    w, h = canvas.size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(layer)

    orange = (238, 108, 14, 255)
    yellow = (255, 198, 22, 255)
    red_marigold = (212, 54, 18, 255)
    leaf_dark = (34, 112, 38, 255)
    leaf_mid = (66, 148, 48, 255)
    brass = (186, 128, 26, 255)
    brass_hi = (255, 224, 118, 255)

    # Hanging brass chain lamps on left & right sides
    for lx, chain_len in [(68, 185), (132, 138), (w - 132, 138), (w - 68, 185)]:
        draw.line((lx, 0, lx, chain_len), fill=brass, width=3)
        for cy_link in range(20, chain_len, 14):
            draw.ellipse((lx - 3, cy_link - 3, lx + 3, cy_link + 3), fill=brass_hi)
        # Lamp bowl
        draw.pieslice((lx - 26, chain_len - 10, lx + 26, chain_len + 24), start=0, end=180, fill=brass, outline=brass_hi, width=2)
        draw.rectangle((lx - 6, chain_len - 22, lx + 6, chain_len + 4), fill=brass)
        # Tiny flames left & right of lamp
        for fx in (lx - 24, lx + 24):
            draw.polygon([(fx, chain_len - 14), (fx - 6, chain_len + 2), (fx + 6, chain_len + 2)], fill=(255, 220, 72, 255))

    # Scalloped marigold toran across full width
    num_arches = 6 if w >= 1600 else 4
    arch_w = w / num_arches
    for a in range(num_arches):
        x0 = a * arch_w
        steps = 14
        for i in range(steps + 1):
            t = i / steps
            px = x0 + t * arch_w
            py = 14 + math.sin(t * math.pi) * 52

            # Hanging mango leaves
            if i % 2 == 1 and 1 <= i <= steps - 1:
                lw, lh = 16, 56
                draw.polygon(
                    [(px, py + 4), (px - lw, py + lh * 0.55), (px, py + lh), (px + lw, py + lh * 0.55)],
                    fill=leaf_dark if i % 4 == 1 else leaf_mid,
                    outline=(24, 82, 26, 200),
                )
                draw.line((px, py + 8, px, py + lh - 6), fill=(115, 186, 82, 190), width=1)

            # Fluffy layered marigold blossom
            r = 22
            col = [orange, yellow, red_marigold][(a * 3 + i) % 3]
            draw.ellipse((px - r, py - r, px + r, py + r), fill=col, outline=(165, 62, 8, 180), width=1)
            draw.ellipse((px - r // 2, py - r // 2, px + r // 2, py + r // 2), fill=(255, 228, 110, 175))

    # Bottom corner floral bouquets (left & right)
    for corner_x, sign in [(0, 1), (w, -1)]:
        for k in range(8):
            bx = corner_x + sign * (25 + k * 28)
            by = h - 18 - int((7 - k) * 10)
            # Green leaves peeking up
            draw.polygon(
                [(bx, by), (bx + sign * 26, by - 48), (bx + sign * 42, by - 12)],
                fill=leaf_dark if k % 2 == 0 else leaf_mid,
            )
            r = 24 - k
            col = [orange, yellow, red_marigold][k % 3]
            draw.ellipse((bx - r, by - r, bx + r, by + r), fill=col, outline=(160, 58, 10, 180), width=1)

    canvas.alpha_composite(layer)


def _draw_scalloped_footer(canvas: Image.Image, top_y: int, fill_rgb: RGB) -> None:
    """Draws the signature temple-arch scalloped footer band from Ref #1."""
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


def _draw_person_cutout(
    canvas: Image.Image,
    cutout_rgba: Image.Image,
    cx: int,
    bottom_y: int,
    max_w: int,
    max_h: int,
    fade_bottom: bool = False,
) -> Tuple[int, int, int, int]:
    """Scales and composites the portrait cutout cleanly without background."""
    cw, ch = cutout_rgba.size
    scale = min(max_w / float(cw), max_h / float(ch))
    nw, nh = max(1, int(cw * scale)), max(1, int(ch * scale))
    resized = cutout_rgba.resize((nw, nh), Image.Resampling.LANCZOS)

    if fade_bottom:
        arr = np.array(resized, dtype=np.uint8)
        fade_rows = max(10, int(nh * 0.10))
        ramp = np.linspace(1.0, 0.0, fade_rows, dtype=np.float32)[:, None]
        arr[nh - fade_rows :, :, 3] = (arr[nh - fade_rows :, :, 3].astype(np.float32) * ramp).astype(np.uint8)
        resized = Image.fromarray(arr, mode="RGBA")

    px = cx - nw // 2
    py = bottom_y - nh
    canvas.alpha_composite(resized, (px, py))
    return (px, py, px + nw, py + nh)


# =====================================================================
# STYLE 1: CIVIC / COMMUNITY CAMPAIGN (1:1 SQUARE — 1080 x 1080)
# Inspired by __MACOSX/WhatsApp Image 2026-08-18 (International Yoga Day)
# =====================================================================
def render_campaign_square(
    festival: FestivalItem,
    cutout_rgba: Optional[Image.Image],
    sender_name: str = "Akshara Reddy",
    sender_title: str = "Community & Cultural Coordinator, Telangana",
    custom_quote: str = "",
) -> Image.Image:
    w, h = 1080, 1080
    p = festival.palette
    canvas = _create_textured_parchment(w, h, p.campaign_bg, (245, 224, 186))

    # Top ceremonial crest & flowing ribbons
    _draw_top_crest_with_ribbons(canvas, p.campaign_primary, p.campaign_secondary)

    # Left circular sunburst emblem containing hero art
    hero_cx, hero_cy, hero_r = 292, 488, 224
    ring_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    rdraw = ImageDraw.Draw(ring_layer)
    # Radiating stylized floral sunburst petals around left circle
    for i in range(32):
        ang = 2.0 * math.pi * i / 32
        r_out = hero_r + (26 if i % 2 == 0 else 16)
        px = hero_cx + math.cos(ang) * r_out
        py = hero_cy + math.sin(ang) * r_out
        pr = 14 if i % 2 == 0 else 10
        rdraw.ellipse((px - pr, py - pr, px + pr, py + pr), fill=(*p.campaign_primary, 225))
    rdraw.ellipse(
        (hero_cx - hero_r - 12, hero_cy - hero_r - 12, hero_cx + hero_r + 12, hero_cy + hero_r + 12),
        fill=(*p.campaign_primary, 245),
    )
    rdraw.ellipse(
        (hero_cx - hero_r - 3, hero_cy - hero_r - 3, hero_cx + hero_r + 3, hero_cy + hero_r + 3),
        outline=(255, 232, 160, 255),
        width=5,
    )
    canvas.alpha_composite(ring_layer)

    hero_img = _load_hero_art(festival)
    if hero_img is not None:
        diam = hero_r * 2
        hero_fit = hero_img.resize((diam, diam), Image.Resampling.LANCZOS)
        mask_hi = Image.new("L", (diam * 4, diam * 4), 0)
        ImageDraw.Draw(mask_hi).ellipse((0, 0, diam * 4, diam * 4), fill=255)
        mask = mask_hi.resize((diam, diam), Image.Resampling.LANCZOS)
        canvas.paste(hero_fit, (hero_cx - hero_r, hero_cy - hero_r), mask=mask)

    # Date pill + Bold Italic Slogan underneath left sunburst
    draw = ImageDraw.Draw(canvas)
    date_font = _font("serif_bold", 26)
    date_text = festival.lunar_date
    db = draw.textbbox((0, 0), date_text, font=date_font)
    dw = db[2] - db[0]
    draw.rounded_rectangle(
        (hero_cx - dw // 2 - 20, 728, hero_cx + dw // 2 + 20, 768),
        radius=18,
        fill=(255, 250, 240, 240),
        outline=(*p.campaign_primary, 230),
        width=2,
    )
    draw.text((hero_cx - dw // 2, 734), date_text, font=date_font, fill=(30, 24, 20, 255))

    quote = custom_quote.strip() or festival.campaign_quote or festival.greetings.get("en", {}).get("warm", "")
    q_font = _font("serif_italic", 23)
    q_lines = []
    for raw_line in quote.splitlines():
        q_lines.extend(textwrap.wrap(raw_line, width=42))
    qy = 780
    for line in q_lines[:3]:
        lb = draw.textbbox((0, 0), line, font=q_font)
        lw = lb[2] - lb[0]
        draw.text((hero_cx - lw // 2, qy), line, font=q_font, fill=(26, 22, 20, 255))
        qy += 30

    # Right-side oversized multi-font headline (auto-fitted cleanly inside x=560..1045)
    right_cx = 805
    max_title_w = 465
    top_label = festival.region.upper() if len(festival.region) <= 18 else "HAPPY FESTIVE"
    f_top = _font("display_bold", 32)
    tb = draw.textbbox((0, 0), top_label, font=f_top)
    draw.text((right_cx - (tb[2] - tb[0]) // 2, 265), top_label, font=f_top, fill=(24, 22, 24, 255))

    big_word = festival.short_title.upper()
    big_size = 90
    f_big = _font("display_heavy", big_size)
    while big_size > 38:
        f_big = _font("display_heavy", big_size)
        bb = draw.textbbox((0, 0), big_word, font=f_big)
        if (bb[2] - bb[0]) <= max_title_w:
            break
        big_size -= 4
    bb = draw.textbbox((0, 0), big_word, font=f_big)
    draw.text((right_cx - (bb[2] - bb[0]) // 2 + 3, 318 + 3), big_word, font=f_big, fill=(140, 60, 20, 70))
    draw.text((right_cx - (bb[2] - bb[0]) // 2, 318), big_word, font=f_big, fill=(*p.campaign_primary, 255))

    f_script = _font("script", 60)
    sub_script = "Celebrations"
    sb = draw.textbbox((0, 0), sub_script, font=f_script)
    draw.text((right_cx - (sb[2] - sb[0]) // 2, 318 + big_size + 18), sub_script, font=f_script, fill=(22, 20, 24, 255))

    # Scalloped vibrant footer band
    _draw_scalloped_footer(canvas, top_y=892, fill_rgb=p.campaign_primary)

    # Bottom-right portrait cutout overlapping scalloped band
    if cutout_rgba is not None:
        harmonized = harmonize_portrait(cutout_rgba, p.dominant_mood, warmth_boost=0.6)
        _draw_person_cutout(canvas, harmonized, cx=835, bottom_y=1080, max_w=470, max_h=545, fade_bottom=False)

    # Bold white Name + Designation on left of footer band
    draw = ImageDraw.Draw(canvas)
    f_name = _font("serif_bold", 48)
    f_role = _font("sans_semi", 26)
    draw.text((48, 938), sender_name.strip() or "Festive Wishes", font=f_name, fill=(255, 255, 255, 255))
    draw.text((50, 1002), sender_title.strip() or "Telangana & Andhra Pradesh", font=f_role, fill=(255, 244, 224, 245))

    return canvas.convert("RGB")


def _draw_vector_icon(draw: ImageDraw.ImageDraw, cx: int, cy: int, kind: int, color: RGB) -> None:
    """Draws crisp geometric festive vector icons inside circular editorial badges (zero font tofu)."""
    c = (*color, 255)
    k = kind % 7
    if k == 0:
        # 5-petal lotus
        draw.polygon([(cx, cy - 16), (cx - 6, cy + 5), (cx, cy + 10), (cx + 6, cy + 5)], outline=c, width=2)
        draw.polygon([(cx - 14, cy - 8), (cx - 12, cy + 8), (cx - 3, cy + 9)], outline=c, width=2)
        draw.polygon([(cx + 14, cy - 8), (cx + 12, cy + 8), (cx + 3, cy + 9)], outline=c, width=2)
    elif k == 1:
        # Glowing diya lamp
        draw.pieslice((cx - 15, cy - 2, cx + 15, cy + 16), start=0, end=180, outline=c, width=2)
        draw.line((cx - 15, cy + 7, cx + 15, cy + 7), fill=c, width=2)
        draw.polygon([(cx, cy - 16), (cx - 5, cy - 3), (cx, cy + 3), (cx + 5, cy - 3)], fill=c)
    elif k == 2:
        # Radiant sunburst
        draw.ellipse((cx - 8, cy - 8, cx + 8, cy + 8), outline=c, width=2)
        for i in range(8):
            a = i * math.pi / 4.0
            draw.line(
                (cx + math.cos(a) * 11, cy + math.sin(a) * 11, cx + math.cos(a) * 17, cy + math.sin(a) * 17),
                fill=c,
                width=2,
            )
    elif k == 3:
        # 4-point festive sparkle star
        draw.polygon(
            [
                (cx, cy - 16), (cx + 4, cy - 4), (cx + 16, cy), (cx + 4, cy + 4),
                (cx, cy + 16), (cx - 4, cy + 4), (cx - 16, cy), (cx - 4, cy - 4),
            ],
            outline=c,
            width=2,
        )
    elif k == 4:
        # Sacred mandala diamond
        draw.polygon([(cx, cy - 15), (cx + 15, cy), (cx, cy + 15), (cx - 15, cy)], outline=c, width=2)
        draw.ellipse((cx - 6, cy - 6, cx + 6, cy + 6), outline=c, width=2)
    elif k == 5:
        # Auspicious mango leaf
        draw.polygon([(cx, cy - 16), (cx + 10, cy - 2), (cx, cy + 15), (cx - 10, cy - 2)], outline=c, width=2)
        draw.line((cx, cy - 12, cx, cy + 12), fill=c, width=2)
    else:
        # Twin hearts / harmony
        draw.ellipse((cx - 12, cy - 10, cx + 2, cy + 4), outline=c, width=2)
        draw.ellipse((cx - 2, cy - 10, cx + 12, cy + 4), outline=c, width=2)
        draw.polygon([(cx - 11, cy), (cx, cy + 14), (cx + 11, cy)], outline=c, width=2)


# =====================================================================
# STYLE 2: PROFESSIONAL / MODERN EDITORIAL (4:5 PORTRAIT — 1080 x 1350)
# Inspired by __MACOSX/WhatsApp Image 2026-09-16 (Dr. Rohith Reddy)
# =====================================================================
def render_editorial_portrait(
    festival: FestivalItem,
    cutout_rgba: Optional[Image.Image],
    sender_name: str = "Akshara Reddy",
    sender_title: str = "Lead Designer & Coordinator",
    credentials: str = "FESTIVE DESIGN STUDIO  |  HYDERABAD, TELANGANA",
    custom_quote: str = "",
) -> Image.Image:
    w, h = 1080, 1350
    p = festival.palette
    jewel = p.editorial_jewel
    tint = p.editorial_tint
    gold = (204, 162, 72)

    # Clean luxury ivory canvas
    canvas = _create_textured_parchment(w, h, (252, 251, 247), (244, 240, 232))

    # Top-right studio hero artwork softly melted into ivory canvas
    hero_img = _load_hero_art(festival)
    if hero_img is not None:
        h_box = 560
        hero_resized = hero_img.resize((h_box, h_box), Image.Resampling.LANCZOS)
        hero_feathered = _soft_edge_rect(hero_resized, feather_px=75)
        canvas.alpha_composite(hero_feathered, (w - h_box, 0))

    draw = ImageDraw.Draw(canvas)

    # Subtle top-right editorial micro-header pill for guaranteed legibility
    f_micro = _font("sans_semi", 17)
    micro_l1 = festival.region.upper()
    micro_l2 = festival.category.upper()
    m1 = draw.textbbox((0, 0), micro_l1, font=f_micro)
    m2 = draw.textbbox((0, 0), micro_l2, font=f_micro)
    mw = max(m1[2] - m1[0], m2[2] - m2[0])
    pill_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(pill_layer).rounded_rectangle(
        (w - mw - 64, 14, w - 20, 82),
        radius=14,
        fill=(255, 253, 248, 215),
        outline=(*gold, 160),
        width=1,
    )
    canvas.alpha_composite(pill_layer)
    draw = ImageDraw.Draw(canvas)
    draw.text((w - 38 - (m1[2] - m1[0]), 22), micro_l1, font=f_micro, fill=(*jewel, 245))
    draw.text((w - 38 - (m2[2] - m2[0]), 46), micro_l2, font=f_micro, fill=(115, 92, 62, 235))
    draw.line((w - mw - 42, 72, w - 38, 72), fill=(*gold, 210), width=2)

    # Top-left italic editorial blessing quote + gold hairline
    quote = custom_quote.strip() or festival.editorial_quote or f"“{festival.greetings.get('en', {}).get('warm', '')}”"
    f_quote = _font("serif_italic", 30)
    qy = 48
    for line in textwrap.wrap(quote, width=30)[:4]:
        draw.text((48, qy), line, font=f_quote, fill=(28, 42, 36, 255))
        qy += 38
    draw.line((48, qy + 12, 155, qy + 12), fill=(*gold, 230), width=3)

    # 3 crisp circular virtue badges with custom vector icons
    badge_y = qy + 62
    f_badge = _font("sans_semi", 14)
    for idx, label in enumerate(festival.editorial_badges):
        bx = 96 + idx * 135
        draw.ellipse((bx - 34, badge_y - 34, bx + 34, badge_y + 34), fill=(*tint, 255), outline=(*gold, 180), width=2)
        _draw_vector_icon(draw, bx, badge_y, idx, jewel)
        for li, part in enumerate(textwrap.wrap(label, width=12)[:2]):
            lb = draw.textbbox((0, 0), part, font=f_badge)
            draw.text((bx - (lb[2] - lb[0]) // 2, badge_y + 44 + li * 18), part, font=f_badge, fill=(45, 58, 52, 240))

    # Left standing subject portrait cutout
    if cutout_rgba is not None:
        harmonized = harmonize_portrait(cutout_rgba, p.dominant_mood, warmth_boost=0.35)
        _draw_person_cutout(canvas, harmonized, cx=305, bottom_y=970, max_w=540, max_h=620, fade_bottom=True)

    # Right-middle calligraphic festival title lockup
    draw = ImageDraw.Draw(canvas)
    rcx = 805
    f_happy = _font("sans_semi", 28)
    hb = draw.textbbox((0, 0), "H A P P Y", font=f_happy)
    draw.text((rcx - (hb[2] - hb[0]) // 2, 585), "H A P P Y", font=f_happy, fill=(*jewel, 240))

    title_size = 76 if len(festival.short_title) <= 10 else 58
    f_title = _font("serif_bold", title_size)
    tb = draw.textbbox((0, 0), festival.short_title, font=f_title)
    draw.text((rcx - (tb[2] - tb[0]) // 2, 626), festival.short_title, font=f_title, fill=(*jewel, 255))

    # Crisp centered uppercase wish block beneath title
    wish = festival.greetings.get("en", {}).get("formal", "Wishing you health, joy, and prosperity!").upper()
    f_wish = _font("sans_reg", 19)
    wy = 626 + title_size + 28
    for line in textwrap.wrap(wish, width=28)[:4]:
        lb = draw.textbbox((0, 0), line, font=f_wish)
        draw.text((rcx - (lb[2] - lb[0]) // 2, wy), line, font=f_wish, fill=(48, 58, 52, 235))
        wy += 28
    _draw_lotus_divider(draw, rcx, wy + 22, 120, gold)

    # Floating Deep Jewel Rounded Identity Card anchored over lower torso
    card_rect = (46, 895, 566, 1055)
    # Soft drop shadow
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((52, 903, 572, 1063), radius=24, fill=(10, 20, 18, 70))
    shadow = shadow.filter(ImageFilter.GaussianBlur(10))
    canvas.alpha_composite(shadow)

    draw = ImageDraw.Draw(canvas)
    draw.rounded_rectangle(card_rect, radius=22, fill=(*jewel, 255), outline=(*gold, 210), width=2)
    icx = (card_rect[0] + card_rect[2]) // 2
    f_id_name = _font("serif_bold", 42)
    f_id_role = _font("serif_reg", 24)
    f_id_cred = _font("sans_semi", 15)

    n_txt = sender_name.strip() or "Akshara Reddy"
    nb = draw.textbbox((0, 0), n_txt, font=f_id_name)
    draw.text((icx - (nb[2] - nb[0]) // 2, 916), n_txt, font=f_id_name, fill=(255, 252, 245, 255))

    r_txt = sender_title.strip() or "FestivePoster Studio"
    rb = draw.textbbox((0, 0), r_txt, font=f_id_role)
    draw.text((icx - (rb[2] - rb[0]) // 2, 972), r_txt, font=f_id_role, fill=(235, 224, 195, 255))

    c_txt = credentials.strip()
    cb = draw.textbbox((0, 0), c_txt, font=f_id_cred)
    draw.text((icx - (cb[2] - cb[0]) // 2, 1012), c_txt, font=f_id_cred, fill=(215, 228, 220, 230))

    # Bottom curved 4-column pillars shelf
    shelf_y = 1098
    draw.rectangle((0, shelf_y, w, 1248), fill=(*tint, 255))
    draw.line((0, shelf_y, w, shelf_y), fill=(*gold, 235), width=3)

    col_w = w // 4
    f_pil = _font("sans_semi", 16)
    for idx, pillar in enumerate(festival.editorial_pillars):
        px = idx * col_w + col_w // 2
        if idx > 0:
            draw.line((idx * col_w, shelf_y + 26, idx * col_w, 1226), fill=(*jewel, 65), width=1)
        draw.ellipse((px - 28, shelf_y + 22, px + 28, shelf_y + 78), fill=(255, 255, 255, 235), outline=(*gold, 180), width=2)
        _draw_vector_icon(draw, px, shelf_y + 50, idx + 3, jewel)
        for li, part in enumerate(textwrap.wrap(pillar, width=14)[:2]):
            pb = draw.textbbox((0, 0), part, font=f_pil)
            draw.text((px - (pb[2] - pb[0]) // 2, shelf_y + 92 + li * 20), part, font=f_pil, fill=(*jewel, 240))

    # Solid Deep Jewel Footer Bar with spaced virtues & script motto
    draw.rectangle((0, 1248, w, h), fill=(*jewel, 255))
    f_foot = _font("sans_reg", 17)
    vals = "   |   ".join(festival.editorial_badges)
    draw.text((48, 1292), vals, font=f_foot, fill=(230, 238, 232, 235))

    f_motto = _font("script", 42)
    mb = draw.textbbox((0, 0), festival.editorial_motto, font=f_motto)
    draw.text((w - 50 - (mb[2] - mb[0]), 1272), festival.editorial_motto, font=f_motto, fill=(255, 232, 168, 255))

    return canvas.convert("RGB")


# =====================================================================
# STYLE 3: ROYAL HERITAGE / ENTERPRISE BANNER (16:9 WIDESCREEN — 1920 x 1080)
# Inspired by __MACOSX/WhatsApp Image 2026-10-20 (Totalgaz Vijayadashami)
# =====================================================================
def render_heritage_banner(
    festival: FestivalItem,
    subject_rgba: Optional[Image.Image],
    enterprise_name: str = "AKSHARA CREATIVE STUDIO",
    enterprise_tagline: str = "FESTIVE HERITAGE & DESIGN ENTERPRISE  •  HYDERABAD",
    custom_wish: str = "",
) -> Image.Image:
    w, h = 1920, 1080
    p = festival.palette
    gold = (196, 138, 24)

    # Warm sunlit heritage parchment canvas
    canvas = _create_textured_parchment(w, h, (255, 248, 230), (248, 224, 178))

    # Subtle radiant golden sun halo on the left hero side
    halo = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    hdraw = ImageDraw.Draw(halo)
    hcx, hcy = 490, 470
    for r, a in [(365, 38), (315, 60), (275, 95)]:
        hdraw.ellipse((hcx - r, hcy - r, hcx + r, hcy + r), fill=(255, 206, 86, a))
    halo = halo.filter(ImageFilter.GaussianBlur(18))
    canvas.alpha_composite(halo)

    # Left-side bespoke festival hero art cleanly blended into golden sun circle
    hero_img = _load_hero_art(festival)
    if hero_img is not None:
        diam = 575
        hero_soft = _soft_radial_vignette(hero_img.resize((diam, diam), Image.Resampling.LANCZOS), inner_ratio=0.72)
        canvas.alpha_composite(hero_soft, (hcx - diam // 2, hcy - diam // 2))

    # Ornate marigold toran, hanging brass chain lamps & bottom corner bouquets
    _draw_dense_marigold_toran_and_lamps(canvas)

    draw = ImageDraw.Draw(canvas)

    # Left motto underneath hero art
    f_motto = _font("serif_bold", 26)
    mb = draw.textbbox((0, 0), festival.heritage_motto, font=f_motto)
    draw.text((hcx - (mb[2] - mb[0]) // 2, 768), festival.heritage_motto, font=f_motto, fill=(*p.heritage_sub, 255))
    _draw_lotus_divider(draw, hcx, 816, 170, gold)

    # Right-half Royal Calligraphic Typography Block
    rcx = 1365
    top_wish = custom_wish.strip() or festival.heritage_top_wish or festival.greetings.get("en", {}).get("warm", "")
    f_wish = _font("serif_reg", 36)
    ty = 165
    for raw_line in top_wish.splitlines():
        for line in textwrap.wrap(raw_line, width=36):
            lb = draw.textbbox((0, 0), line, font=f_wish)
            draw.text((rcx - (lb[2] - lb[0]) // 2, ty), line, font=f_wish, fill=(*p.heritage_sub, 255))
            ty += 46
    _draw_lotus_divider(draw, rcx, ty + 20, 210, gold)

    # Giant Happy + Calligraphic Festival Title
    f_happy = _font("serif_bold", 68)
    hb = draw.textbbox((0, 0), "Happy", font=f_happy)
    happy_y = ty + 46
    draw.text((rcx - (hb[2] - hb[0]) // 2, happy_y), "Happy", font=f_happy, fill=(*p.heritage_sub, 255))

    title_size = 136 if len(festival.short_title) <= 10 else 108
    f_script = _font("brush_script", title_size)
    tb = draw.textbbox((0, 0), festival.short_title, font=f_script)
    title_y = happy_y + 72
    draw.text((rcx - (tb[2] - tb[0]) // 2 + 4, title_y + 4), festival.short_title, font=f_script, fill=(110, 30, 18, 65))
    draw.text((rcx - (tb[2] - tb[0]) // 2, title_y), festival.short_title, font=f_script, fill=(*p.heritage_title, 255))

    # Decorative flourish line under festival title
    flourish_y = title_y + title_size + 12
    _draw_lotus_divider(draw, rcx, flourish_y, 260, p.heritage_sub)

    # Secondary warm family wish
    bot_wish = festival.heritage_bottom_wish or festival.greetings.get("en", {}).get("formal", "")
    by = flourish_y + 34
    for raw_line in bot_wish.splitlines():
        for line in textwrap.wrap(raw_line, width=38):
            lb = draw.textbbox((0, 0), line, font=f_wish)
            draw.text((rcx - (lb[2] - lb[0]) // 2, by), line, font=f_wish, fill=(*p.heritage_sub, 255))
            by += 44

    # Bottom Enterprise / Family Brand Bar (y: 860..1040)
    bar_y1, bar_y2 = 865, 1025
    bar_layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    bdraw = ImageDraw.Draw(bar_layer)
    bdraw.rounded_rectangle((220, bar_y1, w - 220, bar_y2), radius=24, fill=(255, 252, 244, 232), outline=(*gold, 210), width=3)
    canvas.alpha_composite(bar_layer)

    # Circular portrait medallion inside the left side of the enterprise bar
    med_x = 325
    med_y = (bar_y1 + bar_y2) // 2
    med_r = 62
    if subject_rgba is not None:
        harm = harmonize_portrait(subject_rgba, p.dominant_mood, warmth_boost=0.5)
        sw, sh = harm.size
        side = min(sw, sh)
        left = (sw - side) // 2
        sq = harm.crop((left, 0, left + side, side)).resize((med_r * 2, med_r * 2), Image.Resampling.LANCZOS)
        bg_med = Image.new("RGBA", (med_r * 2, med_r * 2), (250, 240, 218, 255))
        bg_med.alpha_composite(sq)
        m_hi = Image.new("L", (med_r * 8, med_r * 8), 0)
        ImageDraw.Draw(m_hi).ellipse((0, 0, med_r * 8, med_r * 8), fill=255)
        mask = m_hi.resize((med_r * 2, med_r * 2), Image.Resampling.LANCZOS)
        canvas.paste(bg_med, (med_x - med_r, med_y - med_r), mask=mask)
        draw = ImageDraw.Draw(canvas)
        draw.ellipse((med_x - med_r - 3, med_y - med_r - 3, med_x + med_r + 3, med_y + med_r + 3), outline=(*gold, 255), width=5)

    draw = ImageDraw.Draw(canvas)
    # Enterprise / Family branding text + vertical gold divider + festival date seal
    f_ent = _font("display_heavy", 48)
    f_tag = _font("sans_semi", 22)
    draw.text((425, bar_y1 + 30), enterprise_name.strip().upper(), font=f_ent, fill=(*p.heritage_title, 255))
    draw.text((427, bar_y1 + 98), enterprise_tagline.strip().upper(), font=f_tag, fill=(*p.heritage_sub, 255))

    # Right seal inside enterprise bar
    draw.line((1330, bar_y1 + 26, 1330, bar_y2 - 26), fill=(*gold, 210), width=3)
    f_seal_top = _font("serif_bold", 28)
    f_seal_sub = _font("sans_semi", 20)
    draw.text((1365, bar_y1 + 42), festival.lunar_date, font=f_seal_top, fill=(*p.heritage_sub, 255))
    draw.text((1365, bar_y1 + 88), festival.category.upper(), font=f_seal_sub, fill=(138, 92, 24, 240))

    return canvas.convert("RGB")
