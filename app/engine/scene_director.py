from __future__ import annotations

import json
import logging
import os
import random
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List, Literal, Optional

import requests

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[2]
ENV_PATH = BASE_DIR / ".env"

LLM_ENDPOINT_HOST = "https://api.cloudflare.com/client/v4/accounts"
LLM_MODEL_ID = "@cf/meta/llama-3.1-8b-instruct"

StyleVariant = Literal["traditional", "modern", "royal", "premium"]
PlanTier = Literal["free", "basic", "pro"]
OutputFormat = Literal["post_square", "status_story", "print_banner", "editorial_card"]
ArchetypeKey = Literal["leader_campaign", "professional_editorial", "business_heritage"]

CAMERA_VARIATIONS = [
    "bright warm daylight studio photography with soft golden sunbeams and crisp foreground details",
    "warm sunlit ivory parchment commercial illustration with intricate cultural textures and glowing brass highlights",
    "vibrant golden-hour editorial composition with luminous warm depth and refined Indian festive atmosphere",
    "high-key commercial festive tabletop still-life with rich natural flowers, glowing brass lamps, and crisp clarity",
]

# Bright, warm, print-ready Indian commercial palettes per Archetype & Style
ARCHETYPE_PALETTES: Dict[str, Dict[str, Dict[str, Any]]] = {
    "leader_campaign": {
        "traditional": {
            "canvas_bg": "#FEF4DC",
            "canvas_warm": "#F7DFB2",
            "primary": "#DF5A0E",      # Vibrant festive saffron-orange (Ref #1)
            "secondary": "#1A7A42",    # Auspicious emerald green
            "headline": "#DF5A0E",
            "dark_text": "#1E1916",
            "footer_bg": "#DF5A0E",
            "footer_text": "#FFFFFF",
            "accent_gold": "#D99B16",
            "dark_mode": False,
        },
        "modern": {
            "canvas_bg": "#F7F9FC",
            "canvas_warm": "#E7EEF8",
            "primary": "#1D4ED8",
            "secondary": "#0F766E",
            "headline": "#1E3A8A",
            "dark_text": "#0F172A",
            "footer_bg": "#1E3A8A",
            "footer_text": "#FFFFFF",
            "accent_gold": "#D97706",
            "dark_mode": False,
        },
        "royal": {
            "canvas_bg": "#FDF3E7",
            "canvas_warm": "#F4D9B8",
            "primary": "#9F1239",      # Royal crimson
            "secondary": "#B45309",    # Antique gold
            "headline": "#881337",
            "dark_text": "#231218",
            "footer_bg": "#881337",
            "footer_text": "#FFF8E7",
            "accent_gold": "#D49B2A",
            "dark_mode": False,
        },
        "premium": {
            "canvas_bg": "#151226",
            "canvas_warm": "#2B1844",
            "primary": "#F5C451",
            "secondary": "#E11D48",
            "headline": "#F5C451",
            "dark_text": "#F8F5FF",
            "footer_bg": "#7F1D1D",
            "footer_text": "#FFFBEB",
            "accent_gold": "#F5C451",
            "dark_mode": True,
        },
    },
    "professional_editorial": {
        "traditional": {
            "canvas_bg": "#FCFBF7",
            "canvas_warm": "#F3EFE4",
            "primary": "#0E4D3A",      # Deep clinical emerald (Ref #2 Dr. Rohith)
            "secondary": "#C69738",    # Refined brushed gold
            "tint_bg": "#E6F1EC",
            "headline": "#0E4D3A",
            "dark_text": "#1F2E28",
            "muted_text": "#4D5F57",
            "footer_bg": "#0B3D2E",
            "footer_text": "#F4FBF8",
            "accent_gold": "#C69738",
            "dark_mode": False,
        },
        "modern": {
            "canvas_bg": "#FAFBFD",
            "canvas_warm": "#EEF2F8",
            "primary": "#0F3D5E",      # Deep specialist navy-teal
            "secondary": "#C8963E",
            "tint_bg": "#E7F0F7",
            "headline": "#0F3D5E",
            "dark_text": "#182738",
            "muted_text": "#4B5E73",
            "footer_bg": "#0B2E47",
            "footer_text": "#F5F9FC",
            "accent_gold": "#C8963E",
            "dark_mode": False,
        },
        "royal": {
            "canvas_bg": "#FCF9F4",
            "canvas_warm": "#F5EAD8",
            "primary": "#5B1848",      # Royal plum
            "secondary": "#C9962C",
            "tint_bg": "#F4E9F1",
            "headline": "#5B1848",
            "dark_text": "#2B1424",
            "muted_text": "#63445A",
            "footer_bg": "#461137",
            "footer_text": "#FDF7FB",
            "accent_gold": "#C9962C",
            "dark_mode": False,
        },
        "premium": {
            "canvas_bg": "#111622",
            "canvas_warm": "#1C2438",
            "primary": "#E2B857",
            "secondary": "#E2B857",
            "tint_bg": "#1A2233",
            "headline": "#F7E7B8",
            "dark_text": "#F1F5F9",
            "muted_text": "#CBD5E1",
            "footer_bg": "#090D16",
            "footer_text": "#F7E7B8",
            "accent_gold": "#E2B857",
            "dark_mode": True,
        },
    },
    "business_heritage": {
        "traditional": {
            "canvas_bg": "#FFF9E8",
            "canvas_warm": "#F8E3B8",
            "primary": "#A81622",      # Heritage crimson (Ref #3 Vijayadashami)
            "secondary": "#135D38",    # Deep auspicious forest green
            "headline": "#A81622",
            "dark_text": "#135D38",
            "muted_text": "#4A3A28",
            "footer_bg": "#FFFDF7",
            "footer_text": "#135D38",
            "accent_gold": "#C68B1B",
            "dark_mode": False,
        },
        "modern": {
            "canvas_bg": "#FAF8F2",
            "canvas_warm": "#EFE8D8",
            "primary": "#1E3A8A",
            "secondary": "#0F766E",
            "headline": "#1E3A8A",
            "dark_text": "#1E293B",
            "muted_text": "#475569",
            "footer_bg": "#FFFFFF",
            "footer_text": "#1E3A8A",
            "accent_gold": "#C68B1B",
            "dark_mode": False,
        },
        "royal": {
            "canvas_bg": "#FFF7E6",
            "canvas_warm": "#F3D7A6",
            "primary": "#881337",
            "secondary": "#92400E",
            "headline": "#881337",
            "dark_text": "#3B1822",
            "muted_text": "#6B4423",
            "footer_bg": "#FFFBF2",
            "footer_text": "#881337",
            "accent_gold": "#B88218",
            "dark_mode": False,
        },
        "premium": {
            "canvas_bg": "#171126",
            "canvas_warm": "#2C1838",
            "primary": "#F4C454",
            "secondary": "#E5B85B",
            "headline": "#F4C454",
            "dark_text": "#F8F3E6",
            "muted_text": "#D8C9B0",
            "footer_bg": "#211633",
            "footer_text": "#F4C454",
            "accent_gold": "#F4C454",
            "dark_mode": True,
        },
    },
}

