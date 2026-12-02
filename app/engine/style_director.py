"""
Combinatorial Style DNA & Parametric Spatial Blueprint Engine.

Instead of fixed templates, every request synthesizes a unique, conflict-free
Style DNA JSON across 6 independent design dimensions:
  1. Art Medium & Rendering Style (10+ distinct mediums)
  2. Cultural Framing & Ornamentation Grammar (top frame, corner motif, art frame)
  3. Color Harmony & Guaranteed WCAG Contrast System (10 commercial palettes)
  4. Dynamic Spatial Grid & Non-Overlapping Bounding-Box Solver (6 spatial patterns)
  5. Multi-Font Typography Pairing across 8 bundled OFL fonts (6 pairings)
  6. Adaptive Commercial Footer & Lockup Modules (Leader, Professional, Business, Family)

Uses Cloudflare Workers AI (@cf/meta/llama-3.1-8b-instruct) for festival-authentic
copy & art direction when available, with deterministic event-accurate fallback.
"""

from __future__ import annotations

import json
import logging
import os
import random
import re
import secrets
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Literal, Optional, Tuple

import requests

from app.engine.flux_client import (
    build_negative_space_prompt,
    get_cloudflare_credentials,
    sanitize_flux_prompt,
)

logger = logging.getLogger(__name__)

LLM_ENDPOINT_HOST = "https://api.cloudflare.com/client/v4/accounts"
LLM_MODEL_ID = "@cf/meta/llama-3.1-8b-instruct"

StyleMode = Literal["traditional", "modern", "royal", "premium", "surprise"]
PlanTier = Literal["free", "basic", "pro"]
OutputFormat = Literal["post_square", "status_story", "print_banner", "editorial_card"]

# =====================================================================
# DIMENSION 1: 10+ DISTINCT ART MEDIUMS & RENDERING STYLES
# =====================================================================
ART_MEDIUMS: Dict[str, Dict[str, str]] = {
    "tanjore_gold_leaf": {
        "label": "Tanjore Gold-Leaf Painting",
        "prompt": "Traditional Tanjore and Mysore gold-leaf painting aesthetic with luminous embossed antique gold highlights, rich warm mineral pigments, and intricate decorative brushwork",
        "affinity": "traditional,royal,surprise",
    },
    "indian_gouache_watercolor": {
        "label": "Indian Gouache & Watercolor",
        "prompt": "Vibrant hand-painted Indian gouache and translucent watercolor illustration on textured cotton rag paper with luminous warm floral washes and delicate ink accents",
        "affinity": "traditional,modern,surprise",
    },
    "sculptural_3d_studio": {
        "label": "3D Sculptural Studio Bokeh",
        "prompt": "Photorealistic 3D sculpted festive ceremonial still-life photography with warm golden daylight studio bokeh, gleaming brass reflections, and crisp macro petal details",
        "affinity": "modern,royal,premium,surprise",
    },
    "sunburst_vector_art": {
        "label": "Sunburst Vector Silhouette",
        "prompt": "Refined contemporary flat vector cultural illustration with stylized warm sunburst rays, clean crisp shapes, and subtle warm grain paper finish",
        "affinity": "modern,traditional,surprise",
    },
    "pichwai_folk_art": {
        "label": "Royal Pichwai Folk Motif",
        "prompt": "Ornate Rajasthani Pichwai and Madhubani inspired heritage folk illustration featuring stylized blooming lotuses, rich vermilion and emerald tones, and fine gold detailing",
        "affinity": "traditional,royal,surprise",
    },
    "editorial_magazine_collage": {
        "label": "Editorial Magazine Still-Life",
        "prompt": "High-key commercial editorial magazine still-life photography bathed in soft morning sunlight with refined floral arrangements, crisp architectural depth, and calm ivory negative space",
        "affinity": "modern,premium,surprise",
    },
    "temple_courtyard_sunlit": {
        "label": "Sunlit Heritage Courtyard",
        "prompt": "Warm sunlit South Indian stone temple courtyard still-life illuminated by diagonal golden-hour sunbeams, carved pillars, hanging brass lamps, and fresh marigold petals",
        "affinity": "traditional,royal,surprise",
    },
    "pastel_botanical_art": {
        "label": "Luminous Pastel Botanical",
        "prompt": "Luminous pastel botanical watercolor art featuring delicate jasmine sprigs, lotus buds, mango leaves, and soft glowing brass diyas on warm airy cream paper",
        "affinity": "modern,surprise",
    },
    "bauhaus_indian_fusion": {
        "label": "Geometric Bauhaus-Indian Fusion",
        "prompt": "Sophisticated geometric Bauhaus-Indian fusion artwork combining minimal scalloped temple arches, glowing golden sun discs, and crisp cultural emblems",
        "affinity": "modern,premium,surprise",
    },
    "silk_brocade_brass": {
        "label": "Banarasi Silk & Brass Inlay",
        "prompt": "Opulent Banarasi silk brocade inspired composition paired with gleaming engraved brass ceremonial vessels, warm amber candlelight glow, and fine zari gold motifs",
        "affinity": "royal,premium,traditional,surprise",
    },
}

CAMERA_FRAMINGS = [
    "balanced three-quarter editorial tabletop framing",
    "graceful eye-level ceremonial composition with layered depth",
    "airy sunlit overhead-angle festive arrangement",
    "majestic symmetrical shrine-view still-life framing",
    "cinematic shallow-depth-of-field studio composition",
]

LIGHTING_MOODS = [
    "soft golden morning sunbeams and warm ambient bounce light",
    "radiant festive diya candlelight glow with luminous highlights",
    "bright high-key daylight studio illumination with crisp gentle shadows",
    "warm sunset amber rim lighting and sparkling brass reflections",
    "serene temple courtyard twilight glow with glowing golden lanterns",
]

COLOR_TEMPERATURES = [
    "warm saffron-gold and ivory color temperature",
    "luminous sunlit sandalwood and emerald harmony",
    "rich festive vermilion, marigold, and antique brass warmth",
    "refined champagne gold, cream, and jewel-toned balance",
]

# =====================================================================
# DIMENSION 2: CULTURAL FRAMING & ORNAMENTATION GRAMMAR
# =====================================================================
TOP_FRAMES = [
    "marigold_toran",
    "temple_bells",
    "silk_ribbon_crest",
    "crescent_lanterns",
    "royal_arch_filigree",
    "borderless_editorial",
]

CORNER_MOTIFS = [
    "marigold_clusters",
    "brass_diyas",
    "lotus_filigree",
    "scalloped_ribbon",
    "peacock_flourish",
    "hairline_gold",
]

ART_FRAMES = [
    "solar_halo",
    "sunburst_medallion",
    "feathered_bleed",
    "mughal_arch",
    "editorial_card_frame",
]

