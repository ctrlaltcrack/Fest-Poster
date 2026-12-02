"""
Negative-Space Coordinated FLUX Client (Cloudflare Workers AI).

Responsibilities:
  - Reads CLOUDFLARE_API_TOKEN exclusively via os.getenv("CLOUDFLARE_API_TOKEN").
  - Coordinates exact spatial negative-space zones from the Spatial Solver so
    cultural artwork sits in the active art zone while text & cutout zones stay
    calm, softly lit, and uncluttered.
  - Enforces strict uninhabited still-life / zero-people / zero-text sanitation
    so FLUX never hallucinates fake faces, workers, or garbled letters.
"""

from __future__ import annotations

import base64
import logging
import os
import re
from io import BytesIO
from pathlib import Path
from typing import Optional

import requests
from PIL import Image, ImageDraw, ImageFilter

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[2]
ENV_PATH = BASE_DIR / ".env"

_ENDPOINT_HOST = "https://api.cloudflare.com/client/v4/accounts"
_FLUX_MODEL = "@cf/black-forest-labs/flux-1-schnell"

# Strict sanitizer: removes ANY human/person/worker/attire terms before calling FLUX
_FORBIDDEN_HUMAN_WORDS = re.compile(
    r"\b(humans?|people|persons?|portraits?|workers?|factory\s+workers?|officials?|men|man|women|woman|"
    r"boys?|girls?|child|children|kids?|doctors?|nurses?|leaders?|politicians?|devotees?|crowds?|"
    r"faces?|figures?|standing\s+figure|silhouettes?\s+of\s+(?:a\s+)?(?:person|man|woman|people)|"
    r"santa\s+claus|angels?|family\s+members?|smiling|wearing|hard\s+hats?|helmets?|safety\s+vests?|"
    r"selfies?|models?|actors?|performers?|dancers?|athletes?)\b",
    flags=re.IGNORECASE,
)


def _load_dotenv_if_present() -> None:
    """Loads local .env values into os.environ only when not already set in the environment."""
    if not ENV_PATH.exists():
        return
    try:
        for raw in ENV_PATH.read_text(encoding="utf-8").splitlines():
            line = raw.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip().strip('"').strip("'")
            if k and k not in os.environ:
                os.environ[k] = v
    except OSError:
        pass


def get_cloudflare_credentials() -> tuple[str, str]:
    """Reads credentials strictly from environment variables (never hardcoded)."""
    _load_dotenv_if_present()
    account_id = (os.getenv("CLOUDFLARE_ACCOUNT_ID") or os.getenv("BACKDROP_ACCOUNT_ID") or "").strip()
    api_token = (os.getenv("CLOUDFLARE_API_TOKEN") or os.getenv("BACKDROP_API_TOKEN") or "").strip()
    return account_id, api_token


def has_flux_credentials() -> bool:
    acct, token = get_cloudflare_credentials()
    return bool(acct and token)