# Strictly uninhabited scenic still-life iconography recipes (ZERO humans/people!)
EVENT_SCENE_RECIPES: List[tuple[tuple[str, ...], str, str, str]] = [
    (
        ("christmas", "xmas"),
        "snow-dusted evergreen Christmas tree richly decorated with golden jingle bells, crimson ribbons and warm glowing star, glistening glass ornaments, miniature illuminated wooden manger nativity creche with golden starlight rays, glowing pillar candles and pine cones on a warm bright sunlit ivory winter backdrop",
        "Christmas celebrates the birth of Jesus Christ, sharing the timeless spirit of love, peace, generosity, and warm family togetherness.",
        "PEACE, JOY & GOODWILL",
    ),
    (
        ("sankranti", "pongal", "bhogi", "kanuma", "harvest"),
        "overflowing hand-painted terracotta Pongali pot tied with fresh turmeric leaves and golden sugarcane stalks, vibrant floral Muggu rangoli on a sunlit courtyard, gleaming brass standing deepam lamp, colorful diamond kites soaring across a bright golden-cream sunrise sky over lush green rice paddy fields",
        "Makara Sankranti celebrates the sun's auspicious northward journey (Uttarayana) and honors nature, gratitude, and the joyous winter harvest.",
        "THE JOY OF GOLDEN HARVEST",
    ),
    (
        ("bathukamma",),
        "majestic 9-tiered conical Telangana Bathukamma floral tower crafted from bright yellow Thangedu, pink Gunugu, orange Banthi marigolds, and Gummadi flowers on an engraved brass plate topped with golden turmeric Gauramma and a lit earthen diya, surrounded by fresh jasmine garlands and brass lamps on a warm ivory background",
        "Bathukamma is Telangana's celebrated floral festival honoring Goddess Gauri, nature's beauty, unity, and prosperous homes.",
        "FLORAL PRIDE OF TELANGANA",
    ),
    (
        ("bonalu",),
        "ornate brass and turmeric-painted Bonam pot decorated with vermillion kumkum dots, fresh green neem leaf sprays, marigold flower garlands and a lit clay lamp on top, flanked by hanging brass temple bells on a warm sunlit ivory background",
        "Bonalu is Telangana's sacred Ashada Masam thanksgiving festival offered to Goddess Mahankali for family protection and well-being.",
        "DEVOTION & DIVINE PROTECTION",
    ),
    (
        ("diwali", "deepavali", "dhanteras", "karthika"),
        "ornate hand-painted terracotta and gleaming brass oil lamps (diyas) with radiant flames arranged around a vibrant lotus petal and marigold rangoli, brass platter of golden Indian laddoo sweets, warm festive golden bokeh on a bright sunlit cream backdrop",
        "Diwali celebrates the triumph of light over darkness and wisdom over ignorance, welcoming harmony and prosperity into every home.",
        "VICTORY OF LIGHT OVER DARKNESS",
    ),
    (
        ("ugadi", "gudi padwa", "new year"),
        "engraved brass bowl of traditional Ugadi Pachadi surrounded by green raw mangoes, white neem blossoms, golden jaggery cubes, tamarind, and a gleaming brass Kalasham pot topped with mango leaves and coconut tied with auspicious thread on a warm sunlit ivory background",
        "Ugadi heralds the Telugu and Kannada New Year, embracing life's six flavors with wisdom, resilience, and fresh auspicious beginnings.",
        "WELCOMING AN AUSPICIOUS NEW YEAR",
    ),
    (
        ("dussehra", "vijayadashami", "navratri", "durga"),
        "ornate golden ceremonial bow and quiver with glowing celestial arrows resting beside a gleaming brass standing deepam lamp, vibrant orange and yellow marigold garlands, sacred Jammi leaves, and golden temple archway silhouette on a warm sunlit cream parchment backdrop",
        "Vijayadashami commemorates the eternal triumph of dharma and courage over evil, inspiring bold milestones and prosperity.",
        "THE VICTORY OF GOOD OVER EVIL",
    ),
    (
        ("ganesh", "vinayaka"),
        "ornate golden Lord Ganesha sculptural idol adorned with fresh marigold garlands, golden crown, modak sweets platter, glowing brass hanging lamps and fresh pink lotus blossoms on a warm sunlit cream temple interior backdrop",
        "Vinayaka Chavithi honors Lord Ganesha, the harbinger of wisdom, auspicious beginnings, and the remover of obstacles.",
        "WISDOM & AUSPICIOUS BEGINNINGS",
    ),
    (
        ("holi",),
        "ornate brass bowls overflowing with vibrant organic gulal colors in magenta, turmeric yellow, peacock blue, and emerald, dynamic colorful powder splashes frozen in bright sunlit air, festive floral petals on a warm cream backdrop",
        "Holi celebrates the joyous arrival of spring, unity, forgiveness, and colorful harmony shared across communities.",
        "FESTIVAL OF COLORS & HARMONY",
    ),
    (
        ("eid", "ramzan", "bakrid", "milad"),
        "intricately pierced golden brass fanoos lanterns casting warm starlight patterns beside a luminous golden crescent moon, serene Islamic arched dome silhouette, and fresh white jasmine blossoms on a warm ivory-emerald sunlit backdrop",
        "Eid celebrates gratitude, compassion, generosity, and peaceful togetherness shared among family and community.",
        "PEACE, GRATITUDE & HARMONY",
    ),
    (
        ("pollution", "environment", "earth", "nature", "water", "ozone", "wildlife", "forest", "soil"),
        "pristine emerald-green forest landscape with a sparkling blue river, clean white wind turbines and glistening solar panels under a bright golden morning sky, lush green leaves and fresh blooming wildflowers, completely empty uninhabited nature vista",
        "This day raises vital awareness for industrial safety, clean air, and sustainable environmental stewardship for future generations.",
        "CLEAN AIR, SAFER TOMORROWS",
    ),
    (
        ("yoga", "health", "doctor", "nurse", "heart", "cancer", "diabetes", "nutrition", "mental", "blood"),
        "serene golden sunrise radiating behind a lush stylized lotus flower and sacred tree of life mandala over tranquil water, fresh botanical green leaves, glowing morning sunbeams on a warm bright ivory-saffron canvas, zero people",
        "This observance celebrates holistic wellness, mindful balance, preventive care, and gratitude for healthy living.",
        "WELLNESS, BALANCE & HARMONY",
    ),
    (
        ("independence", "republic", "army", "navy", "air force", "kargil", "vijay diwas", "patel", "gandhi", "ambedkar", "formation", "statehood"),
        "majestic ceremonial Indian monument archway bathed in warm sunrise light, flowing saffron-white-emerald silk ribbons, blooming pink lotuses, golden sunbeams breaking over bright clouds, completely uninhabited scenic architectural vista",
        "This proud national observance honors our shared heritage, constitutional values, courage, and collective progress.",
        "PRIDE, UNITY & PROGRESS",
    ),
]