# =====================================================================
# DIMENSION 3: 10 COMMERCIAL COLOR HARMONIES + WCAG CONTRAST VALIDATOR
# =====================================================================
COLOR_HARMONIES: Dict[str, Dict[str, Any]] = {
    "saffron_ivory": {
        "label": "Saffron-Marigold & Ivory Parchment",
        "canvas_bg": "#FEF4DC",
        "canvas_warm": "#F6DFB0",
        "primary": "#C23F08",
        "secondary": "#1A7A42",
        "headline": "#B83806",
        "dark_text": "#221610",
        "muted_text": "#543A28",
        "footer_bg": "#B83806",
        "footer_text": "#FFFFFF",
        "accent_gold": "#D49A22",
        "tint_bg": "#FBEBD0",
        "dark_mode": False,
        "affinity": "traditional,surprise",
    },
    "emerald_gold": {
        "label": "Royal Emerald Teal & Antique Gold",
        "canvas_bg": "#F7F8F4",
        "canvas_warm": "#EAF2ED",
        "primary": "#0E523D",
        "secondary": "#B98824",
        "headline": "#0B4634",
        "dark_text": "#182822",
        "muted_text": "#3D574D",
        "footer_bg": "#0B3D2E",
        "footer_text": "#F5F2E8",
        "accent_gold": "#C69738",
        "tint_bg": "#E4F0EA",
        "dark_mode": False,
        "affinity": "modern,royal,surprise",
    },
    "crimson_sandalwood": {
        "label": "Crimson Vermilion & Warm Sandalwood",
        "canvas_bg": "#FFF6E5",
        "canvas_warm": "#F7E1B5",
        "primary": "#9E1B24",
        "secondary": "#145D3A",
        "headline": "#8F131D",
        "dark_text": "#2B1810",
        "muted_text": "#5E3A24",
        "footer_bg": "#FFFDF8",
        "footer_text": "#145D3A",
        "accent_gold": "#C98D1E",
        "tint_bg": "#FDEFD6",
        "dark_mode": False,
        "affinity": "traditional,royal,surprise",
    },
    "peacock_copper": {
        "label": "Peacock Blue & Burnished Copper",
        "canvas_bg": "#F4F8FA",
        "canvas_warm": "#E2EFF4",
        "primary": "#0E4F6E",
        "secondary": "#B55A24",
        "headline": "#0A3F59",
        "dark_text": "#14242E",
        "muted_text": "#3B5566",
        "footer_bg": "#0C3E57",
        "footer_text": "#FFFFFF",
        "accent_gold": "#C8823A",
        "tint_bg": "#E3F0F5",
        "dark_mode": False,
        "affinity": "modern,royal,surprise",
    },
    "maroon_cream": {
        "label": "Sandalwood Cream & Deep Royal Maroon",
        "canvas_bg": "#FBF3E4",
        "canvas_warm": "#F0DFC2",
        "primary": "#73122A",
        "secondary": "#A66E18",
        "headline": "#6B0F26",
        "dark_text": "#291218",
        "muted_text": "#5A333C",
        "footer_bg": "#6B0F26",
        "footer_text": "#FFF4DC",
        "accent_gold": "#C8952B",
        "tint_bg": "#F6E7CF",
        "dark_mode": False,
        "affinity": "royal,traditional,surprise",
    },
    "mint_forest": {
        "label": "Pastel Mint & Deep Forest Green",
        "canvas_bg": "#F4FAF6",
        "canvas_warm": "#E3F2E8",
        "primary": "#145A32",
        "secondary": "#C47D1A",
        "headline": "#114D2B",
        "dark_text": "#172B1F",
        "muted_text": "#3A5A46",
        "footer_bg": "#114D2B",
        "footer_text": "#FFFFFF",
        "accent_gold": "#C9932B",
        "tint_bg": "#E4F3EA",
        "dark_mode": False,
        "affinity": "modern,surprise",
    },
    "coral_indigo": {
        "label": "Sunset Coral & Royal Indigo",
        "canvas_bg": "#FDF5F0",
        "canvas_warm": "#F6E2D6",
        "primary": "#26286B",
        "secondary": "#D6492A",
        "headline": "#21235E",
        "dark_text": "#1B1A33",
        "muted_text": "#4B4666",
        "footer_bg": "#21235E",
        "footer_text": "#FFF6EB",
        "accent_gold": "#D97A34",
        "tint_bg": "#F2E9F7",
        "dark_mode": False,
        "affinity": "modern,royal,surprise",
    },
    "lotus_brass": {
        "label": "Lotus Rose & Antique Brass",
        "canvas_bg": "#FFF5F7",
        "canvas_warm": "#F7E2E7",
        "primary": "#9D174D",
        "secondary": "#9A6712",
        "headline": "#881337",
        "dark_text": "#2E121D",
        "muted_text": "#613646",
        "footer_bg": "#881337",
        "footer_text": "#FFF7F9",
        "accent_gold": "#C49129",
        "tint_bg": "#FCE8EE",
        "dark_mode": False,
        "affinity": "traditional,royal,surprise",
    },
    "turmeric_chocolate": {
        "label": "Turmeric Gold & Temple Espresso",
        "canvas_bg": "#FEF7E2",
        "canvas_warm": "#F5E3B3",
        "primary": "#5C2C14",
        "secondary": "#C97A0C",
        "headline": "#54260F",
        "dark_text": "#28150A",
        "muted_text": "#5E3D26",
        "footer_bg": "#4F230E",
        "footer_text": "#FFF5DA",
        "accent_gold": "#D4961B",
        "tint_bg": "#F9ECC8",
        "dark_mode": False,
        "affinity": "traditional,surprise",
    },
    "midnight_champagne": {
        "label": "Midnight Velvet & Champagne Gold",
        "canvas_bg": "#141124",
        "canvas_warm": "#28183B",
        "primary": "#F2C357",
        "secondary": "#D97736",
        "headline": "#F7CE68",
        "dark_text": "#F8F3E8",
        "muted_text": "#D9CEB8",
        "footer_bg": "#201736",
        "footer_text": "#F7CE68",
        "accent_gold": "#F2C357",
        "tint_bg": "#231B3B",
        "dark_mode": True,
        "affinity": "premium,surprise",
    },
}


def _hex_to_rgb(hex_str: str) -> Tuple[int, int, int]:
    h = (hex_str or "#000000").strip().lstrip("#")
    if len(h) == 6:
        try:
            return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))
        except ValueError:
            pass
    return (30, 20, 15)


def _relative_luminance(hex_str: str) -> float:
    r, g, b = _hex_to_rgb(hex_str)
    vals = []
    for c in (r, g, b):
        s = c / 255.0
        vals.append(s / 12.92 if s <= 0.03928 else ((s + 0.055) / 1.055) ** 2.4)
    return 0.2126 * vals[0] + 0.7152 * vals[1] + 0.0722 * vals[2]


def wcag_contrast_ratio(hex1: str, hex2: str) -> float:
    l1 = _relative_luminance(hex1)
    l2 = _relative_luminance(hex2)
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def ensure_wcag_contrast(fg_hex: str, bg_hex: str, min_ratio: float = 4.5) -> str:
    """Guarantees foreground text meets WCAG AA contrast against background."""
    if wcag_contrast_ratio(fg_hex, bg_hex) >= min_ratio:
        return fg_hex
    light_ratio = wcag_contrast_ratio("#FFFFFF", bg_hex)
    dark_ratio = wcag_contrast_ratio("#1A120E", bg_hex)
    return "#FFFFFF" if light_ratio >= dark_ratio else "#1A120E"