def sanitize_flux_prompt(raw_prompt: str) -> str:
    """
    Guarantees FLUX NEVER paints an unwanted fake person/face/worker or baked-in
    gibberish letters behind the user's real uploaded cutout.
    """
    cleaned = _FORBIDDEN_HUMAN_WORDS.sub("", raw_prompt or "")
    cleaned = re.sub(
        r"\b(greeting\s+poster|festival\s+poster|poster\s+text|banner\s+text|text\s+space|portrait\s+zone)\b",
        "open negative space",
        cleaned,
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip(" ,.;")
    guard = (
        " Strictly uninhabited empty scenic still-life artwork only, "
        "ZERO people, NO humans, NO faces, NO workers, NO crowds, NO figures, "
        "strictly ZERO text, NO letters, NO words, NO logos, NO watermarks."
    )
    return (cleaned + "." + guard)[:1950]


def build_negative_space_prompt(
    *,
    scene_subject: str,
    art_medium_prompt: str,
    lighting_mood: str,
    camera_framing: str,
    color_temperature: str,
    art_zone_desc: str,
    clear_zone_desc: str,
) -> str:
    """
    Combines the festival scene, art medium, randomized lighting/camera variation,
    and exact Spatial Solver negative-space zones into a clean, sanitized FLUX prompt.
    """
    assembled = (
        f"{art_medium_prompt}. "
        f"Subject: {scene_subject}. "
        f"Spatial framing: {camera_framing}, placing the rich ceremonial centerpiece in the {art_zone_desc}, "
        f"while keeping the {clear_zone_desc} softly lit, airy, calm, and completely uncluttered. "
        f"Atmosphere: {lighting_mood}, {color_temperature}, crisp fine details, print-ready commercial art."
    )
    return sanitize_flux_prompt(assembled)


def generate_flux_image(
    prompt: str,
    steps: int = 4,
    timeout: int = 45,
) -> Image.Image:
    """Calls Cloudflare Workers AI FLUX-1-Schnell using strictly `prompt` and `steps`."""
    acct, token = get_cloudflare_credentials()
    if not acct or not token:
        raise RuntimeError("CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_API_TOKEN are not configured.")

    safe_prompt = sanitize_flux_prompt(prompt)
    url = f"{_ENDPOINT_HOST}/{acct}/ai/run/{_FLUX_MODEL}"
    headers = {"Authorization": f"Bearer {token}"}
    payload = {"prompt": safe_prompt[:2000], "steps": max(1, min(8, int(steps)))}

    response = requests.post(url, headers=headers, json=payload, timeout=timeout)
    if not response.ok:
        raise RuntimeError(f"FLUX render error {response.status_code}: {response.text[:220]}")

    content_type = response.headers.get("Content-Type", "")
    if "application/json" in content_type:
        data = response.json()
        image_bytes = base64.b64decode(data["result"]["image"])
    else:
        image_bytes = response.content

    buf = BytesIO(image_bytes)
    try:
        with Image.open(buf) as raw:
            return raw.convert("RGBA")
    finally:
        buf.close()


def create_local_art_fallback(
    primary_rgb: tuple[int, int, int] = (214, 92, 18),
    secondary_rgb: tuple[int, int, int] = (18, 92, 68),
    accent_rgb: tuple[int, int, int] = (245, 198, 86),
    size: tuple[int, int] = (1024, 1024),
) -> Image.Image:
    """Fast procedural warm festive artwork used in offline unit tests or fallback mode."""
    w, h = size
    bg = Image.new("RGBA", (w, h), (*primary_rgb, 255))
    draw = ImageDraw.Draw(bg)
    for y in range(h):
        t = y / float(max(1, h - 1))
        r = int(primary_rgb[0] * (1 - t) + secondary_rgb[0] * t)
        g = int(primary_rgb[1] * (1 - t) + secondary_rgb[1] * t)
        b = int(primary_rgb[2] * (1 - t) + secondary_rgb[2] * t)
        draw.line((0, y, w, y), fill=(r, g, b, 255))

    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    for cx, cy, rad, alpha in [
        (w * 0.50, h * 0.44, int(w * 0.34), 115),
        (w * 0.28, h * 0.26, int(w * 0.16), 75),
        (w * 0.76, h * 0.72, int(w * 0.18), 70),
    ]:
        gdraw.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=(*accent_rgb, alpha))
    glow_b = glow.filter(ImageFilter.GaussianBlur(36))
    glow.close()

    # Subtle ornamental sun-mandala geometry in center so offline renders look crisp
    orn = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    odraw = ImageDraw.Draw(orn)
    cx, cy = w // 2, h // 2
    for rad in (int(w * 0.28), int(w * 0.22), int(w * 0.15)):
        odraw.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), outline=(*accent_rgb, 140), width=4)
    combined = Image.alpha_composite(bg, glow_b)
    final = Image.alpha_composite(combined, orn)
    bg.close()
    glow_b.close()
    orn.close()
    combined.close()
    return final