# Strict regex patterns that strip ANY human/person words before sending prompt to FLUX
_FORBIDDEN_HUMAN_WORDS = re.compile(
    r"\b(humans?|people|persons?|portraits?|workers?|factory\s+workers?|officials?|men|man|women|woman|"
    r"boys?|girls?|child|children|kids?|doctors?|nurses?|leaders?|politicians?|devotees?|crowds?|"
    r"faces?|figures?|standing\s+figure|silhouettes?\s+of\s+(?:a\s+)?(?:person|man|woman|people)|"
    r"santa\s+claus|angels?|family\s+members?|smiling|wearing|hard\s+hat|helmet)\b",
    flags=re.IGNORECASE,
)


def sanitize_flux_prompt(raw_prompt: str) -> str:
    """
    Guarantees FLUX NEVER draws an unwanted fake human/person or garbled letters
    into the background behind the user's real uploaded portrait.
    """
    cleaned = _FORBIDDEN_HUMAN_WORDS.sub("", raw_prompt)
    cleaned = re.sub(r"\b(greeting\s+poster|festival\s+poster|poster\s+text|banner\s+text|text\s+space)\b", "scenic still life", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ,.;")
    guard = (
        " Strictly uninhabited empty scenic still-life artwork only, "
        "ZERO people, NO humans, NO faces, NO workers, NO crowds, NO figures, "
        "strictly ZERO text, NO letters, NO words, NO logos, NO watermarks."
    )
    return (cleaned + "." + guard)[:1950]


def resolve_archetype(profile_type: str) -> ArchetypeKey:
    pt = (profile_type or "personal").strip().lower()
    if pt == "professional":
        return "professional_editorial"
    if pt == "business":
        return "business_heritage"
    # personal & organization map to Archetype A (Individual / Public Leader Campaign)
    return "leader_campaign"


@dataclass
class PosterBlueprint:
    archetype: ArchetypeKey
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


def _load_env_file() -> None:
    if not ENV_PATH.exists():
        return
    for raw in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and k not in os.environ:
            os.environ[k] = v


def _get_llm_credentials() -> tuple[str, str]:
    _load_env_file()
    account_id = (os.getenv("CLOUDFLARE_ACCOUNT_ID") or os.getenv("BACKDROP_ACCOUNT_ID") or "").strip()
    api_token = (os.getenv("CLOUDFLARE_API_TOKEN") or os.getenv("BACKDROP_API_TOKEN") or "").strip()
    return account_id, api_token


def _split_headline_stack(festival_name: str) -> tuple[str, str, str]:
    """Splits a festival name into (prefix, bold_main, script_suffix) for commercial display lockups."""
    clean = festival_name.strip()
    words = clean.split()
    if len(words) == 1:
        return ("HAPPY", words[0].upper(), "Greetings")
    if words[0].lower() in ("happy", "merry", "shubh", "international", "national", "world"):
        prefix = words[0].upper()
        rest = words[1:]
        if len(rest) >= 2 and rest[-1].lower() in ("day", "divas", "diwas", "week", "festival", "jayanti", "chavithi", "sankranti"):
            return (prefix, " ".join(rest[:-1]).upper(), rest[-1].title())
        return (prefix, " ".join(rest).upper(), "Celebrations")
    if words[-1].lower() in ("day", "divas", "diwas", "festival", "jayanti"):
        return ("WARM WISHES ON", " ".join(words[:-1]).upper(), words[-1].title())
    return ("HAPPY", clean.upper(), "Greetings")


def _match_curated_recipe(festival_name: str, visual_theme: str) -> tuple[str, str, str]:
    haystack = f"{festival_name} {visual_theme}".lower()
    for keywords, scene, significance, caption in EVENT_SCENE_RECIPES:
        if any(k in haystack for k in keywords):
            return scene, significance, caption
    clean_theme = _FORBIDDEN_HUMAN_WORDS.sub("", visual_theme or "").strip()
    if clean_theme:
        scene = f"vibrant sunlit Indian cultural still-life featuring {clean_theme}, brass oil lamps, marigold petals and floral motifs on a bright warm ivory background"
    else:
        scene = f"vibrant sunlit Indian cultural still-life honoring {festival_name}, ornate brass oil lamps, blooming lotuses, marigold flowers and warm golden glow on a bright cream background"
    significance = (
        f"{festival_name} is a cherished observance celebrated with gratitude, unity, "
        f"and warm blessings shared across families and communities."
    )
    caption = f"CELEBRATING {festival_name.upper()}"[:38]
    return scene, significance, caption


def _tier_visual_directive(plan_tier: PlanTier) -> str:
    if plan_tier == "free":
        return "Clean, crisp single focal cultural centerpiece on a bright warm cream background."
    if plan_tier == "basic":
        return "Rich multi-element festive still-life with authentic cultural props, brass lamps, and vibrant floral details."
    return (
        "Ultra-detailed commercial studio photography & fine illustration, luminous golden highlights, "
        "intricate festive props, warm depth of field, magazine-grade richness."
    )


def _archetype_composition_hint(archetype: ArchetypeKey) -> str:
    if archetype == "leader_campaign":
        return "Centered circular sunlit festive still-life centerpiece on a bright warm saffron-ivory background, cleanly isolated with soft open edges."
    if archetype == "professional_editorial":
        return "Warm bright sunlit temple/floral still-life centerpiece composed on a soft warm ivory cream background, crisp studio lighting, airy and serene."
    return "Rich traditional Indian festive cultural artwork centered cleanly against a warm sunlit cream parchment glow with golden floral accents."


def _extract_json_object(raw: Any) -> Optional[Dict[str, Any]]:
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, str):
        return None
    cleaned = raw.strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    try:
        parsed = json.loads(cleaned[start : end + 1])
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def _build_fallback_blueprint(
    *,
    archetype: ArchetypeKey,
    festival_name: str,
    visual_theme: str,
    plan_tier: PlanTier,
    style: str,
    has_food: bool,
    custom_greeting: str,
    variation_seed: int,
) -> PosterBlueprint:
    rng = random.Random(variation_seed)
    pal_group = ARCHETYPE_PALETTES.get(archetype, ARCHETYPE_PALETTES["leader_campaign"])
    palette = dict(pal_group.get(style, pal_group["traditional"]))
    scene_icons, significance, theme_caption = _match_curated_recipe(festival_name, visual_theme)
    camera = rng.choice(CAMERA_VARIATIONS)
    food_hint = "Warm golden festive sweets thali and traditional hospitality accents." if has_food else ""

    raw_prompt = (
        f"{scene_icons}. {_archetype_composition_hint(archetype)} "
        f"{_tier_visual_directive(plan_tier)} {camera}. {food_hint}"
    )
    prefix, main_w, suffix = _split_headline_stack(festival_name)
    greeting = custom_greeting.strip() or (
        f"May {festival_name} bring abundance, good health, peace, and joyful moments to you and your family."
    )
    secondary_wish = (
        f"Wishing you lasting happiness, prosperity, and bright new beginnings on {festival_name}."
    )
    motto = theme_caption.title()

    return PosterBlueprint(
        archetype=archetype,
        image_prompt=sanitize_flux_prompt(raw_prompt),
        palette=palette,
        headline=festival_name.strip().upper(),
        headline_prefix=prefix,
        headline_main=main_w,
        headline_suffix=suffix,
        significance=significance,
        greeting=greeting,
        secondary_wish=secondary_wish,
        theme_caption=theme_caption,
        motto=motto,
        variation_seed=variation_seed,
        director_source="curated_fallback",
    )