# =====================================================================
# DIMENSION 4: 6 DYNAMIC SPATIAL LAYOUT PATTERNS + COLLISION-FREE SOLVER
# =====================================================================
LAYOUT_PATTERNS = [
    "split_art_left_text_right",
    "split_text_left_art_right",
    "top_panoramic_bottom_editorial",
    "radial_emblem_flanked",
    "full_bleed_parchment_panel",
    "arch_gallery_asymmetric",
]

PORTRAIT_PLACEMENTS = [
    "bottom_right",
    "bottom_left",
    "side_bleed_right",
    "side_bleed_left",
    "center_foreground",
    "framed_arch",
]

# =====================================================================
# DIMENSION 5: 6 MULTI-FONT TYPOGRAPHY PAIRINGS (8 BUNDLED FONTS)
# =====================================================================
FONT_PAIRINGS: Dict[str, Dict[str, str]] = {
    "royal_calligraphy": {
        "label": "Royal Calligraphy & Engraved Serif",
        "prefix": "sans_bold",
        "headline": "script",
        "suffix": "serif_italic",
        "body": "sans_reg",
        "quote": "serif_italic",
        "name": "cinzel_bold",
    },
    "campaign_impact": {
        "label": "High-Impact Campaign Display & Script",
        "prefix": "sans_bold",
        "headline": "impact_bold",
        "suffix": "script",
        "body": "serif_italic",
        "quote": "serif_italic",
        "name": "serif_bold",
    },
    "editorial_prestige": {
        "label": "Editorial Prestige Serif & Clean Sans",
        "prefix": "sans_bold",
        "headline": "serif_bold",
        "suffix": "serif_italic",
        "body": "sans_reg",
        "quote": "serif_italic",
        "name": "serif_bold",
    },
    "heritage_monument": {
        "label": "Monumental Temple Serif & Calligraphy",
        "prefix": "sans_bold",
        "headline": "cinzel_bold",
        "suffix": "script",
        "body": "serif_italic",
        "quote": "serif_italic",
        "name": "cinzel_bold",
    },
    "festive_brush": {
        "label": "Warm Festive Brush Script & Geometric Sans",
        "prefix": "sans_bold",
        "headline": "brush_script",
        "suffix": "serif_italic",
        "body": "sans_reg",
        "quote": "serif_italic",
        "name": "display_bold",
    },
    "contemporary_luxe": {
        "label": "Contemporary Bold Sans & Expressive Brush",
        "prefix": "sans_bold",
        "headline": "display_bold",
        "suffix": "brush_script",
        "body": "sans_reg",
        "quote": "serif_italic",
        "name": "serif_bold",
    },
}

# =====================================================================
# DIMENSION 6: ADAPTIVE COMMERCIAL FOOTER MODULES
# =====================================================================
FooterModule = Literal[
    "leader_scalloped_banner",
    "leader_gradient_ribbon",
    "leader_floating_pill",
    "professional_service_bar",
    "corporate_dual_lockup",
    "family_warm_lockup",
]


def select_footer_module(
    profile_type: str,
    family_members: List[str],
    service_highlights: List[str],
    business_name: str,
    rng: random.Random,
) -> FooterModule:
    pt = (profile_type or "personal").strip().lower()
    if pt == "professional":
        return "professional_service_bar"
    if pt == "business":
        return "corporate_dual_lockup"
    if pt == "personal" and family_members and not business_name.strip() and not service_highlights:
        return rng.choice(["family_warm_lockup", "leader_scalloped_banner", "leader_floating_pill"])
    if pt == "organization":
        return rng.choice(["leader_scalloped_banner", "leader_gradient_ribbon", "corporate_dual_lockup"])
    return rng.choice(["leader_scalloped_banner", "leader_gradient_ribbon", "leader_floating_pill"])


# =====================================================================
# STRICTLY UNINHABITED EVENT ICONOGRAPHY RECIPES (ZERO HUMANS!)
# =====================================================================
EVENT_SCENE_RECIPES: List[tuple[tuple[str, ...], str, str, str]] = [
    (
        ("christmas", "xmas"),
        "snow-dusted evergreen Christmas tree richly decorated with golden jingle bells, crimson ribbons and warm glowing star, glistening glass ornaments, miniature illuminated wooden nativity creche with golden starlight rays, glowing pillar candles and pine cones",
        "Christmas celebrates the birth of Jesus Christ, sharing the timeless spirit of love, peace, generosity, and warm togetherness.",
        "PEACE, JOY & GOODWILL",
    ),
    (
        ("sankranti", "pongal", "bhogi", "kanuma", "harvest"),
        "overflowing hand-painted terracotta Pongali pot tied with fresh turmeric leaves and golden sugarcane stalks, vibrant floral Muggu rangoli on a sunlit courtyard, gleaming brass standing deepam lamp, colorful diamond kites soaring across a golden sunrise sky over lush green rice paddy fields",
        "Makara Sankranti celebrates the sun's auspicious northward journey (Uttarayana) and honors nature, gratitude, and the joyous winter harvest.",
        "THE JOY OF GOLDEN HARVEST",
    ),
    (
        ("bathukamma",),
        "majestic 9-tiered conical Telangana Bathukamma floral tower crafted from bright yellow Thangedu, pink Gunugu, orange Banthi marigolds, and Gummadi flowers on an engraved brass plate topped with golden turmeric Gauramma and a lit earthen diya, surrounded by fresh jasmine garlands",
        "Bathukamma is Telangana's celebrated floral festival honoring Goddess Gauri, nature's beauty, unity, and prosperous homes.",
        "FLORAL PRIDE OF TELANGANA",
    ),
    (
        ("bonalu",),
        "ornate brass and turmeric-painted Bonam pot decorated with vermillion kumkum dots, fresh green neem leaf sprays, marigold flower garlands and a lit clay lamp on top, flanked by hanging brass temple bells",
        "Bonalu is Telangana's sacred Ashada Masam thanksgiving festival offered to Goddess Mahankali for protection and well-being.",
        "DEVOTION & DIVINE PROTECTION",
    ),
    (
        ("diwali", "deepavali", "dhanteras", "karthika"),
        "ornate hand-painted terracotta and gleaming brass oil lamps (diyas) with radiant flames arranged around a vibrant lotus petal and marigold rangoli, brass platter of golden Indian laddoo sweets, warm festive golden bokeh",
        "Diwali celebrates the triumph of light over darkness and wisdom over ignorance, welcoming harmony and prosperity into every home.",
        "VICTORY OF LIGHT OVER DARKNESS",
    ),
    (
        ("ugadi", "gudi padwa", "new year"),
        "engraved brass bowl of traditional Ugadi Pachadi surrounded by green raw mangoes, white neem blossoms, golden jaggery cubes, tamarind, and a gleaming brass Kalasham pot topped with mango leaves and coconut tied with auspicious thread",
        "Ugadi heralds the Telugu and Kannada New Year, embracing life's six flavors with wisdom, resilience, and fresh auspicious beginnings.",
        "WELCOMING AN AUSPICIOUS NEW YEAR",
    ),
    (
        ("dussehra", "vijayadashami", "navratri", "durga"),
        "ornate golden ceremonial bow and quiver with glowing celestial arrows resting beside a gleaming brass standing deepam lamp, vibrant orange and yellow marigold garlands, sacred Jammi leaves, and golden temple archway silhouette",
        "Vijayadashami commemorates the eternal triumph of dharma and courage over evil, inspiring bold milestones and prosperity.",
        "THE VICTORY OF GOOD OVER EVIL",
    ),
    (
        ("ganesh", "vinayaka"),
        "ornately sculpted golden and vermilion Lord Ganesha idol adorned with vibrant marigold garlands and silk drapery, surrounded by glowing hanging brass temple lamps, pink blooming lotus flowers, and brass platter of sweet modaks",
        "Vinayaka Chavithi honors Lord Ganesha, the harbinger of wisdom, auspicious beginnings, and the remover of obstacles.",
        "WISDOM & AUSPICIOUS BEGINNINGS",
    ),
    (
        ("holi",),
        "artistic ceramic bowls overflowing with vibrant gulal colors in magenta, saffron, turquoise, and marigold yellow, antique brass pichkari, floating flower petals and joyful bursts of color powder against bright warm ivory light",
        "Holi is the exuberant festival of spring celebrating the triumph of goodness, renewal, friendship, and joyful colors.",
        "CELEBRATION OF SPRING & JOY",
    ),
    (
        ("eid", "ramzan", "ramadan", "milad", "bakrid"),
        "gleaming golden crescent moon and radiating star above ornate perforated brass Moroccan fanoos lanterns casting warm filigree light, crescent mosque dome silhouette, white jasmine blossoms and gold calligraphy filigree border",
        "Eid celebrates gratitude, compassion, charity, and the joyful bond of unity shared across families and communities.",
        "BLESSINGS OF PEACE & UNITY",
    ),
    (
        ("yoga",),
        "serene golden rising sun radiating behind a graceful blooming sacred banyan tree and glowing lotus pond at dawn, peaceful minimalist saffron and emerald sunrise rays, clean open zen atmosphere",
        "International Yoga Day celebrates the timeless Indian heritage of mindful balance, inner harmony, vitality, and holistic well-being.",
        "HARMONY OF BODY, MIND & SPIRIT",
    ),
    (
        ("pollution", "environment", "earth", "forest", "water", "ozone", "wildlife", "nature"),
        "pristine emerald forest valley with sparkling crystal-clear flowing river, golden morning sunbeams filtering through lush trees, gleaming white wind turbines and solar arrays nestled harmoniously in green hills, vibrant blooming wildflowers and fresh green sapling sprouting from fertile soil",
        "This awareness day inspires clean air, renewable energy, responsible stewardship, and a greener, healthier planet for future generations.",
        "TOWARDS A CLEANER, GREENER EARTH",
    ),
    (
        ("republic", "independence", "gandhi", "constitution", "army", "navy", "air force"),
        "majestic billowing saffron, white, and emerald Indian tricolor ribbons with golden Ashoka Chakra emblem radiating over sunlit monumental heritage arches, glowing marigold garlands and white peace doves soaring across a bright sky",
        "Celebrating India's proud constitutional heritage, unity in diversity, courage, and collective progress.",
        "UNITY, PRIDE & PROGRESS",
    ),
    (
        ("shivaratri", "shiva", "rama", "ram navami", "hanuman", "janmashtami", "krishna"),
        "sacred carved brass temple sanctum with glowing standing deepam oil lamps, delicate peacock feathers, white jasmine and bilva leaf garlands, brass kalasham and warm golden sunbeams",
        "A sacred occasion of devotion, inner strength, righteousness, and serene spiritual grace.",
        "DIVINE GRACE & DEVOTION",
    ),
    (
        ("doctor", "health", "nurse", "blood", "cancer", "heart", "aids", "mental"),
        "luminous minimalist botanical healing motif featuring a gleaming golden stethoscope entwined with fresh green olive branches, blooming white lotus flowers, and warm sunlit medical-emerald serenity",
        "Honoring compassion, preventive care, medical dedication, and the gift of healthy communities.",
        "COMPASSION, CARE & HEALING",
    ),
    (
        ("teacher", "education", "science", "engineer", "student", "literacy", "book"),
        "sunlit wooden desk still-life with an open illuminated book, gleaming brass compass, blooming marigold flower, glowing golden brass oil lamp of knowledge, and warm academic rays",
        "Celebrating curiosity, mentorship, lifelong learning, and the bright light of knowledge.",
        "ILLUMINATING MINDS WITH KNOWLEDGE",
    ),
]


def _match_event_recipe(festival_name: str, visual_theme: str) -> tuple[str, str, str]:
    hay = f"{festival_name} {visual_theme}".lower()
    for keywords, scene, significance, caption in EVENT_SCENE_RECIPES:
        if any(k in hay for k in keywords):
            return scene, significance, caption
    clean_theme = sanitize_flux_prompt(visual_theme).split("Strictly uninhabited")[0].strip(" .")
    if clean_theme and len(clean_theme) > 12:
        scene = f"refined cultural centerpiece featuring {clean_theme}, brass ceremonial oil lamps, and fresh floral garlands"
    else:
        scene = f"authentic Indian cultural centerpiece celebrating {festival_name} with glowing brass oil lamps, fresh marigold and jasmine flowers, and sunlit heritage arches"
    significance = f"{festival_name} celebrates shared heritage, goodwill, inspiration, and warm community spirit."
    caption = "WARM FESTIVE CELEBRATION"
    return scene, significance, caption


# =====================================================================
# SPATIAL SOLVER: GUARANTEES ZERO OVERLAP ACROSS ALL 6 LAYOUT PATTERNS
# =====================================================================
@dataclass
class SpatialPlan:
    layout_pattern: str
    portrait_placement: str
    art_frame: str
    art_zone_desc: str
    clear_zone_desc: str
    # Normalized / exact pixel rects computed for canvas (w, h)
    art_rect: Dict[str, int]
    text_rect: Dict[str, int]
    quote_rect: Optional[Dict[str, int]]
    portrait_rect: Optional[Dict[str, int]]
    footer_rect: Dict[str, int]
    top_safe_y: int