def direct_poster_blueprint(
    *,
    festival_name: str,
    date_period: str = "",
    region: str = "",
    visual_theme: str = "",
    profile_type: str = "personal",
    plan_tier: PlanTier = "pro",
    style: str = "traditional",
    output_format: OutputFormat = "post_square",
    has_food: bool = False,
    person_name: str = "",
    business_name: str = "",
    family_members: Optional[List[str]] = None,
    custom_greeting: str = "",
    variation_seed: Optional[int] = None,
    use_remote_director: bool = True,
    timeout: int = 25,
) -> PosterBlueprint:
    """
    Calls Llama-3.1-8b to direct an event-authentic, uninhabited (ZERO humans!)
    cultural still-life scene prompt + accurate festival significance & blessings,
    paired with the exact commercial archetype palette (Leader / Professional / Business).
    """
    seed = variation_seed if variation_seed is not None else random.randint(1000, 999999)
    archetype = resolve_archetype(profile_type)

    fallback = _build_fallback_blueprint(
        archetype=archetype,
        festival_name=festival_name,
        visual_theme=visual_theme,
        plan_tier=plan_tier,
        style=style,
        has_food=has_food,
        custom_greeting=custom_greeting,
        variation_seed=seed,
    )

    if not use_remote_director:
        return fallback

    account_id, api_token = _get_llm_credentials()
    if not account_id or not api_token:
        return fallback

    rng = random.Random(seed)
    camera = rng.choice(CAMERA_VARIATIONS)

    system_prompt = (
        "You are an expert Commercial Indian Festival Poster Art Director. "
        "Respond ONLY with a single valid JSON object (no markdown fences, no commentary) with exact keys:\n"
        "{\n"
        '  "image_prompt": "Richly detailed UNINHABITED cultural still-life / scenic illustration prompt specific ONLY to this exact event (objects, flora, lamps, architecture, landscapes, symbols, festive props). CRITICAL RULES: (1) NEVER include any humans, people, workers, faces, doctors, leaders, portraits, or crowds — strictly empty uninhabited objects & scenery only! (2) Use bright, warm, print-ready lighting on a clean warm ivory/cream or sunlit backdrop unless style is premium dark. (3) NEVER include any text, words, letters, or logos.",\n'
        '  "headline_prefix": "Short top word like HAPPY, MERRY, INTERNATIONAL, or WARM WISHES ON",\n'
        '  "headline_main": "Main short event title in 1-3 crisp words",\n'
        '  "headline_suffix": "Optional short script word like Day, Celebrations, or Greetings",\n'
        '  "significance": "Accurate 1-2 sentence explanation of why this exact event is celebrated (max 24 words, strictly factual to THIS event only).",\n'
        '  "greeting": "Warm, dignified 1-2 sentence festival greeting strictly matching THIS event (max 24 words).",\n'
        '  "secondary_wish": "Short 1 sentence prosperity/well-being blessing for family & community (max 18 words).",\n'
        '  "theme_caption": "Short 3-5 word uppercase theme motto (e.g. THE VICTORY OF GOOD OVER EVIL)",\n'
        '  "motto": "Short 3-4 word warm script motto (e.g. Together In Harmony)"\n'
        "}"
    )

    user_prompt = (
        f"Event Name: {festival_name}\n"
        f"Date / Period: {date_period or 'Annual observance'}\n"
        f"Region: {region or 'India'}\n"
        f"Event Cultural Notes: {_FORBIDDEN_HUMAN_WORDS.sub('', visual_theme or '') or 'Authentic symbolic still-life objects for this exact event'}\n"
        f"Commercial Archetype: {archetype} ({_archetype_composition_hint(archetype)})\n"
        f"Style Variant: {style} | Plan Tier: {plan_tier} ({_tier_visual_directive(plan_tier)})\n"
        f"Feast Included: {'Yes' if has_food else 'No'}\n"
        f"Camera & Lighting: {camera}\n"
        f"Variation Seed: {seed}\n"
        "REMINDER: Depict ONLY uninhabited festive objects, lamps, flowers, landscapes, or architecture. "
        "STRICTLY ZERO humans, ZERO faces, ZERO workers, ZERO people, ZERO text in image_prompt!"
    )

    try:
        url = f"{LLM_ENDPOINT_HOST}/{account_id}/ai/run/{LLM_MODEL_ID}"
        resp = requests.post(
            url,
            headers={"Authorization": f"Bearer {api_token}"},
            json={
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                "max_tokens": 450,
                "temperature": 0.72,
            },
            timeout=timeout,
        )
        if not resp.ok:
            logger.warning("Scene director HTTP %s; using curated blueprint.", resp.status_code)
            return fallback

        payload = resp.json().get("result", {})
        raw_content: Any = None
        if isinstance(payload, dict):
            choices = payload.get("choices")
            if isinstance(choices, list) and choices:
                raw_content = choices[0].get("message", {}).get("content")
            if not raw_content:
                raw_content = payload.get("response")

        parsed = _extract_json_object(raw_content)
        if not parsed:
            return fallback

        raw_img_prompt = str(parsed.get("image_prompt") or "").strip()
        final_prompt = sanitize_flux_prompt(raw_img_prompt) if len(raw_img_prompt) >= 30 else fallback.image_prompt

        prefix = str(parsed.get("headline_prefix") or fallback.headline_prefix).strip().upper()[:24]
        main_w = str(parsed.get("headline_main") or fallback.headline_main).strip().upper()[:32]
        suffix = str(parsed.get("headline_suffix") or fallback.headline_suffix).strip()[:24]
        significance = str(parsed.get("significance") or fallback.significance).strip()
        greeting = (
            custom_greeting.strip()
            if custom_greeting.strip()
            else str(parsed.get("greeting") or fallback.greeting).strip()
        )
        secondary_wish = str(parsed.get("secondary_wish") or fallback.secondary_wish).strip()
        theme_caption = str(parsed.get("theme_caption") or fallback.theme_caption).strip().upper()[:44]
        motto = str(parsed.get("motto") or fallback.motto).strip()[:36]

        return PosterBlueprint(
            archetype=archetype,
            image_prompt=final_prompt,
            palette=fallback.palette,
            headline=festival_name.strip().upper(),
            headline_prefix=prefix,
            headline_main=main_w,
            headline_suffix=suffix,
            significance=significance,
            greeting=greeting,
            secondary_wish=secondary_wish,
            theme_caption=theme_caption,
            motto=motto,
            variation_seed=seed,
            director_source="llm",
        )
    except Exception as exc:
        logger.warning("Scene director error (%s); using curated blueprint.", exc)
        return fallback