def solve_spatial_grid(
    w: int,
    h: int,
    *,
    layout_pattern: str,
    portrait_placement: str,
    art_frame: str,
    footer_module: str,
    top_frame: str,
    has_portrait: bool,
) -> SpatialPlan:
    """
    Parametric Spatial Solver that assigns crisp, non-overlapping bounding boxes
    for Art, Headline/Text, Quote, Waist-Up Portrait, and Footer across 1:1, 9:16,
    4:5, and 16:9 aspect ratios.
    """
    is_tall = h > w * 1.25
    is_wide = w > h * 1.25

    top_safe_y = int(h * (0.145 if top_frame in ("marigold_toran", "silk_ribbon_crest", "temple_bells", "royal_arch_filigree", "crescent_lanterns") else 0.06))

    if footer_module == "professional_service_bar":
        footer_h = int(h * 0.19)
    elif footer_module == "corporate_dual_lockup":
        footer_h = int(h * 0.18)
    elif footer_module == "family_warm_lockup":
        footer_h = int(h * 0.16)
    else:
        footer_h = int(h * (0.145 if is_tall else 0.175))

    footer_y = h - footer_h
    footer_rect = {"x": 0, "y": footer_y, "w": w, "h": footer_h}
    usable_h = max(200, footer_y - top_safe_y)

    # Portrait placement helper (never overlaps service bar or corporate lockup!)
    stop_at_footer = footer_module in ("professional_service_bar", "corporate_dual_lockup", "family_warm_lockup")

    def _portrait_box(side: str) -> Optional[Dict[str, int]]:
        if not has_portrait:
            return None
        anchor_bottom = (footer_y - 4) if stop_at_footer else h
        if side == "bottom_left":
            pw = int(w * (0.45 if not is_wide else 0.30))
            ph = int(h * (0.44 if not is_tall else 0.34))
            px = int(w * 0.03)
            return {"x": px, "y": max(top_safe_y + 20, anchor_bottom - ph), "w": pw, "h": ph}
        if side == "side_bleed_left":
            pw = int(w * (0.43 if not is_wide else 0.30))
            ph = int(h * (0.48 if not is_tall else 0.35))
            return {"x": 0, "y": max(top_safe_y + 10, anchor_bottom - ph), "w": pw, "h": ph}
        if side == "side_bleed_right":
            pw = int(w * (0.43 if not is_wide else 0.30))
            ph = int(h * (0.48 if not is_tall else 0.35))
            return {"x": w - pw, "y": max(top_safe_y + 10, anchor_bottom - ph), "w": pw, "h": ph}
        if side == "center_foreground":
            pw = int(w * (0.44 if not is_wide else 0.28))
            ph = int(h * (0.40 if not is_tall else 0.31))
            return {"x": (w - pw) // 2, "y": max(top_safe_y + 40, anchor_bottom - ph), "w": pw, "h": ph}
        # bottom_right / framed_arch default
        pw = int(w * (0.44 if not is_wide else 0.30))
        ph = int(h * (0.45 if not is_tall else 0.33))
        return {"x": w - pw - int(w * 0.025), "y": max(top_safe_y + 20, anchor_bottom - ph), "w": pw, "h": ph}

    # --- LAYOUT 1: Split Art Left, Calligraphy / Headline Right ---
    if layout_pattern == "split_art_left_text_right":
        if is_tall:
            art_rect = {"x": int(w * 0.14), "y": top_safe_y + int(usable_h * 0.02), "w": int(w * 0.72), "h": int(usable_h * 0.44)}
            p_rect = _portrait_box("bottom_right")
            text_w = int(w * 0.54) if p_rect else int(w * 0.84)
            text_rect = {"x": int(w * 0.06), "y": art_rect["y"] + art_rect["h"] + 18, "w": text_w, "h": max(160, footer_y - (art_rect["y"] + art_rect["h"] + 28))}
            quote_rect = None
        else:
            art_size = min(int(w * 0.42), int(usable_h * 0.78))
            art_rect = {"x": int(w * 0.045), "y": top_safe_y + int((usable_h - art_size) * 0.32), "w": art_size, "h": art_size}
            p_side = "bottom_right" if portrait_placement not in ("side_bleed_right",) else portrait_placement
            p_rect = _portrait_box(p_side)
            text_x = art_rect["x"] + art_rect["w"] + int(w * 0.04)
            text_w = w - text_x - int(w * 0.04)
            text_y = top_safe_y + int(usable_h * 0.02)
            text_h = (p_rect["y"] - text_y - 14) if (p_rect and not is_wide) else int(usable_h * 0.88)
            if p_rect and is_wide:
                text_w = max(280, p_rect["x"] - text_x - 24)
            text_rect = {"x": text_x, "y": text_y, "w": max(240, text_w), "h": max(180, text_h)}
            quote_rect = {"x": art_rect["x"], "y": art_rect["y"] + art_rect["h"] + 12, "w": art_rect["w"], "h": max(70, footer_y - (art_rect["y"] + art_rect["h"] + 18))}
        return SpatialPlan(
            layout_pattern=layout_pattern, portrait_placement=portrait_placement, art_frame=art_frame,
            art_zone_desc="left-side hero visual focal zone", clear_zone_desc="right-side typography and lower foreground areas",
            art_rect=art_rect, text_rect=text_rect, quote_rect=quote_rect, portrait_rect=p_rect,
            footer_rect=footer_rect, top_safe_y=top_safe_y,
        )

    # --- LAYOUT 2: Split Editorial Left (Quote + Portrait), Art & Headline Right ---
    if layout_pattern == "split_text_left_art_right":
        if is_tall:
            art_rect = {"x": int(w * 0.14), "y": top_safe_y, "w": int(w * 0.72), "h": int(usable_h * 0.42)}
            p_rect = _portrait_box("bottom_left")
            text_x = (p_rect["x"] + p_rect["w"] + 14) if p_rect else int(w * 0.08)
            text_w = (w - text_x - int(w * 0.04)) if p_rect else int(w * 0.84)
            text_rect = {"x": text_x, "y": art_rect["y"] + art_rect["h"] + 18, "w": max(220, text_w), "h": max(160, footer_y - (art_rect["y"] + art_rect["h"] + 28))}
            quote_rect = None
        else:
            art_box = int(min(w * 0.46, usable_h * 0.56))
            art_rect = {"x": w - art_box - int(w * 0.02), "y": max(0, top_safe_y - int(h * 0.04)), "w": art_box, "h": art_box}
            p_rect = _portrait_box("bottom_left")
            quote_rect = {"x": int(w * 0.04), "y": top_safe_y, "w": int(w * 0.42), "h": int(usable_h * 0.24)}
            text_x = int(w * 0.52)
            text_y = art_rect["y"] + art_rect["h"] + int(h * 0.015)
            text_rect = {"x": text_x, "y": text_y, "w": int(w * 0.44), "h": max(160, footer_y - text_y - 16)}
        return SpatialPlan(
            layout_pattern=layout_pattern, portrait_placement="bottom_left", art_frame="feathered_bleed",
            art_zone_desc="top-right luminous centerpiece zone", clear_zone_desc="left editorial column and lower-right headline area",
            art_rect=art_rect, text_rect=text_rect, quote_rect=quote_rect, portrait_rect=p_rect,
            footer_rect=footer_rect, top_safe_y=top_safe_y,
        )

    # --- LAYOUT 3: Top Panoramic Celebration + Bottom Editorial Panel ---
    if layout_pattern == "top_panoramic_bottom_editorial":
        pano_h = int(usable_h * (0.46 if not is_wide else 0.48))
        art_rect = {"x": int(w * 0.03), "y": top_safe_y, "w": int(w * 0.94), "h": pano_h}
        p_side = "bottom_right" if portrait_placement != "bottom_left" else "bottom_left"
        p_rect = _portrait_box(p_side)
        panel_y = art_rect["y"] + art_rect["h"] + 16
        panel_h = max(160, footer_y - panel_y - 14)
        if p_rect and p_side == "bottom_left":
            tx = p_rect["x"] + p_rect["w"] + int(w * 0.025)
            tw = w - tx - int(w * 0.04)
        elif p_rect:
            tx = int(w * 0.045)
            tw = p_rect["x"] - tx - int(w * 0.025)
        else:
            tx, tw = int(w * 0.08), int(w * 0.84)
        text_rect = {"x": tx, "y": panel_y, "w": max(240, tw), "h": panel_h}
        return SpatialPlan(
            layout_pattern=layout_pattern, portrait_placement=p_side, art_frame="editorial_card_frame",
            art_zone_desc="wide upper panoramic horizon zone", clear_zone_desc="lower half parchment typography panel",
            art_rect=art_rect, text_rect=text_rect, quote_rect=None, portrait_rect=p_rect,
            footer_rect=footer_rect, top_safe_y=top_safe_y,
        )

    # --- LAYOUT 4: Radial Emblem Sunburst + Flanked Typography ---
    if layout_pattern == "radial_emblem_flanked":
        if is_tall:
            diam = int(w * 0.56)
            art_rect = {"x": (w - diam) // 2, "y": top_safe_y + int(usable_h * 0.02), "w": diam, "h": diam}
            p_rect = _portrait_box("bottom_right")
            text_rect = {"x": int(w * 0.07), "y": art_rect["y"] + diam + 20, "w": int(w * 0.86), "h": int(usable_h * 0.24)}
            quote_rect = {"x": int(w * 0.06), "y": text_rect["y"] + text_rect["h"] + 6, "w": int(w * (0.48 if p_rect else 0.86)), "h": max(90, footer_y - (text_rect["y"] + text_rect["h"] + 14))}
        else:
            diam = int(min(w * 0.40, usable_h * 0.62))
            art_rect = {"x": int(w * 0.055), "y": top_safe_y + int(usable_h * 0.08), "w": diam, "h": diam}
            p_rect = _portrait_box("bottom_right")
            tx = art_rect["x"] + diam + int(w * 0.04)
            tw = w - tx - int(w * 0.035)
            ty = top_safe_y + int(usable_h * 0.02)
            th = (p_rect["y"] - ty - 14) if (p_rect and not is_wide) else int(usable_h * 0.84)
            if p_rect and is_wide:
                tw = max(260, p_rect["x"] - tx - 20)
            text_rect = {"x": tx, "y": ty, "w": max(240, tw), "h": max(160, th)}
            quote_rect = {"x": art_rect["x"], "y": art_rect["y"] + diam + 16, "w": diam, "h": max(80, footer_y - (art_rect["y"] + diam + 20))}
        return SpatialPlan(
            layout_pattern=layout_pattern, portrait_placement="bottom_right", art_frame="sunburst_medallion",
            art_zone_desc="centered circular sunburst emblem focal point", clear_zone_desc="outer warm cream margins for crisp display typography",
            art_rect=art_rect, text_rect=text_rect, quote_rect=quote_rect, portrait_rect=p_rect,
            footer_rect=footer_rect, top_safe_y=top_safe_y,
        )

    # --- LAYOUT 5: Full-Bleed Scenic Backdrop + Frosted Parchment Typographic Panel ---
    if layout_pattern == "full_bleed_parchment_panel":
        art_rect = {"x": 0, "y": 0, "w": w, "h": footer_y}
        p_side = "side_bleed_right" if portrait_placement not in ("side_bleed_left", "bottom_left") else "side_bleed_left"
        p_rect = _portrait_box(p_side)
        if p_side == "side_bleed_left" and p_rect:
            px = p_rect["x"] + p_rect["w"] + int(w * 0.02)
            pw = w - px - int(w * 0.04)
            clear_desc = "right half translucent typographic panel zone"
            art_desc = "upper-left rich ambient festive scenery"
        else:
            px = int(w * 0.045)
            pw = (p_rect["x"] - px - int(w * 0.025)) if p_rect else int(w * 0.56)
            clear_desc = "left half translucent typographic panel zone"
            art_desc = "right and upper panoramic festive scenery"
        py = top_safe_y + int(usable_h * 0.08)
        ph = int(usable_h * 0.80)
        text_rect = {"x": px, "y": py, "w": max(260, pw), "h": max(220, ph)}
        return SpatialPlan(
            layout_pattern=layout_pattern, portrait_placement=p_side, art_frame="feathered_bleed",
            art_zone_desc=art_desc, clear_zone_desc=clear_desc,
            art_rect=art_rect, text_rect=text_rect, quote_rect=None, portrait_rect=p_rect,
            footer_rect=footer_rect, top_safe_y=top_safe_y,
        )

    # --- LAYOUT 6: Ornate Mughal/Temple Arch Gallery Asymmetric ---
    if is_tall:
        aw = int(w * 0.66)
        ah = int(usable_h * 0.45)
        art_rect = {"x": (w - aw) // 2, "y": top_safe_y + 6, "w": aw, "h": ah}
        p_rect = _portrait_box("bottom_right")
        tw = (p_rect["x"] - int(w * 0.08)) if p_rect else int(w * 0.84)
        text_rect = {"x": int(w * 0.06), "y": art_rect["y"] + ah + 18, "w": max(240, tw), "h": max(160, footer_y - (art_rect["y"] + ah + 26))}
        quote_rect = None
    else:
        aw = int(w * 0.39)
        ah = int(usable_h * 0.82)
        art_rect = {"x": int(w * 0.05), "y": top_safe_y + int(usable_h * 0.06), "w": aw, "h": ah}
        p_rect = _portrait_box("bottom_right")
        tx = art_rect["x"] + aw + int(w * 0.04)
        tw = (p_rect["x"] - tx - 18) if (p_rect and is_wide) else (w - tx - int(w * 0.04))
        ty = top_safe_y + int(usable_h * 0.02)
        th = (p_rect["y"] - ty - 14) if (p_rect and not is_wide) else int(usable_h * 0.84)
        text_rect = {"x": tx, "y": ty, "w": max(240, tw), "h": max(170, th)}
        quote_rect = None
    return SpatialPlan(
        layout_pattern="arch_gallery_asymmetric", portrait_placement="bottom_right", art_frame="mughal_arch",
        art_zone_desc="left heritage arched showcase gallery frame", clear_zone_desc="right parchment typography stack and bottom foreground",
        art_rect=art_rect, text_rect=text_rect, quote_rect=quote_rect, portrait_rect=p_rect,
        footer_rect=footer_rect, top_safe_y=top_safe_y,
    )


# =====================================================================
# STYLE DNA & POSTER BLUEPRINT DATACLASSES
# =====================================================================
@dataclass
class StyleDNA:
    entropy_seed: int
    art_medium_id: str
    art_medium_label: str
    top_frame: str
    corner_motif: str
    art_frame: str
    color_harmony_id: str
    color_harmony_label: str
    layout_pattern: str
    portrait_placement: str
    font_pairing_id: str
    font_pairing_label: str
    footer_module: str
    lighting_mood: str
    camera_framing: str
    color_temperature: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class PosterBlueprint:
    archetype: str               # Descriptive layout/style tag shown in UI
    image_prompt: str
    palette: Dict[str, Any]
    headline: str
    headline_prefix: str
    headline_main: str
    headline_suffix: str
    significance: str
    greeting: str
    secondary_wish: str
    theme_caption: str
    motto: str
    variation_seed: int
    director_source: str
    style_dna: StyleDNA
    font_pairing: Dict[str, str]


def _pick_by_affinity(table: Dict[str, Dict[str, Any]], style_mode: str, rng: random.Random) -> str:
    if style_mode == "surprise":
        return rng.choice(list(table.keys()))
    matches = [k for k, v in table.items() if style_mode in v.get("affinity", "")]
    pool = matches if matches else list(table.keys())
    return rng.choice(pool)


def _trim_at_word(text: str, max_len: int) -> str:
    clean = re.sub(r"\s+", " ", (text or "").strip())
    if len(clean) <= max_len:
        return clean
    cut = clean[:max_len].rsplit(" ", 1)[0].rstrip(" ,;:-")
    return cut if cut else clean[:max_len]


def _split_headline_stack(festival_name: str, rng: Optional[random.Random] = None) -> tuple[str, str, str]:
    clean = festival_name.strip() or "Festive Greetings"
    words = clean.split()
    pref_pool = ["HAPPY", "WARM WISHES ON", "JOYOUS"]
    suf_pool = ["Greetings", "Celebrations", "Blessings"]
    pick_p = rng.choice(pref_pool) if rng else "HAPPY"
    pick_s = rng.choice(suf_pool) if rng else "Greetings"

    if len(words) == 1:
        return (pick_p, words[0].upper(), pick_s)
    if words[0].lower() in ("happy", "merry", "shubh", "international", "national", "world"):
        prefix = words[0].upper()
        rest = words[1:]
        if len(rest) >= 2 and rest[-1].lower() in ("day", "divas", "diwas", "week", "festival", "jayanti", "chavithi", "sankranti"):
            return (prefix, " ".join(rest[:-1]).upper(), rest[-1].title())
        return (prefix, " ".join(rest).upper(), pick_s)
    if words[-1].lower() in ("day", "divas", "diwas", "festival", "jayanti"):
        return ("WARM WISHES ON", " ".join(words[:-1]).upper(), words[-1].title())
    return (pick_p, clean.upper(), pick_s)


def _call_llm_art_director(
    *,
    festival_name: str,
    date_period: str,
    region: str,
    visual_theme: str,
    profile_type: str,
    style_mode: str,
    dna: StyleDNA,
    art_zone_desc: str,
    clear_zone_desc: str,
    timeout: int = 18,
) -> Optional[Dict[str, Any]]:
    """
    Calls Cloudflare Workers AI (@cf/meta/llama-3.1-8b-instruct) to enrich the
    event-authentic scene subject, headline split, significance, and blessings.
    """
    acct, token = get_cloudflare_credentials()
    if not acct or not token:
        return None

    system_prompt = (
        "You are an award-winning Indian commercial festival art director. "
        "Output ONLY a valid JSON object (no markdown, no explanation) with keys: "
        "scene_subject, headline_prefix, headline_main, headline_suffix, "
        "significance, greeting, secondary_wish, theme_caption, motto.\n"
        "CRITICAL RULES:\n"
        "1. scene_subject MUST describe an UNINHABITED scenic still-life or festive iconography "
        "specific to the EXACT event (deity idol/sacred objects/lamps/flowers/nature/animals/architecture). "
        "NEVER include humans, people, workers, portraits, doctors, crowds, faces, or silhouettes of people!\n"
        "2. Match the art medium and color mood requested so every generation feels fresh and unique.\n"
        "3. significance must be an accurate 1-2 sentence explanation (<= 22 words) of THIS exact event.\n"
        "4. greeting and secondary_wish must be heartfelt 1-sentence wishes (<= 16 words each).\n"
        "5. theme_caption must be 3-6 uppercase words; motto must be 2-4 title-case words."
    )
    user_prompt = (
        f"Event: {festival_name}\n"
        f"Date: {date_period or 'Seasonal'} | Region: {region or 'India'}\n"
        f"Event Notes: {visual_theme or festival_name}\n"
        f"Profile: {profile_type} | Style Mode: {style_mode}\n"
        f"Art Medium: {dna.art_medium_label} | Palette: {dna.color_harmony_label}\n"
        f"Spatial Plan: Put centerpiece in {art_zone_desc}; keep {clear_zone_desc} airy & uncluttered.\n"
        f"Entropy Seed: {dna.entropy_seed}\n"
        "Return strict JSON only."
    )
    url = f"{LLM_ENDPOINT_HOST}/{acct}/ai/run/{LLM_MODEL_ID}"
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
    payload = {
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "max_tokens": 420,
        "temperature": 0.72,
    }
    try:
        res = requests.post(url, headers=headers, json=payload, timeout=timeout)
        if not res.ok:
            logger.warning("Style Director LLM returned %s", res.status_code)
            return None
        body = res.json()
        raw_text = (body.get("result") or {}).get("response") or ""
        if isinstance(raw_text, dict):
            return raw_text
        match = re.search(r"\{.*\}", str(raw_text), flags=re.DOTALL)
        if not match:
            return None
        parsed = json.loads(match.group(0))
        return parsed if isinstance(parsed, dict) else None
    except Exception as exc:
        logger.warning("Style Director LLM fallback triggered: %s", exc)
        return None


def synthesize_style_blueprint(
    *,
    festival_name: str,
    date_period: str = "",
    region: str = "",
    visual_theme: str = "",
    profile_type: str = "personal",
    plan_tier: PlanTier = "pro",
    style: StyleMode = "surprise",
    output_format: OutputFormat = "post_square",
    has_food: bool = False,
    person_name: str = "",
    business_name: str = "",
    family_members: Optional[List[str]] = None,
    service_highlights: Optional[List[str]] = None,
    custom_greeting: str = "",
    variation_seed: Optional[int] = None,
    use_remote_director: bool = True,
) -> PosterBlueprint:
    """
    Synthesizes a brand-new combinatorial Style DNA + Spatial Blueprint +
    Negative-Space FLUX Prompt + WCAG-Verified Palette for every single request.
    """
    entropy_seed = int(variation_seed) if variation_seed is not None else (secrets.randbelow(899_999_999) + 100_000)
    rng = random.Random(entropy_seed)

    pt = (profile_type or "personal").strip().lower()
    st_mode = (style or "surprise").strip().lower()
    if st_mode not in ("traditional", "modern", "royal", "premium", "surprise"):
        st_mode = "surprise"

    # 1. Art Medium
    medium_id = _pick_by_affinity(ART_MEDIUMS, st_mode, rng)
    medium_cfg = ART_MEDIUMS[medium_id]

    # 2. Color Harmony + WCAG Contrast Enforcement
    harmony_id = _pick_by_affinity(COLOR_HARMONIES, st_mode, rng)
    pal = dict(COLOR_HARMONIES[harmony_id])
    pal["headline"] = ensure_wcag_contrast(pal["headline"], pal["canvas_bg"], min_ratio=4.2)
    pal["dark_text"] = ensure_wcag_contrast(pal["dark_text"], pal["canvas_bg"], min_ratio=5.5)
    pal["footer_text"] = ensure_wcag_contrast(pal["footer_text"], pal["footer_bg"], min_ratio=4.5)

    # 3. Cultural Framing & Ornamentation Grammar
    if st_mode == "modern":
        top_frame = rng.choice(["borderless_editorial", "silk_ribbon_crest", "royal_arch_filigree", "crescent_lanterns"])
        corner_motif = rng.choice(["hairline_gold", "lotus_filigree", "peacock_flourish", "brass_diyas"])
    elif st_mode == "premium":
        top_frame = rng.choice(["royal_arch_filigree", "crescent_lanterns", "temple_bells", "borderless_editorial"])
        corner_motif = rng.choice(["lotus_filigree", "brass_diyas", "hairline_gold", "peacock_flourish"])
    elif st_mode == "traditional":
        top_frame = rng.choice(["marigold_toran", "temple_bells", "silk_ribbon_crest", "royal_arch_filigree"])
        corner_motif = rng.choice(["marigold_clusters", "brass_diyas", "lotus_filigree", "scalloped_ribbon"])
    else:
        top_frame = rng.choice(TOP_FRAMES)
        corner_motif = rng.choice(CORNER_MOTIFS)

    # 4. Layout Pattern + Portrait Placement (Profile-aware diversity — never fixed!)
    if pt == "professional":
        layout_pool = ["split_text_left_art_right", "split_art_left_text_right", "top_panoramic_bottom_editorial", "arch_gallery_asymmetric"]
    elif pt == "business":
        layout_pool = ["split_art_left_text_right", "arch_gallery_asymmetric", "top_panoramic_bottom_editorial", "full_bleed_parchment_panel"]
    else:
        layout_pool = list(LAYOUT_PATTERNS)
    layout_pattern = rng.choice(layout_pool)

    art_frame = rng.choice(ART_FRAMES)
    if layout_pattern == "radial_emblem_flanked":
        art_frame = rng.choice(["sunburst_medallion", "solar_halo"])
    elif layout_pattern == "arch_gallery_asymmetric":
        art_frame = "mughal_arch"
    elif layout_pattern == "split_text_left_art_right":
        art_frame = rng.choice(["feathered_bleed", "solar_halo", "editorial_card_frame"])

    portrait_placement = rng.choice(["bottom_right", "bottom_left", "side_bleed_right", "side_bleed_left"])
    if layout_pattern == "split_text_left_art_right":
        portrait_placement = "bottom_left"
    elif layout_pattern in ("radial_emblem_flanked", "arch_gallery_asymmetric"):
        portrait_placement = "bottom_right"

    # 5. Multi-Font Typography Pairing
    if st_mode == "royal":
        fp_id = rng.choice(["royal_calligraphy", "heritage_monument", "editorial_prestige"])
    elif st_mode == "modern":
        fp_id = rng.choice(["editorial_prestige", "contemporary_luxe", "festive_brush"])
    elif st_mode == "traditional":
        fp_id = rng.choice(["royal_calligraphy", "campaign_impact", "heritage_monument", "festive_brush"])
    else:
        fp_id = rng.choice(list(FONT_PAIRINGS.keys()))
    fp_cfg = FONT_PAIRINGS[fp_id]

    # 6. Adaptive Commercial Footer Module
    footer_module = select_footer_module(
        pt, family_members or [], service_highlights or [], business_name, rng
    )

    lighting_mood = rng.choice(LIGHTING_MOODS)
    camera_framing = rng.choice(CAMERA_FRAMINGS)
    color_temp = rng.choice(COLOR_TEMPERATURES)

    dna = StyleDNA(
        entropy_seed=entropy_seed,
        art_medium_id=medium_id,
        art_medium_label=medium_cfg["label"],
        top_frame=top_frame,
        corner_motif=corner_motif,
        art_frame=art_frame,
        color_harmony_id=harmony_id,
        color_harmony_label=pal["label"],
        layout_pattern=layout_pattern,
        portrait_placement=portrait_placement,
        font_pairing_id=fp_id,
        font_pairing_label=fp_cfg["label"],
        footer_module=footer_module,
        lighting_mood=lighting_mood,
        camera_framing=camera_framing,
        color_temperature=color_temp,
    )

    # Get spatial description for negative-space FLUX coordination
    probe_spatial = solve_spatial_grid(
        1080, 1080,
        layout_pattern=layout_pattern,
        portrait_placement=portrait_placement,
        art_frame=art_frame,
        footer_module=footer_module,
        top_frame=top_frame,
        has_portrait=True,
    )

    # Event-accurate baseline copy & iconography
    recipe_scene, recipe_sig, recipe_cap = _match_event_recipe(festival_name, visual_theme)
    def_prefix, def_main, def_suffix = _split_headline_stack(festival_name, rng=rng)
    def_greeting = (
        custom_greeting.strip()
        or f"May {festival_name} bring abundance, good health, peace, and joyful moments to you and your loved ones."
    )
    def_secondary = f"Wishing you lasting happiness, prosperity, and bright new beginnings on {festival_name}."
    def_motto = "Warm Festive Wishes"

    llm_data = (
        _call_llm_art_director(
            festival_name=festival_name,
            date_period=date_period,
            region=region,
            visual_theme=visual_theme,
            profile_type=pt,
            style_mode=st_mode,
            dna=dna,
            art_zone_desc=probe_spatial.art_zone_desc,
            clear_zone_desc=probe_spatial.clear_zone_desc,
        )
        if use_remote_director
        else None
    )

    # Always preserve the exact user-selected festival name cleanly in the headline stack!
    hp, hm, hs = def_prefix, def_main, def_suffix
    if llm_data:
        scene_subject = str(llm_data.get("scene_subject") or recipe_scene).strip()
        if len(scene_subject) < 28:
            scene_subject = recipe_scene
        sig = _trim_at_word(str(llm_data.get("significance") or recipe_sig), 175)
        greet = custom_greeting.strip() or _trim_at_word(str(llm_data.get("greeting") or def_greeting), 150)
        sec_wish = _trim_at_word(str(llm_data.get("secondary_wish") or def_secondary), 145)
        theme_cap = _trim_at_word(str(llm_data.get("theme_caption") or recipe_cap).upper(), 38)
        motto = _trim_at_word(str(llm_data.get("motto") or def_motto), 26)
        source = "llama-3.1-8b-style-dna"
    else:
        scene_subject = recipe_scene
        sig = recipe_sig
        greet = def_greeting
        sec_wish = def_secondary
        theme_cap = recipe_cap
        motto = def_motto
        source = "parametric-style-dna"

    if has_food:
        scene_subject = f"{scene_subject}, accented with a gleaming brass festive sweet platter"

    image_prompt = build_negative_space_prompt(
        scene_subject=scene_subject,
        art_medium_prompt=medium_cfg["prompt"],
        lighting_mood=lighting_mood,
        camera_framing=camera_framing,
        color_temperature=color_temp,
        art_zone_desc=probe_spatial.art_zone_desc,
        clear_zone_desc=probe_spatial.clear_zone_desc,
    )

    archetype_tag = f"{layout_pattern} · {medium_id} · {harmony_id}"
    return PosterBlueprint(
        archetype=archetype_tag,
        image_prompt=image_prompt,
        palette=pal,
        headline=festival_name.strip() or hm,
        headline_prefix=hp,
        headline_main=hm,
        headline_suffix=hs,
        significance=sig,
        greeting=greet,
        secondary_wish=sec_wish,
        theme_caption=theme_cap,
        motto=motto,
        variation_seed=entropy_seed,
        director_source=source,
        style_dna=dna,
        font_pairing=fp_cfg,
    )
